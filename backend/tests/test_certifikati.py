"""Testi za specifikacijo 002 – certifikati kakovosti (docs/specs/002-certifikati-kakovosti)."""

from types import SimpleNamespace

import pytest

from certifikati import preveri_certifikat
from models import Certifikat, Kmetija, db

OPIS = "Certifikat Zveze ekoloških kmetov."


def _certifikati(app, kmetija_id):
    with app.app_context():
        return [(c.naziv, c.opis) for c in Certifikat.query.filter_by(kmetija_id=kmetija_id).order_by(Certifikat.naziv)]


# validacija (Z2, Z3) #
def test_preveri_certifikat_obreze_presledke():
    assert preveri_certifikat("  Ekološka pridelava ", f" {OPIS} ", []) == ("Ekološka pridelava", OPIS, [])


@pytest.mark.parametrize(
    ("naziv", "opis", "napaka"),
    [
        ("", OPIS, "Vnesite naziv"),
        ("   ", OPIS, "Vnesite naziv"),
        ("Bio", "", "Vnesite opis"),
        ("x" * 151, OPIS, "največ 150"),
        ("Bio", "x" * 2001, "največ 2000"),
    ],
)
def test_preveri_certifikat_zavrne_neveljavne_vnose(naziv, opis, napaka):
    _, _, napake = preveri_certifikat(naziv, opis, [])

    assert len(napake) == 1
    assert napaka in napake[0]


def test_preveri_certifikat_podvojen_naziv_s_sumniki():
    obstojeci = [SimpleNamespace(id=1, naziv="Ekološka pridelava")]

    _, _, napake = preveri_certifikat("EKOLOŠKA pridelava", OPIS, obstojeci)
    _, _, pri_urejanju = preveri_certifikat("EKOLOŠKA pridelava", OPIS, obstojeci, izkljuci_id=1)

    assert napake == ["Certifikat s tem nazivom že obstaja."]
    assert pri_urejanju == []


# poti (K1–K7) #
def test_kmetovalec_doda_certifikat_viden_na_profilu(app, tovarna, prijavi):
    _, kmetija_id = tovarna.kmet()
    kmet = prijavi("kmet@test.si")

    odgovor = kmet.post("/kmetovalec/certifikati", data={"naziv": "Ekološka pridelava", "opis": OPIS})

    assert odgovor.status_code == 302
    assert _certifikati(app, kmetija_id) == [("Ekološka pridelava", OPIS)]
    assert "Ekološka pridelava" in kmet.get("/kmetovalec/certifikati").get_data(as_text=True)
    assert OPIS in kmet.get(f"/kmetije/{kmetija_id}").get_data(as_text=True)


@pytest.mark.parametrize(
    "podatki", [{"naziv": "", "opis": OPIS}, {"naziv": "Bio", "opis": ""}, {"naziv": "x" * 151, "opis": OPIS}]
)
def test_neveljaven_certifikat(app, tovarna, prijavi, podatki):
    _, kmetija_id = tovarna.kmet()
    kmet = prijavi("kmet@test.si")

    odgovor = kmet.post("/kmetovalec/certifikati", data=podatki)

    assert odgovor.status_code == 400
    assert "sporocilo" in odgovor.get_data(as_text=True)
    assert _certifikati(app, kmetija_id) == []


def test_podvojen_naziv_ne_glede_na_velike_crke(app, tovarna, prijavi):
    _, kmetija_id = tovarna.kmet()
    tovarna.certifikat(kmetija_id)
    kmet = prijavi("kmet@test.si")

    odgovor = kmet.post("/kmetovalec/certifikati", data={"naziv": "ekološka PRIDELAVA", "opis": "Drugi opis"})

    assert odgovor.status_code == 400
    assert "Certifikat s tem nazivom že obstaja." in odgovor.get_data(as_text=True)
    assert len(_certifikati(app, kmetija_id)) == 1


def test_enak_naziv_na_drugi_kmetiji(app, tovarna, prijavi):
    _, prva = tovarna.kmet()
    tovarna.certifikat(prva)
    _, druga = tovarna.kmet(email="druga@test.si", naziv="Druga")
    kmet = prijavi("druga@test.si")

    kmet.post("/kmetovalec/certifikati", data={"naziv": "Ekološka pridelava", "opis": OPIS})

    assert _certifikati(app, druga) == [("Ekološka pridelava", OPIS)]


