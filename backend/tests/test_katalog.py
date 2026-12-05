import pytest

from models import Kraj
from razdalje import razdalje_od


@pytest.fixture
def ponudba(tovarna):
    """Dve kmetiji: ekološka v Ljubljani in integrirana v Mariboru."""
    tovarna.kupec()
    _, lj = tovarna.kmet(email="lj@test.si", naziv="Ljubljanska", kraj="Ljubljana", tip="ekoloska")
    _, mb = tovarna.kmet(email="mb@test.si", naziv="Mariborska", kraj="Maribor", tip="integrirana")
    tovarna.izdelek(lj, naziv="Jabolka", cena="2.00", kategorija="sadje")
    tovarna.izdelek(lj, naziv="Med cvetlični", cena="9.00", kategorija="med", enota="kos")
    tovarna.izdelek(mb, naziv="Hruške", cena="3.00", kategorija="sadje")
    tovarna.izdelek(mb, naziv="Krompir", cena="0.90", kategorija="zelenjava", zaloga="0")
    return lj, mb


def test_filter_po_ceni(ponudba, prijavi):
    kupec = prijavi("kupec@test.si")

    besedilo = kupec.get("/izdelki?cena_od=2,5&cena_do=5").get_data(as_text=True)

    assert "Hruške" in besedilo
    assert "Jabolka" not in besedilo
    assert "Med cvetlični" not in besedilo


def test_filter_po_kategoriji_in_tipu_kmetije(ponudba, prijavi):
    kupec = prijavi("kupec@test.si")

    besedilo = kupec.get("/izdelki?kategorija=sadje&tip=ekoloska").get_data(as_text=True)

    assert "Jabolka" in besedilo
    assert "Hruške" not in besedilo


def test_izdelki_brez_zaloge_niso_prikazani(ponudba, prijavi):
    kupec = prijavi("kupec@test.si")

    assert "Krompir" not in kupec.get("/izdelki").get_data(as_text=True)


def test_rezultat_vsebuje_ceno_enoto_in_kmetijo(ponudba, prijavi):
    kupec = prijavi("kupec@test.si")

    besedilo = kupec.get("/izdelki?iskanje=med").get_data(as_text=True)

    assert "9,00 € / kos" in besedilo
    assert "Ljubljanska" in besedilo


def test_filter_po_oddaljenosti(app, ponudba, prijavi):
    kupec = prijavi("kupec@test.si")
    with app.app_context():
        kranj = Kraj.query.filter_by(naziv="Kranj").one().id

    besedilo = kupec.get(f"/izdelki?kraj_id={kranj}&oddaljenost=50").get_data(as_text=True)

    assert "Jabolka" in besedilo  # Kranj–Ljubljana 30 km
    assert "Hruške" not in besedilo  # Maribor je dlje od 50 km


def test_dijkstra_najde_najkrajso_pot(app):
    with app.app_context():
        id_kraja = {k.naziv: k.id for k in Kraj.query.all()}
        razdalje = razdalje_od(id_kraja["Kranj"])

    assert razdalje[id_kraja["Kranj"]] == 0
    assert razdalje[id_kraja["Ljubljana"]] == 30
    # Kranj → Kamnik → Domžale (25 + 12) je krajše od Kranj → Ljubljana → Domžale (30 + 15) #
    assert razdalje[id_kraja["Domžale"]] == 37
    assert razdalje[id_kraja["Koper"]] == 130  # Kranj → Ljubljana → Postojna → Koper


def test_seznam_kmetij_razvrsti_po_oddaljenosti(app, ponudba, prijavi):
    kupec = prijavi("kupec@test.si")
    with app.app_context():
        ptuj = Kraj.query.filter_by(naziv="Ptuj").one().id

    besedilo = kupec.get(f"/kmetije?kraj_id={ptuj}").get_data(as_text=True)

    assert besedilo.index("Mariborska") < besedilo.index("Ljubljanska")
