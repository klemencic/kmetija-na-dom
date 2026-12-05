from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from models import Izdelek, Narocilo, Ocena, db


@pytest.fixture
def narocilo(tovarna):
    """Kupec je pri kmetiji naročil 2 kg jabolk (zaloga po naročilu: 8 kg)."""
    kupec_id = tovarna.kupec()
    _, kmetija_id = tovarna.kmet()
    izdelek_id = tovarna.izdelek(kmetija_id, zaloga="8")
    narocilo_id = tovarna.narocilo(kupec_id, kmetija_id, [(izdelek_id, 2)])
    return SimpleNamespace(narocilo=narocilo_id, izdelek=izdelek_id, kmetija=kmetija_id)


def _stanje(app, narocilo_id):
    with app.app_context():
        return db.session.get(Narocilo, narocilo_id).status


# kmetovalec: pregled in stanja (US-05) #
def test_kmetovalec_vidi_narocilo_s_kupcem_in_izdelki(narocilo, prijavi):
    kmet = prijavi("kmet@test.si")

    besedilo = kmet.get("/kmetovalec/narocila").get_data(as_text=True)

    assert "Ana Kos" in besedilo
    assert "Jabolka" in besedilo


def test_celoten_dovoljen_potek_stanj(app, narocilo, prijavi):
    kmet = prijavi("kmet@test.si")

    for stanje in ("potrjeno", "v-pripravi", "za-prevzem", "zaprto"):
        kmet.post(f"/kmetovalec/narocila/{narocilo.narocilo}/stanje", data={"stanje": stanje})
        assert _stanje(app, narocilo.narocilo) == stanje

    with app.app_context():
        assert db.session.get(Narocilo, narocilo.narocilo).datum_zaprtja is not None


def test_nedovoljen_prehod_je_zavrnjen(app, narocilo, prijavi):
    kmet = prijavi("kmet@test.si")

    odgovor = kmet.post(
        f"/kmetovalec/narocila/{narocilo.narocilo}/stanje", data={"stanje": "zaprto"}, follow_redirects=True
    )

    assert "ni mogoče preiti" in odgovor.get_data(as_text=True)
    assert _stanje(app, narocilo.narocilo) == "caka-na-potrditev"


def test_zavrnitev_vrne_zalogo(app, narocilo, prijavi):
    kmet = prijavi("kmet@test.si")

    kmet.post(f"/kmetovalec/narocila/{narocilo.narocilo}/stanje", data={"stanje": "zavrnjeno"})

    with app.app_context():
        assert db.session.get(Izdelek, narocilo.izdelek).zaloga == Decimal("10")
    # zavrnjeno je končno stanje #
    kmet.post(f"/kmetovalec/narocila/{narocilo.narocilo}/stanje", data={"stanje": "potrjeno"})
    assert _stanje(app, narocilo.narocilo) == "zavrnjeno"


def test_tuja_kmetija_ne_more_spreminjati_narocila(app, narocilo, tovarna, prijavi):
    tovarna.kmet(email="tuj@test.si", naziv="Tuja")
    tuj = prijavi("tuj@test.si")

    odgovor = tuj.post(f"/kmetovalec/narocila/{narocilo.narocilo}/stanje", data={"stanje": "potrjeno"})

    assert odgovor.status_code == 404
    assert _stanje(app, narocilo.narocilo) == "caka-na-potrditev"


# kupec: ocenjevanje (US-06) #
def test_ocena_ni_mogoca_pred_24_urami(app, narocilo, tovarna, prijavi):
    tovarna.zapri_v_bazi_pred(narocilo.narocilo, timedelta(hours=2))
    kupec = prijavi("kupec@test.si")

    odgovor = kupec.post(f"/narocila/{narocilo.narocilo}/ocena", data={"ocena": "5", "komentar": "Super"})

    assert odgovor.status_code == 400
    assert "24 ur" in odgovor.get_data(as_text=True)
    with app.app_context():
        assert Ocena.query.count() == 0


def test_ocena_po_24_urah_in_povprecje_na_profilu(app, narocilo, tovarna, prijavi):
    tovarna.zapri_v_bazi_pred(narocilo.narocilo, timedelta(hours=25))
    kupec = prijavi("kupec@test.si")

    odgovor = kupec.post(f"/narocila/{narocilo.narocilo}/ocena", data={"ocena": "4", "komentar": "Dobra jabolka"})
    ponovno = kupec.post(f"/narocila/{narocilo.narocilo}/ocena", data={"ocena": "1", "komentar": "Še enkrat"})

    assert odgovor.status_code == 302
    assert ponovno.status_code == 400
    profil = kupec.get(f"/kmetije/{narocilo.kmetija}").get_data(as_text=True)
    assert "4,0 / 5 (1 ocena)" in profil
    assert "Dobra jabolka" in profil


def test_ocena_zahteva_vrednost_in_komentar(narocilo, tovarna, prijavi):
    tovarna.zapri_v_bazi_pred(narocilo.narocilo, timedelta(days=2))
    kupec = prijavi("kupec@test.si")

    besedilo = kupec.post(f"/narocila/{narocilo.narocilo}/ocena", data={"ocena": "7", "komentar": " "}).get_data(
        as_text=True
    )

    assert "od 1 do 5" in besedilo
    assert "Napišite komentar" in besedilo