def test_urejanje_certifikata(app, tovarna, prijavi):
    _, kmetija_id = tovarna.kmet()
    certifikat_id = tovarna.certifikat(kmetija_id)
    kmet = prijavi("kmet@test.si")

    obrazec = kmet.get(f"/kmetovalec/certifikati/{certifikat_id}/uredi").get_data(as_text=True)
    odgovor = kmet.post(
        f"/kmetovalec/certifikati/{certifikat_id}/uredi", data={"naziv": "Zaščitena označba", "opis": "Nov opis"}
    )

    assert 'value="Ekološka pridelava"' in obrazec
    assert odgovor.status_code == 302
    assert _certifikati(app, kmetija_id) == [("Zaščitena označba", "Nov opis")]
    assert "Zaščitena označba" in kmet.get(f"/kmetije/{kmetija_id}").get_data(as_text=True)


def test_urejanje_v_obstojec_naziv_je_zavrnjeno(app, tovarna, prijavi):
    _, kmetija_id = tovarna.kmet()
    tovarna.certifikat(kmetija_id, naziv="A")
    drugi = tovarna.certifikat(kmetija_id, naziv="B")
    kmet = prijavi("kmet@test.si")

    odgovor = kmet.post(f"/kmetovalec/certifikati/{drugi}/uredi", data={"naziv": "a", "opis": OPIS})

    assert odgovor.status_code == 400
    assert [n for n, _ in _certifikati(app, kmetija_id)] == ["A", "B"]


def test_brisanje_certifikata(app, tovarna, prijavi):
    _, kmetija_id = tovarna.kmet()
    certifikat_id = tovarna.certifikat(kmetija_id)
    kmet = prijavi("kmet@test.si")

    potrditev = kmet.get(f"/kmetovalec/certifikati/{certifikat_id}/izbrisi").get_data(as_text=True)
    odgovor = kmet.post(f"/kmetovalec/certifikati/{certifikat_id}/izbrisi")

    assert "Ali res želite izbrisati certifikat" in potrditev
    assert odgovor.status_code == 302
    assert _certifikati(app, kmetija_id) == []
    assert "Kmetija nima navedenih certifikatov." in kmet.get(f"/kmetije/{kmetija_id}").get_data(as_text=True)


def test_tuj_certifikat_vrne_404(app, tovarna, prijavi):
    tovarna.kmet()
    _, tuja = tovarna.kmet(email="tuj@test.si", naziv="Tuja")
    tuj_certifikat = tovarna.certifikat(tuja)
    kmet = prijavi("kmet@test.si")

    assert kmet.get(f"/kmetovalec/certifikati/{tuj_certifikat}/uredi").status_code == 404
    assert kmet.post(f"/kmetovalec/certifikati/{tuj_certifikat}/izbrisi").status_code == 404
    assert (
        kmet.post(f"/kmetovalec/certifikati/{tuj_certifikat}/uredi", data={"naziv": "X", "opis": "Y"}).status_code
        == 404
    )
    assert _certifikati(app, tuja) == [("Ekološka pridelava", OPIS)]


def test_kupec_403_a_vidi_certifikate_na_profilu(tovarna, prijavi):
    tovarna.kupec()
    _, kmetija_id = tovarna.kmet()
    tovarna.certifikat(kmetija_id)
    kupec = prijavi("kupec@test.si")

    assert kupec.get("/kmetovalec/certifikati").status_code == 403
    assert "Ekološka pridelava" in kupec.get(f"/kmetije/{kmetija_id}").get_data(as_text=True)


def test_neprijavljen_preusmerjen(client):
    odgovor = client.get("/kmetovalec/certifikati")

    assert odgovor.status_code == 302
    assert odgovor.headers["Location"] == "/"


def test_brisanje_kmetije_v_bazi_izbrise_certifikate(app, tovarna):
    _, kmetija_id = tovarna.kmet()
    tovarna.certifikat(kmetija_id)

    with app.app_context():
        db.session.delete(db.session.get(Kmetija, kmetija_id))
        db.session.commit()
        assert Certifikat.query.count() == 0
