"""Testi za specifikacijo 001 – poročila o prodaji (docs/specs/001-porocila-prodaje)."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from models import Izdelek, db
from porocila import _preberi_obdobje, izracunaj_porocilo

NOV_1 = date(2026, 11, 1)
NOV_30 = date(2026, 11, 30)


@pytest.fixture
def prodaja(tovarna):
    """Kmetija z jabolki (kg) in jajci (kos) ter kupec. Vrne slovar id-jev."""
    kupec = tovarna.kupec()
    _, kmetija = tovarna.kmet()
    jabolka = tovarna.izdelek(kmetija, naziv="Jabolka", cena="2.00", zaloga="100")
    jajca = tovarna.izdelek(kmetija, naziv="Jajca", cena="0.30", zaloga="100", enota="kos", kategorija="jajca")
    return {"kupec": kupec, "kmetija": kmetija, "jabolka": jabolka, "jajca": jajca}


def _zaprto(tovarna, p, postavke, zaprto, status="zaprto", kmetija=None):
    return tovarna.narocilo(p["kupec"], kmetija or p["kmetija"], postavke, status=status, datum_zaprtja=zaprto)


def _porocilo(app, kmetija_id, od=NOV_1, do=NOV_30):
    with app.app_context():
        return izracunaj_porocilo(kmetija_id, od, do)


# izračun (K1, K5, Z6, Z7) #
def test_povzetek_in_razclenitev_po_izdelkih(app, tovarna, prodaja):
    _zaprto(tovarna, prodaja, [(prodaja["jabolka"], "2.5"), (prodaja["jajca"], 10)], datetime(2026, 11, 3, 10, 0))
    _zaprto(tovarna, prodaja, [(prodaja["jabolka"], 1)], datetime(2026, 11, 20, 9, 0))

    porocilo = _porocilo(app, prodaja["kmetija"])

    assert porocilo.stevilo_narocil == 2
    assert porocilo.prihodek == Decimal("10.00")  # 3,5 kg × 2,00 + 10 kos × 0,30
    assert porocilo.kolicine_po_enotah == {"kg": Decimal("3.5"), "kos": Decimal("10")}
    assert [(v.naziv, v.kolicina, v.prihodek, v.delez) for v in porocilo.izdelki] == [
        ("Jabolka", Decimal("3.5"), Decimal("7.00"), Decimal("70.0")),
        ("Jajca", Decimal("10"), Decimal("3.00"), Decimal("30.0")),
    ]


# K2, K3, Z2 #
def test_upostevana_le_zaprta_narocila_moje_kmetije(app, tovarna, prodaja):
    for status in ("caka-na-potrditev", "potrjeno", "v-pripravi", "za-prevzem", "zavrnjeno"):
        _zaprto(tovarna, prodaja, [(prodaja["jabolka"], 1)], datetime(2026, 11, 5), status=status)
    _, tuja = tovarna.kmet(email="tuja@test.si", naziv="Tuja")
    tuj_izdelek = tovarna.izdelek(tuja, naziv="Hruške")
    _zaprto(tovarna, prodaja, [(tuj_izdelek, 4)], datetime(2026, 11, 5), kmetija=tuja)
    _zaprto(tovarna, prodaja, [(prodaja["jajca"], 2)], datetime(2026, 11, 5))

    porocilo = _porocilo(app, prodaja["kmetija"])

    assert porocilo.stevilo_narocil == 1
    assert porocilo.prihodek == Decimal("0.60")
    assert [v.naziv for v in porocilo.izdelki] == ["Jajca"]


# K4, Z3 #
def test_meje_obdobja_vkljucujejo_cel_zadnji_dan(app, tovarna, prodaja):
    _zaprto(tovarna, prodaja, [(prodaja["jabolka"], 1)], datetime(2026, 10, 31, 23, 59))  # dan pred
    _zaprto(tovarna, prodaja, [(prodaja["jabolka"], 2)], datetime(2026, 11, 1, 0, 0))  # prvi dan
    _zaprto(tovarna, prodaja, [(prodaja["jabolka"], 3)], datetime(2026, 11, 30, 23, 30))  # zadnji dan
    _zaprto(tovarna, prodaja, [(prodaja["jabolka"], 4)], datetime(2026, 12, 1, 0, 0))  # dan po

    porocilo = _porocilo(app, prodaja["kmetija"])

    assert porocilo.kolicine_po_enotah == {"kg": Decimal("5")}


# K8, Z8 #
def test_prihodek_po_ceni_ob_oddaji(app, tovarna, prodaja):
    _zaprto(tovarna, prodaja, [(prodaja["jabolka"], 2)], datetime(2026, 11, 10))
    with app.app_context():
        db.session.get(Izdelek, prodaja["jabolka"]).cena = Decimal("5.00")
        db.session.commit()

    assert _porocilo(app, prodaja["kmetija"]).prihodek == Decimal("4.00")


# Z7: odstranjen izdelek ostane v poročilu #
def test_odstranjen_izdelek_ostane_v_porocilu(app, tovarna, prodaja):
    _zaprto(tovarna, prodaja, [(prodaja["jabolka"], 1)], datetime(2026, 11, 10))
    with app.app_context():
        db.session.get(Izdelek, prodaja["jabolka"]).aktiven = False
        db.session.commit()

    assert [v.naziv for v in _porocilo(app, prodaja["kmetija"]).izdelki] == ["Jabolka"]


# Z7: enako ime, različna izdelka #
def test_izdelka_z_enakim_imenom_sta_locena(app, tovarna, prodaja):
    druga_jabolka = tovarna.izdelek(prodaja["kmetija"], naziv="Jabolka", cena="3.00", enota="kos")
    _zaprto(tovarna, prodaja, [(prodaja["jabolka"], 1), (druga_jabolka, 1)], datetime(2026, 11, 10))

    izdelki = _porocilo(app, prodaja["kmetija"]).izdelki

    assert [(v.naziv, v.enota, v.prihodek) for v in izdelki] == [
        ("Jabolka", "kos", Decimal("3.00")),
        ("Jabolka", "kg", Decimal("2.00")),
    ]


# Z9 #
def test_prazno_obdobje(app, prodaja):
    porocilo = _porocilo(app, prodaja["kmetija"])

    assert porocilo.stevilo_narocil == 0
    assert porocilo.prihodek == Decimal("0")
    assert porocilo.izdelki == []
    assert porocilo.kolicine_po_enotah == {}


# obdobje (Z4, Z5, K6) #
def test_privzeto_obdobje_zadnjih_30_dni():
    assert _preberi_obdobje({}, danes=date(2026, 12, 5)) == (date(2026, 11, 6), date(2026, 12, 5), [])
    assert _preberi_obdobje({"do": "2026-11-30"}, danes=date(2026, 12, 5))[:2] == (date(2026, 11, 1), NOV_30)


@pytest.mark.parametrize(
    ("parametri", "napaka"),
    [
        ({"od": "abc"}, "LLLL-MM-DD"),
        ({"od": "2026-02-30"}, "LLLL-MM-DD"),
        ({"od": "2026-12-10", "do": "2026-12-01"}, "pred koncem"),
    ],
)
def test_neveljavno_obdobje(parametri, napaka):
    _, _, napake = _preberi_obdobje(parametri, danes=date(2026, 12, 5))

    assert len(napake) == 1
    assert napaka in napake[0]


# pot (Z1, K7, K6) #
def test_kmetovalec_vidi_porocilo(tovarna, prodaja, prijavi):
    _zaprto(tovarna, prodaja, [(prodaja["jabolka"], "2.5"), (prodaja["jajca"], 12)], datetime(2026, 11, 3, 10, 0))
    kmet = prijavi("kmet@test.si")

    odgovor = kmet.get("/kmetovalec/porocila?od=2026-11-01&do=2026-11-30")

    besedilo = odgovor.get_data(as_text=True)
    assert odgovor.status_code == 200
    assert "8,60 €" in besedilo
    assert "2,5 kg · 12 kos" in besedilo
    assert "1 zaprto naročilo" in besedilo
    assert "58,1 %" in besedilo  # 5,00 / 8,60


def test_porocilo_z_neveljavnim_obdobjem_vrne_400(tovarna, prijavi):
    tovarna.kmet()
    kmet = prijavi("kmet@test.si")

    odgovor = kmet.get("/kmetovalec/porocila?od=2026-12-10&do=2026-12-01")

    assert odgovor.status_code == 400
    assert "Začetek obdobja mora biti pred koncem." in odgovor.get_data(as_text=True)


def test_kupec_nima_dostopa_do_porocil(tovarna, prijavi):
    tovarna.kupec()
    kupec = prijavi("kupec@test.si")

    assert kupec.get("/kmetovalec/porocila").status_code == 403


def test_neprijavljen_je_preusmerjen(client):
    odgovor = client.get("/kmetovalec/porocila")

    assert odgovor.status_code == 302
    assert odgovor.headers["Location"] == "/"
