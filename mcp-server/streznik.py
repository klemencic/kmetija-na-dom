"""MCP strežnik za aplikacijo Kmetija na dom.

Kodirnemu agentu omogoči uporabo aplikacije prek obstoječega JSON API (/api) zaledja:
iskanje izdelkov, upravljanje zaloge, naročil in certifikatov ter poročila o prodaji.

Prijava: ločen uporabniški račun agenta (vloga kmetovalec) prek obstoječe prijave POST /prijava.
Okoljske spremenljivke:
    KMETIJA_API_URL  naslov aplikacije (privzeto http://localhost)
    KMETIJA_EMAIL    e-naslov računa agenta
    KMETIJA_GESLO    geslo računa agenta

Zagon (stdio): python streznik.py
"""

import os
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import Field

Kategorija = Literal["zelenjava", "sadje", "mlecni-izdelki", "jajca", "med", "drugo"]
TipKmetije = Literal["ekoloska", "integrirana", "mesana"]
Stanje = Literal["caka-na-potrditev", "potrjeno", "zavrnjeno", "v-pripravi", "za-prevzem", "zaprto"]
CiljnoStanje = Literal["potrjeno", "zavrnjeno", "v-pripravi", "za-prevzem", "zaprto"]

BRANJE = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
PISANJE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)

NAVODILA = """\
Strežnik upravlja kmetijo v aplikaciji Kmetija na dom v imenu prijavljenega kmetovalca (račun agenta).
Pred spremembami preberi vir kmetija://podatkovni-model (enote, stanja, dovoljeni prehodi).
Zneski in količine so decimalna števila kot nizi (npr. "2.50"). Naročilo lahko preide le v stanje
iz njegovega seznama dovoljeni_prehodi; "zavrnjeno" vrne zalogo in je končno.
"""

OPIS_MODELA = """\
# Podatkovni model – Kmetija na dom

- **Kmetija**: naziv, naslov, kraj, tip (ekoloska | integrirana | mesana); pripada enemu kmetovalcu.
- **Izdelek**: naziv, opis, kategorija, cena na enoto (EUR, 2 decimalki), enota (kg | kos | liter),
  zaloga (≥ 0; pri enoti kos celo število, sicer do 3 decimalke). Brisanje je mehko (izdelek ni več aktiven).
- **Naročilo**: pripada eni kmetiji in enemu kupcu; postavke hranijo ceno ob oddaji. Ob oddaji se zaloga zmanjša,
  ob zavrnitvi vrne. Prihodek v poročilih se šteje le iz naročil v stanju "zaprto" (po datumu zaprtja).
- **Certifikat**: naziv (enoličen znotraj kmetije, do 150 znakov) in opis (do 2000 znakov); javno viden na profilu.
- **Ocena**: 1–5 s komentarjem; kupec jo odda 24 ur po zaprtju naročila.
"""


class Zaledje:
    """Odjemalec za JSON API aplikacije s prijavo prek seje."""

    def __init__(self, url, email, geslo, transport=None, timeout=60.0):
        self.url = url.rstrip("/")
        self._email = email
        self._geslo = geslo
        self._prijavljen = False
        # timeout 60 s: brezplačna storitev na Renderju se po mirovanju zbuja do ~1 min #
        self._http = httpx.Client(base_url=self.url, transport=transport, timeout=timeout, follow_redirects=False)

    @classmethod
    def iz_okolja(cls):
        return cls(
            os.environ.get("KMETIJA_API_URL", "http://localhost"),
            os.environ.get("KMETIJA_EMAIL"),
            os.environ.get("KMETIJA_GESLO"),
        )

    def _prijava(self):
        if not self._email or not self._geslo:
            raise ToolError("Manjkata okoljski spremenljivki KMETIJA_EMAIL in KMETIJA_GESLO (račun agenta).")
        odgovor = self._http.post("/prijava", data={"email": self._email, "geslo": self._geslo})
        if odgovor.status_code != 302:
            raise ToolError("Prijava agenta ni uspela: preverite KMETIJA_EMAIL in KMETIJA_GESLO.")
        self._prijavljen = True

    def zahteva(self, metoda, pot, **kwargs):
        try:
            if not self._prijavljen:
                self._prijava()
            odgovor = self._http.request(metoda, pot, **kwargs)
            if odgovor.status_code == 401:  # seja je potekla #
                self._prijava()
                odgovor = self._http.request(metoda, pot, **kwargs)
        except httpx.HTTPError as napaka:
            raise ToolError(f"Aplikacija na {self.url} ni dosegljiva: {napaka}") from napaka

        if odgovor.status_code >= 400:
            try:
                sporocilo = odgovor.json().get("napaka", odgovor.text)
            except ValueError:
                sporocilo = odgovor.text[:200]
            raise ToolError(f"Aplikacija je zavrnila zahtevo ({odgovor.status_code}): {sporocilo}")
        return odgovor.json()


