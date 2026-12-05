from decimal import Decimal
from types import SimpleNamespace

from models import Izdelek, Narocilo, db
from nakup import _napaka_kolicine


def _izdelek(enota="kg", zaloga="10"):
    return SimpleNamespace(naziv="Jabolka", enota=enota, zaloga=Decimal(zaloga))


def test_napaka_kolicine_preveri_korak_in_zalogo():
    assert _napaka_kolicine(_izdelek(), Decimal("1.5")) is None
    assert "večkratnik 0,5" in _napaka_kolicine(_izdelek(), Decimal("1.2"))
    assert "večkratnik 1" in _napaka_kolicine(_izdelek(enota="kos"), Decimal("1.5"))
    assert "presega trenutno zalogo" in _napaka_kolicine(_izdelek(zaloga="2"), Decimal("3"))
    assert "večjo od 0" in _napaka_kolicine(_izdelek(), Decimal("0"))
    assert "večjo od 0" in _napaka_kolicine(_izdelek(), None)


def test_kosarica_prikaze_skupni_znesek(tovarna, prijavi):
    tovarna.kupec()
    _, kmetija_id = tovarna.kmet()
    izdelek_id = tovarna.izdelek(kmetija_id, cena="2.50")
    kupec = prijavi("kupec@test.si")

    kupec.post("/kosarica/dodaj", data={"izdelek_id": izdelek_id, "kolicina": "2"})
    kupec.post("/kosarica/dodaj", data={"izdelek_id": izdelek_id, "kolicina": "1,5"})

    assert "8,75 €" in kupec.get("/kosarica").get_data(as_text=True)


def test_dodajanje_cez_zalogo_ni_mogoce(tovarna, prijavi):
    tovarna.kupec()
    _, kmetija_id = tovarna.kmet()
    izdelek_id = tovarna.izdelek(kmetija_id, zaloga="1")
    kupec = prijavi("kupec@test.si")

    odgovor = kupec.post("/kosarica/dodaj", data={"izdelek_id": izdelek_id, "kolicina": "5"}, follow_redirects=True)

    assert "presega trenutno zalogo" in odgovor.get_data(as_text=True)
    with kupec.session_transaction() as seja:
        assert seja.get("kosarica", {}) == {}


def test_oddaja_razdeli_narocilo_po_kmetijah_in_zmanjsa_zalogo(app, tovarna, prijavi):
    kupec_id = tovarna.kupec()
    _, k1 = tovarna.kmet(email="k1@test.si", naziv="Prva")
    _, k2 = tovarna.kmet(email="k2@test.si", naziv="Druga")
    i1 = tovarna.izdelek(k1, cena="2.00", zaloga="10")
    i2 = tovarna.izdelek(k2, naziv="Jajca", cena="0.30", zaloga="30", enota="kos", kategorija="jajca")
    kupec = prijavi("kupec@test.si")
    kupec.post("/kosarica/dodaj", data={"izdelek_id": i1, "kolicina": "3"})
    kupec.post("/kosarica/dodaj", data={"izdelek_id": i2, "kolicina": "10"})

    odgovor = kupec.post("/narocilo/oddaj")

    assert odgovor.headers["Location"] == "/narocilo/oddano"
    with app.app_context():
        narocila = Narocilo.query.order_by(Narocilo.kmetija_id).all()
        assert [(n.kmetija_id, n.skupni_znesek, n.status) for n in narocila] == [
            (k1, Decimal("6.00"), "caka-na-potrditev"),
            (k2, Decimal("3.00"), "caka-na-potrditev"),
        ]
        assert all(n.kupec_id == kupec_id and n.datum_narocila is not None for n in narocila)
        assert db.session.get(Izdelek, i1).zaloga == Decimal("7")
        assert db.session.get(Izdelek, i2).zaloga == Decimal("20")

    potrditev = kupec.get("/narocilo/oddano").get_data(as_text=True)
    assert "Vas 1" in potrditev


def test_oddaja_zavrne_ce_je_zaloga_medtem_padla(app, tovarna, prijavi):
    tovarna.kupec()
    _, kmetija_id = tovarna.kmet()
    izdelek_id = tovarna.izdelek(kmetija_id, zaloga="5")
    kupec = prijavi("kupec@test.si")
    kupec.post("/kosarica/dodaj", data={"izdelek_id": izdelek_id, "kolicina": "4"})
    with app.app_context():
        db.session.get(Izdelek, izdelek_id).zaloga = Decimal("2")
        db.session.commit()

    odgovor = kupec.post("/narocilo/oddaj", follow_redirects=True)

    assert "Naročilo ni bilo oddano" in odgovor.get_data(as_text=True)
    with app.app_context():
        assert Narocilo.query.count() == 0


def test_kmetovalec_ne_more_v_kosarico(tovarna, prijavi):
    tovarna.kmet()
    kmet = prijavi("kmet@test.si")

    assert kmet.get("/kosarica").status_code == 403
