from auth import _varna_naslednja
from models import Kmetija, Uporabnik, db


def _registracija(client, **polja):
    podatki = {"ime": "Ana", "priimek": "Kos", "email": "ana@test.si", "geslo": "geslo123", "vloga": "kupec"}
    podatki.update(polja)
    return client.post("/registracija", data=podatki)


def test_registracija_kupca_shrani_zgosceno_geslo(app, client):
    odgovor = _registracija(client)

    assert odgovor.status_code == 302
    assert odgovor.headers["Location"].endswith("/prijava")
    with app.app_context():
        uporabnik = Uporabnik.query.filter_by(email="ana@test.si").one()
        assert uporabnik.vloga == "kupec"
        assert uporabnik.geslo.startswith("$2b$")
        assert uporabnik.geslo != "geslo123"


def test_registracija_kmetovalca_ustvari_kmetijo(app, client):
    with app.app_context():
        kraj_id = db.session.execute(db.text("SELECT id FROM kraj WHERE naziv = 'Kranj'")).scalar_one()

    odgovor = _registracija(
        client,
        email="kmet@test.si",
        vloga="kmetovalec",
        naziv_kmetije="Pri Janezu",
        naslov="Vas 2",
        kraj_id=str(kraj_id),
        tip="integrirana",
    )

    assert odgovor.status_code == 302
    with app.app_context():
        kmetija = Kmetija.query.one()
        assert kmetija.naziv == "Pri Janezu"
        assert kmetija.kmetovalec.email == "kmet@test.si"


def test_registracija_zavrne_podvojen_email(client, tovarna):
    tovarna.kupec(email="ana@test.si")

    odgovor = _registracija(client, email="ANA@test.si ")

    assert odgovor.status_code == 400
    assert "že registriran" in odgovor.get_data(as_text=True)


def test_registracija_zavrne_neveljavne_podatke(app, client):
    odgovor = _registracija(client, email="brez-afne", vloga="admin", geslo="")

    besedilo = odgovor.get_data(as_text=True)
    assert odgovor.status_code == 400
    assert "veljaven e-poštni naslov" in besedilo
    assert "Vnesite geslo" in besedilo
    assert "Izberite vlogo" in besedilo
    with app.app_context():
        assert Uporabnik.query.count() == 0


def test_registracija_kmetovalca_brez_podatkov_kmetije(client):
    odgovor = _registracija(client, vloga="kmetovalec")

    besedilo = odgovor.get_data(as_text=True)
    assert odgovor.status_code == 400
    assert "naziv kmetije" in besedilo
    assert "najbližji kraj" in besedilo


def test_prijava_preusmeri_glede_na_vlogo(client, tovarna):
    tovarna.kupec()
    _, kmetija_id = tovarna.kmet()

    kupec = client.post("/prijava", data={"email": "kupec@test.si", "geslo": "geslo123"})
    client.get("/odjava")
    kmet = client.post("/prijava", data={"email": "kmet@test.si", "geslo": "geslo123"})

    assert kupec.headers["Location"] == "/kmetije"
    assert kmet.headers["Location"] == f"/kmetije/{kmetija_id}"


def test_prijava_z_napacnim_geslom(client, tovarna):
    tovarna.kupec()

    odgovor = client.post("/prijava", data={"email": "kupec@test.si", "geslo": "napacno"})

    assert odgovor.status_code == 401
    assert "Napačen e-poštni naslov ali geslo" in odgovor.get_data(as_text=True)


def test_neprijavljen_uporabnik_je_preusmerjen_na_vstop(client):
    odgovor = client.get("/kmetije")

    assert odgovor.status_code == 302
    assert odgovor.headers["Location"] == "/"


def test_varna_naslednja_zavrne_zunanje_naslove():
    assert _varna_naslednja("/izdelki") == "/izdelki"
    assert _varna_naslednja("//zlobno.si") is None
    assert _varna_naslednja("https://zlobno.si") is None
    assert _varna_naslednja("") is None
