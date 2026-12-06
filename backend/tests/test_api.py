"""Testi JSON API (/api), ki ga uporablja MCP strežnik."""

from datetime import datetime
from decimal import Decimal

import pytest

from models import Izdelek, Narocilo, db


@pytest.fixture
def kmetija(tovarna):
    """Kmetovalec z jabolki in kupec z enim naročilom, ki čaka na potrditev."""
    kupec = tovarna.kupec()
    _, kmetija_id = tovarna.kmet()
    jabolka = tovarna.izdelek(kmetija_id, naziv="Jabolka", cena="2.00", zaloga="10")
    jajca = tovarna.izdelek(kmetija_id, naziv="Jajca", cena="0.30", zaloga="30", enota="kos", kategorija="jajca")
    narocilo = tovarna.narocilo(kupec, kmetija_id, [(jabolka, 2)])
    return {"id": kmetija_id, "jabolka": jabolka, "jajca": jajca, "narocilo": narocilo, "kupec": kupec}


@pytest.fixture
def kmet(kmetija, prijavi):
    return prijavi("kmet@test.si")


# avtentikacija in napake #
def test_neprijavljen_dobi_401_json(client):
    odgovor = client.get("/api/kmetovalec/izdelki")

    assert odgovor.status_code == 401
    assert "Prijava je potrebna" in odgovor.get_json()["napaka"]


def test_kupec_dobi_403_json(kmetija, prijavi):
    kupec = prijavi("kupec@test.si")

    odgovor = kupec.get("/api/kmetovalec/izdelki")

    assert odgovor.status_code == 403
    assert odgovor.get_json() == {"napaka": "Za to dejanje nimate dovoljenja."}


def test_sifranti(kmet):
    podatki = kmet.get("/api/sifranti").get_json()

    assert podatki["enote"] == ["kg", "kos", "liter"]
    assert podatki["dovoljeni_prehodi"]["caka-na-potrditev"] == ["potrjeno", "zavrnjeno"]
    assert podatki["stanja"]["za-prevzem"] == "Za prevzem"


# branje #
def test_iskanje_izdelkov_po_vseh_kmetijah(kmetija, tovarna, kmet):
    _, druga = tovarna.kmet(email="druga@test.si", naziv="Druga")
    tovarna.izdelek(druga, naziv="Jabolka zimska", cena="1.50")

    izdelki = kmet.get("/api/izdelki?iskanje=jabolka&cena_do=1.80").get_json()["izdelki"]

    assert [(i["naziv"], i["cena"], i["kmetija"]["naziv"]) for i in izdelki] == [("Jabolka zimska", "1.50", "Druga")]


def test_moj_inventar_in_kmetija(kmetija, tovarna, kmet):
    tovarna.certifikat(kmetija["id"])

    izdelki = kmet.get("/api/kmetovalec/izdelki").get_json()["izdelki"]
    profil = kmet.get("/api/kmetovalec/kmetija").get_json()

    assert [(i["naziv"], i["zaloga"], i["enota"]) for i in izdelki] == [("Jabolka", "10", "kg"), ("Jajca", "30", "kos")]
    assert profil["naziv"] == "Kmetija Novak"
    assert profil["certifikati"][0]["naziv"] == "Ekološka pridelava"
    assert profil["povprecna_ocena"] is None


def test_narocila_s_filtrom_stanja(kmetija, kmet):
    vsa = kmet.get("/api/kmetovalec/narocila").get_json()["narocila"]
    zaprta = kmet.get("/api/kmetovalec/narocila?stanje=zaprto").get_json()["narocila"]
    napacno = kmet.get("/api/kmetovalec/narocila?stanje=neznano")

    assert vsa[0]["kupec"] == "Ana Kos"
    assert vsa[0]["postavke"] == [{"izdelek": "Jabolka", "kolicina": "2", "enota": "kg", "cena": "2.00"}]
    assert vsa[0]["dovoljeni_prehodi"] == ["potrjeno", "zavrnjeno"]
    assert zaprta == []
    assert napacno.status_code == 400


def test_porocilo(kmetija, tovarna, kmet):
    tovarna.narocilo(
        kmetija["kupec"], kmetija["id"], [(kmetija["jajca"], 10)], status="zaprto", datum_zaprtja=datetime(2026, 11, 5)
    )

    porocilo = kmet.get("/api/kmetovalec/porocilo?od=2026-11-01&do=2026-11-30").get_json()
    napaka = kmet.get("/api/kmetovalec/porocilo?od=2026-12-01&do=2026-11-01")

    assert porocilo["prihodek"] == "3.00"
    assert porocilo["kolicine_po_enotah"] == {"kos": "10"}
    assert napaka.status_code == 400


