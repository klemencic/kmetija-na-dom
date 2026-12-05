import io
import os
from decimal import Decimal

from models import Izdelek, db


def _obrazec(slika=None, **polja):
    podatki = {
        "naziv": "Korenje",
        "kategorija": "zelenjava",
        "opis": "Domače korenje",
        "cena": "1,80",
        "enota": "kg",
        "zaloga": "25",
    }
    podatki.update(polja)
    if slika is not None:
        podatki["slika"] = slika
    return podatki


def test_kmetovalec_doda_izdelek_s_sliko(app, tovarna, prijavi, slika_png):
    tovarna.kmet()
    kmet = prijavi("kmet@test.si")

    odgovor = kmet.post("/inventar/nov", data=_obrazec(slika=slika_png()), content_type="multipart/form-data")

    assert odgovor.status_code == 302
    with app.app_context():
        izdelek = Izdelek.query.one()
        assert izdelek.cena == Decimal("1.80")
        assert izdelek.slika.endswith(".png")
        assert os.path.exists(os.path.join(app.config["SLIKE_DIR"], izdelek.slika))


def test_negativna_cena_in_zaloga_sta_zavrnjeni(app, tovarna, prijavi, slika_png):
    tovarna.kmet()
    kmet = prijavi("kmet@test.si")

    odgovor = kmet.post(
        "/inventar/nov", data=_obrazec(slika=slika_png(), cena="-1", zaloga="-5"), content_type="multipart/form-data"
    )

    besedilo = odgovor.get_data(as_text=True)
    assert odgovor.status_code == 400
    assert "Cena mora biti število" in besedilo
    assert "Zaloga mora biti število" in besedilo
    with app.app_context():
        assert Izdelek.query.count() == 0


def test_enota_kos_zahteva_celo_zalogo(tovarna, prijavi, slika_png):
    tovarna.kmet()
    kmet = prijavi("kmet@test.si")

    odgovor = kmet.post(
        "/inventar/nov", data=_obrazec(slika=slika_png(), enota="kos", zaloga="2.5"), content_type="multipart/form-data"
    )

    assert odgovor.status_code == 400
    assert "celo število" in odgovor.get_data(as_text=True)


def test_slika_mora_biti_jpg_ali_png(tovarna, prijavi):
    tovarna.kmet()
    kmet = prijavi("kmet@test.si")

    odgovor = kmet.post(
        "/inventar/nov",
        data=_obrazec(slika=(io.BytesIO(b"GIF89a-ni-slika"), "slika.gif")),
        content_type="multipart/form-data",
    )

    assert odgovor.status_code == 400
    assert "JPG ali PNG" in odgovor.get_data(as_text=True)


def test_urejanje_posodobi_zalogo(app, tovarna, prijavi):
    _, kmetija_id = tovarna.kmet()
    izdelek_id = tovarna.izdelek(kmetija_id)
    kmet = prijavi("kmet@test.si")

    odgovor = kmet.post(f"/inventar/{izdelek_id}/uredi", data=_obrazec(naziv="Jabolka", zaloga="3,5"))

    assert odgovor.status_code == 302
    with app.app_context():
        assert db.session.get(Izdelek, izdelek_id).zaloga == Decimal("3.5")


def test_brisanje_izdelek_le_skrije(app, tovarna, prijavi):
    _, kmetija_id = tovarna.kmet()
    izdelek_id = tovarna.izdelek(kmetija_id)
    kmet = prijavi("kmet@test.si")

    kmet.post(f"/inventar/{izdelek_id}/izbrisi")

    with app.app_context():
        assert db.session.get(Izdelek, izdelek_id).aktiven is False
    assert kmet.get(f"/inventar/{izdelek_id}/uredi").status_code == 404


def test_tuj_izdelek_ni_dostopen(tovarna, prijavi):
    tovarna.kmet()
    _, tuja_kmetija = tovarna.kmet(email="drugi@test.si", naziv="Druga kmetija")
    tuj_izdelek = tovarna.izdelek(tuja_kmetija)
    kmet = prijavi("kmet@test.si")

    assert kmet.get(f"/inventar/{tuj_izdelek}/uredi").status_code == 404


def test_kupec_nima_dostopa_do_inventarja(tovarna, prijavi):
    tovarna.kupec()
    kupec = prijavi("kupec@test.si")

    assert kupec.get("/inventar").status_code == 403
