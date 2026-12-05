"""Testi MCP strežnika: pravi MCP odjemalec (v procesu) → strežnik → pravo Flask zaledje (WSGI, testna baza)."""

import json
from datetime import datetime
from decimal import Decimal

import httpx
import pytest
from mcp import Client

from models import Izdelek, Narocilo, db
from streznik import Zaledje, ustvari_streznik


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def podatki(tovarna):
    kupec = tovarna.kupec()
    _, kmetija = tovarna.kmet(email="agent@test.si", naziv="Agentova kmetija")
    jabolka = tovarna.izdelek(kmetija, naziv="Jabolka", cena="2.00", zaloga="3")
    jajca = tovarna.izdelek(kmetija, naziv="Jajca", cena="0.30", zaloga="40", enota="kos", kategorija="jajca")
    narocilo = tovarna.narocilo(kupec, kmetija, [(jabolka, 1)])
    tovarna.narocilo(kupec, kmetija, [(jajca, 10)], status="zaprto", datum_zaprtja=datetime(2026, 11, 5))
    return {"kmetija": kmetija, "jabolka": jabolka, "jajca": jajca, "narocilo": narocilo}


def _streznik(app, email="agent@test.si", geslo="geslo123"):
    return ustvari_streznik(Zaledje("http://zaledje", email, geslo, transport=httpx.WSGITransport(app=app)))


async def _klic(odjemalec, orodje, argumenti=None):
    rezultat = await odjemalec.call_tool(orodje, argumenti or {})
    besedilo = rezultat.content[0].text if rezultat.content else ""
    return rezultat.is_error, (rezultat.structured_content if not rezultat.is_error else besedilo)


# seznam orodij in virov #
@pytest.mark.anyio
async def test_orodja_in_viri_so_opisani(app):
    async with Client(_streznik(app)) as odjemalec:
        orodja = {o.name: o for o in (await odjemalec.list_tools()).tools}
        viri = {str(v.uri) for v in (await odjemalec.list_resources()).resources}

    assert set(orodja) == {
        "isci_izdelke",
        "moj_inventar",
        "seznam_narocil",
        "porocilo_prodaje",
        "posodobi_izdelek",
        "spremeni_stanje_narocila",
        "dodaj_certifikat",
    }
    assert all(o.description for o in orodja.values())
    assert orodja["moj_inventar"].annotations.read_only_hint is True
    assert orodja["posodobi_izdelek"].annotations.read_only_hint is False
    shema = orodja["spremeni_stanje_narocila"].input_schema
    assert set(shema["required"]) == {"narocilo_id", "novo_stanje"}
    assert viri == {"kmetija://podatkovni-model", "kmetija://moja-kmetija"}


# branje #
@pytest.mark.anyio
async def test_moj_inventar_in_iskanje(app, podatki):
    async with Client(_streznik(app)) as odjemalec:
        _, inventar = await _klic(odjemalec, "moj_inventar")
        _, iskanje = await _klic(odjemalec, "isci_izdelke", {"kategorija": "jajca", "cena_do": 1})

    assert [(i["naziv"], i["zaloga"]) for i in inventar["izdelki"]] == [("Jabolka", "3"), ("Jajca", "40")]
    assert [i["naziv"] for i in iskanje["izdelki"]] == ["Jajca"]


@pytest.mark.anyio
async def test_seznam_narocil_in_porocilo(app, podatki):
    async with Client(_streznik(app)) as odjemalec:
        _, cakajoca = await _klic(odjemalec, "seznam_narocil", {"stanje": "caka-na-potrditev"})
        _, porocilo = await _klic(odjemalec, "porocilo_prodaje", {"od": "2026-11-01", "do": "2026-11-30"})

    assert [n["id"] for n in cakajoca["narocila"]] == [podatki["narocilo"]]
    assert porocilo["prihodek"] == "3.00"


@pytest.mark.anyio
async def test_viri(app, podatki, tovarna):
    tovarna.certifikat(podatki["kmetija"])
    async with Client(_streznik(app)) as odjemalec:
        model = (await odjemalec.read_resource("kmetija://podatkovni-model")).contents[0].text
        kmetija = json.loads((await odjemalec.read_resource("kmetija://moja-kmetija")).contents[0].text)

    assert "`caka-na-potrditev` → `potrjeno`, `zavrnjeno`" in model
    assert "Enote: kg, kos, liter" in model
    assert kmetija["naziv"] == "Agentova kmetija"
    assert kmetija["certifikati"][0]["naziv"] == "Ekološka pridelava"