# pisanje #
def test_posodobi_zalogo_in_ceno(app, kmetija, kmet):
    odgovor = kmet.patch(f"/api/kmetovalec/izdelki/{kmetija['jabolka']}", json={"zaloga": "25.5", "cena": 2.2})

    assert odgovor.status_code == 200
    assert odgovor.get_json()["zaloga"] == "25.5"
    with app.app_context():
        izdelek = db.session.get(Izdelek, kmetija["jabolka"])
        assert (izdelek.zaloga, izdelek.cena) == (Decimal("25.5"), Decimal("2.20"))


@pytest.mark.parametrize(
    ("telo", "napaka"),
    [
        ({"zaloga": -1}, "večje ali enako 0"),
        ({"zaloga": "1.5", "_izdelek": "jajca"}, "celo število"),
        ({"cena": "1.999"}, "dve decimalki"),
        ({"zaloga": "abc"}, "število"),
        ({"opis": "x"}, "vsaj eno od polj"),
    ],
)
def test_posodobi_izdelek_validacija(app, kmetija, kmet, telo, napaka):
    izdelek_id = kmetija[telo.pop("_izdelek", "jabolka")]

    odgovor = kmet.patch(f"/api/kmetovalec/izdelki/{izdelek_id}", json=telo)

    assert odgovor.status_code == 400
    assert napaka in odgovor.get_json()["napaka"]
    with app.app_context():
        assert db.session.get(Izdelek, izdelek_id).zaloga in (Decimal("10"), Decimal("30"))


def test_posodobi_tuj_izdelek_vrne_404(kmetija, tovarna, kmet):
    _, tuja = tovarna.kmet(email="tuja@test.si", naziv="Tuja")
    tuj_izdelek = tovarna.izdelek(tuja)

    assert kmet.patch(f"/api/kmetovalec/izdelki/{tuj_izdelek}", json={"zaloga": 1}).status_code == 404


def test_telo_mora_biti_json_objekt(kmetija, kmet):
    odgovor = kmet.patch(f"/api/kmetovalec/izdelki/{kmetija['jabolka']}", data="zaloga=5")

    assert odgovor.status_code == 400
    assert "JSON objekt" in odgovor.get_json()["napaka"]


def test_sprememba_stanja_narocila(app, kmetija, kmet):
    pot = f"/api/kmetovalec/narocila/{kmetija['narocilo']}/stanje"

    potrjeno = kmet.post(pot, json={"stanje": "potrjeno"})
    nedovoljeno = kmet.post(pot, json={"stanje": "zaprto"})

    assert potrjeno.status_code == 200
    assert potrjeno.get_json()["dovoljeni_prehodi"] == ["v-pripravi"]
    assert nedovoljeno.status_code == 400
    assert nedovoljeno.get_json()["dovoljeni_prehodi"] == ["v-pripravi"]
    with app.app_context():
        assert db.session.get(Narocilo, kmetija["narocilo"]).status == "potrjeno"


def test_zavrnitev_prek_api_vrne_zalogo(app, kmetija, kmet):
    kmet.post(f"/api/kmetovalec/narocila/{kmetija['narocilo']}/stanje", json={"stanje": "zavrnjeno"})

    with app.app_context():
        assert db.session.get(Izdelek, kmetija["jabolka"]).zaloga == Decimal("12")


def test_dodaj_certifikat(kmetija, kmet):
    ustvarjen = kmet.post("/api/kmetovalec/certifikati", json={"naziv": "Bio", "opis": "Bio certifikat"})
    podvojen = kmet.post("/api/kmetovalec/certifikati", json={"naziv": "BIO", "opis": "Še enkrat"})
    prazen = kmet.post("/api/kmetovalec/certifikati", json={"naziv": "", "opis": ""})

    assert ustvarjen.status_code == 201
    assert ustvarjen.get_json()["naziv"] == "Bio"
    assert podvojen.status_code == 400
    assert "že obstaja" in podvojen.get_json()["napaka"]
    assert prazen.status_code == 400
    assert [c["naziv"] for c in kmet.get("/api/kmetovalec/certifikati").get_json()["certifikati"]] == ["Bio"]