def _decimalno(vrednost):
    return None if vrednost is None else f"{vrednost:f}"


def ustvari_streznik(zaledje: Zaledje) -> MCPServer:
    streznik = MCPServer("kmetija-na-dom", instructions=NAVODILA)

    # ---------- orodja: branje ---------- #
    @streznik.tool(annotations=BRANJE)
    def isci_izdelke(
        iskanje: Annotated[str | None, Field(max_length=100, description="Del naziva ali opisa izdelka.")] = None,
        kategorija: Annotated[Kategorija | None, Field(description="Kategorija izdelka.")] = None,
        tip_kmetije: Annotated[TipKmetije | None, Field(description="Tip kmetije ponudnika.")] = None,
        cena_do: Annotated[Decimal | None, Field(ge=0, le=10_000, description="Največja cena na enoto v EUR.")] = None,
    ) -> dict[str, Any]:
        """Poišče izdelke vseh kmetij, ki so na voljo za nakup (aktivni, zaloga > 0). Vrne največ 50 zadetkov
        z nazivom, ceno, enoto, zalogo in kmetijo. Uporabi za primerjavo cen ali preverjanje ponudbe."""
        parametri = {"iskanje": iskanje, "kategorija": kategorija, "tip": tip_kmetije, "cena_do": _decimalno(cena_do)}
        return zaledje.zahteva("GET", "/api/izdelki", params={k: v for k, v in parametri.items() if v})

    @streznik.tool(annotations=BRANJE)
    def moj_inventar() -> dict[str, Any]:
        """Vrne vse aktivne izdelke kmetije agenta (id, naziv, kategorija, cena, enota, zaloga).
        id potrebuješ za orodje posodobi_izdelek."""
        return zaledje.zahteva("GET", "/api/kmetovalec/izdelki")

    @streznik.tool(annotations=BRANJE)
    def seznam_narocil(
        stanje: Annotated[Stanje | None, Field(description="Samo naročila v tem stanju; brez = vsa.")] = None,
    ) -> dict[str, Any]:
        """Vrne naročila kmetije (najnovejša najprej) s kupcem, postavkami, zneskom, stanjem in
        seznamom dovoljeni_prehodi, ki pove, v katera stanja lahko naročilo premakneš."""
        return zaledje.zahteva("GET", "/api/kmetovalec/narocila", params={"stanje": stanje} if stanje else None)

    @streznik.tool(annotations=BRANJE)
    def porocilo_prodaje(
        od: Annotated[date | None, Field(description="Začetek obdobja (vključno), LLLL-MM-DD.")] = None,
        do: Annotated[date | None, Field(description="Konec obdobja (vključno), LLLL-MM-DD.")] = None,
    ) -> dict[str, Any]:
        """Poročilo o prodaji iz zaprtih naročil v obdobju: prihodek, število naročil, količine po enotah in
        razčlenitev po izdelkih z deležem prihodkov. Brez datumov: zadnjih 30 dni."""
        if od and do and od > do:
            raise ToolError("Začetek obdobja (od) mora biti pred koncem (do).")
        parametri = {k: v.isoformat() for k, v in (("od", od), ("do", do)) if v}
        return zaledje.zahteva("GET", "/api/kmetovalec/porocilo", params=parametri)

    # ---------- orodja: pisanje ---------- #
    @streznik.tool(annotations=PISANJE)
    def posodobi_izdelek(
        izdelek_id: Annotated[int, Field(ge=1, description="id izdelka iz orodja moj_inventar.")],
        zaloga: Annotated[
            Decimal | None, Field(ge=0, le=1_000_000, decimal_places=3, description="Nova zaloga v enoti izdelka.")
        ] = None,
        cena: Annotated[
            Decimal | None, Field(ge=0, le=100_000, decimal_places=2, description="Nova cena na enoto v EUR.")
        ] = None,
    ) -> dict[str, Any]:
        """Spremeni zalogo in/ali ceno izdelka svoje kmetije. Pri enoti "kos" mora biti zaloga celo število.
        Vrne posodobljen izdelek."""
        if zaloga is None and cena is None:
            raise ToolError("Podajte vsaj eno od vrednosti: zaloga ali cena.")
        telo = {k: _decimalno(v) for k, v in (("zaloga", zaloga), ("cena", cena)) if v is not None}
        return zaledje.zahteva("PATCH", f"/api/kmetovalec/izdelki/{izdelek_id}", json=telo)

    @streznik.tool(annotations=PISANJE)
    def spremeni_stanje_narocila(
        narocilo_id: Annotated[int, Field(ge=1, description="id naročila iz orodja seznam_narocil.")],
        novo_stanje: Annotated[CiljnoStanje, Field(description="Mora biti v dovoljeni_prehodi naročila.")],
    ) -> dict[str, Any]:
        """Premakne naročilo v naslednje stanje (potek: caka-na-potrditev → potrjeno/zavrnjeno → v-pripravi →
        za-prevzem → zaprto). "zavrnjeno" vrne zalogo in je nepovratno. Vrne posodobljeno naročilo."""
        return zaledje.zahteva("POST", f"/api/kmetovalec/narocila/{narocilo_id}/stanje", json={"stanje": novo_stanje})

    @streznik.tool(annotations=PISANJE)
    def dodaj_certifikat(
        naziv: Annotated[str, Field(min_length=1, max_length=150, description="Naziv certifikata.")],
        opis: Annotated[str, Field(min_length=1, max_length=2000, description="Opis: izdajatelj, kaj potrjuje.")],
    ) -> dict[str, Any]:
        """Doda certifikat kakovosti na javni profil kmetije. Naziv mora biti znotraj kmetije enoličen."""
        if not naziv.strip() or not opis.strip():
            raise ToolError("Naziv in opis ne smeta biti prazna.")
        return zaledje.zahteva("POST", "/api/kmetovalec/certifikati", json={"naziv": naziv, "opis": opis})

    # ---------- viri ---------- #
    @streznik.resource(
        "kmetija://podatkovni-model",
        name="podatkovni-model",
        description="Entitete, pravila in šifranti (kategorije, enote, stanja, dovoljeni prehodi naročil).",
        mime_type="text/markdown",
    )
    def podatkovni_model() -> str:
        s = zaledje.zahteva("GET", "/api/sifranti")
        kategorije = ", ".join(f"`{k}` ({v})" for k, v in s["kategorije"].items())
        prehodi = "\n".join(
            f"- `{k}` → {', '.join(f'`{c}`' for c in v) or '(končno)'}" for k, v in s["dovoljeni_prehodi"].items()
        )
        return (
            f"{OPIS_MODELA}\n## Šifranti\n\n- Kategorije: {kategorije}\n- Enote: {', '.join(s['enote'])}\n"
            f"- Tipi kmetij: {', '.join(s['tipi_kmetije'])}\n\n## Dovoljeni prehodi stanj naročila\n\n{prehodi}\n"
        )

    @streznik.resource(
        "kmetija://moja-kmetija",
        name="moja-kmetija",
        description="Profil kmetije agenta: naziv, naslov, kraj, tip, povprečna ocena in certifikati.",
        mime_type="application/json",
    )
    def moja_kmetija() -> dict[str, Any]:
        return zaledje.zahteva("GET", "/api/kmetovalec/kmetija")

    return streznik


if __name__ == "__main__":
    ustvari_streznik(Zaledje.iz_okolja()).run()