# pisanje #
@pytest.mark.anyio
async def test_posodobi_izdelek_zapise_v_bazo(app, podatki):
    async with Client(_streznik(app)) as odjemalec:
        napaka, izdelek = await _klic(odjemalec, "posodobi_izdelek", {"izdelek_id": podatki["jabolka"], "zaloga": 20})

    assert not napaka
    assert izdelek["zaloga"] == "20"
    with app.app_context():
        assert db.session.get(Izdelek, podatki["jabolka"]).zaloga == Decimal("20")


@pytest.mark.anyio
async def test_spremeni_stanje_in_nedovoljen_prehod(app, podatki):
    async with Client(_streznik(app)) as odjemalec:
        _, potrjeno = await _klic(
            odjemalec, "spremeni_stanje_narocila", {"narocilo_id": podatki["narocilo"], "novo_stanje": "potrjeno"}
        )
        napaka, sporocilo = await _klic(
            odjemalec, "spremeni_stanje_narocila", {"narocilo_id": podatki["narocilo"], "novo_stanje": "zaprto"}
        )

    assert potrjeno["stanje"] == "potrjeno"
    assert napaka
    assert "ni mogoče preiti" in sporocilo
    with app.app_context():
        assert db.session.get(Narocilo, podatki["narocilo"]).status == "potrjeno"


@pytest.mark.anyio
async def test_dodaj_certifikat_in_podvojen(app, podatki):
    async with Client(_streznik(app)) as odjemalec:
        napaka1, certifikat = await _klic(odjemalec, "dodaj_certifikat", {"naziv": "Bio", "opis": "Bio certifikat"})
        napaka2, sporocilo = await _klic(odjemalec, "dodaj_certifikat", {"naziv": "BIO", "opis": "Še enkrat"})

    assert not napaka1
    assert certifikat["naziv"] == "Bio"
    assert napaka2
    assert "že obstaja" in sporocilo


# validacija vhodov (na strani MCP, preden doseže zaledje) #
@pytest.mark.anyio
@pytest.mark.parametrize(
    ("orodje", "argumenti"),
    [
        ("posodobi_izdelek", {"izdelek_id": 0, "zaloga": 1}),
        ("posodobi_izdelek", {"izdelek_id": 1, "zaloga": -5}),
        ("posodobi_izdelek", {"izdelek_id": 1, "cena": "1.999"}),
        ("posodobi_izdelek", {"izdelek_id": 1}),
        ("spremeni_stanje_narocila", {"narocilo_id": 1, "novo_stanje": "izbrisano"}),
        ("isci_izdelke", {"kategorija": "meso"}),
        ("dodaj_certifikat", {"naziv": "x" * 151, "opis": "opis"}),
        ("dodaj_certifikat", {"naziv": "   ", "opis": "opis"}),
        ("porocilo_prodaje", {"od": "2026-12-01", "do": "2026-11-01"}),
        ("porocilo_prodaje", {"od": "ni-datum"}),
    ],
)
async def test_neveljavni_argumenti_so_zavrnjeni(app, podatki, orodje, argumenti):
    async with Client(_streznik(app)) as odjemalec:
        napaka, _ = await _klic(odjemalec, orodje, argumenti)

    assert napaka
    with app.app_context():
        assert db.session.get(Izdelek, podatki["jabolka"]).zaloga == Decimal("3")


# poverilnice #
@pytest.mark.anyio
async def test_napacno_geslo_vrne_jasno_napako(app, podatki):
    async with Client(_streznik(app, geslo="napacno")) as odjemalec:
        napaka, sporocilo = await _klic(odjemalec, "moj_inventar")

    assert napaka
    assert "Prijava agenta ni uspela" in sporocilo


@pytest.mark.anyio
async def test_brez_poverilnic(app):
    async with Client(_streznik(app, email=None, geslo=None)) as odjemalec:
        napaka, sporocilo = await _klic(odjemalec, "moj_inventar")

    assert napaka
    assert "KMETIJA_EMAIL" in sporocilo
