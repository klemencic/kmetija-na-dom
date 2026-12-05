"""Testi frontenda: izris Jinja predlog z nadzorovanim kontekstom (brez baze in poti)."""

import pathlib
import re
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from flask import render_template

from app import datum, evro, kolicina
from porocila import Porocilo, VrsticaIzdelka

FRONTEND = pathlib.Path(__file__).resolve().parents[1]


def _kmet():
    return SimpleNamespace(is_authenticated=True, vloga="kmetovalec", kmetija=SimpleNamespace(id=7))


def _kupec():
    return SimpleNamespace(is_authenticated=True, vloga="kupec", kmetija=None)


def _kmetija(**polja):
    privzeto = {
        "id": 7,
        "naziv": "Kmetija Novak",
        "naslov": "Vas 1",
        "kraj": SimpleNamespace(naziv="Kranj"),
        "kraj_id": 1,
        "tip": "ekoloska",
        "informacije": None,
        "certifikati": [],
    }
    privzeto.update(polja)
    return SimpleNamespace(**privzeto)


def _izris(app, predloga, **kontekst):
    with app.test_request_context():
        return render_template(predloga, **kontekst)


# filtri #
def test_filter_evro_uporablja_decimalno_vejico():
    assert evro(Decimal("2.5")) == "2,50"
    assert evro(0) == "0,00"


def test_filter_kolicina_odstrani_odvecne_nicle():
    assert kolicina(Decimal("2.500")) == "2,5"
    assert kolicina(Decimal("10.000")) == "10"


def test_filter_datum():
    assert datum(datetime(2026, 12, 5, 9, 3)) == "05. 12. 2026 09:03"
    assert datum(None) == ""


# meni glede na vlogo #
def test_meni_kmetovalca_na_profilu_kmetije(app):
    html = _izris(
        app, "kmetija.html", current_user=_kmet(), kmetija=_kmetija(), ocene=[], povprecna_ocena=None, stevilo_ocen=0
    )

    assert 'href="/inventar"' in html
    assert 'href="/kmetovalec/narocila"' in html
    assert 'href="/kosarica"' not in html
    assert "Kmetija še nima ocen." in html


def test_meni_kupca_na_profilu_kmetije(app):
    html = _izris(
        app, "kmetija.html", current_user=_kupec(), kmetija=_kmetija(), ocene=[], povprecna_ocena=None, stevilo_ocen=0
    )

    assert 'href="/kosarica"' in html
    assert 'href="/inventar"' not in html


@pytest.mark.parametrize(
    ("stevilo", "beseda"),
    [(1, "1 ocena"), (2, "2 oceni"), (3, "3 ocene"), (5, "5 ocen"), (101, "101 ocena")],
)
def test_sklanjanje_stevila_ocen(app, stevilo, beseda):
    html = _izris(
        app,
        "kmetija.html",
        current_user=_kupec(),
        kmetija=_kmetija(),
        ocene=[],
        povprecna_ocena=4.0,
        stevilo_ocen=stevilo,
    )

    assert f"4,0 / 5 ({beseda})" in html


def test_prazna_kosarica(app):
    html = _izris(app, "kosarica.html", current_user=_kupec(), bloki=[], skupni_znesek=Decimal("0"))

    assert "Košarica je prazna." in html


# statične zahteve #
def test_vse_predloge_so_v_slovenscini_in_uporabljajo_skupni_css():
    for pot in FRONTEND.glob("*.html"):
        vsebina = pot.read_text(encoding="utf-8")
        assert '<html lang="sl">' in vsebina, pot.name
        assert 'href="/style.css"' in vsebina, pot.name


def test_slike_v_predlogah_imajo_alt_besedilo():
    for pot in FRONTEND.glob("*.html"):
        for img in re.findall(r"<img\b[^>]*>", pot.read_text(encoding="utf-8")):
            assert "alt=" in img, f"{pot.name}: {img}"


# poročila kmetovalca (specifikacija 001) #
def _porocilo(**polja):
    privzeto = {
        "od": date(2026, 10, 1),
        "do": date(2026, 10, 20),
        "stevilo_narocil": 28,
        "prihodek": Decimal("348.60"),
        "kolicine_po_enotah": {"kg": Decimal("179.6"), "kos": Decimal("12")},
        "izdelki": [VrsticaIzdelka("Korenje", "kg", Decimal("55"), Decimal("132.00"), Decimal("37.9"))],
    }
    privzeto.update(polja)
    return Porocilo(**privzeto)


def _kmet_s_kmetijo():
    return SimpleNamespace(is_authenticated=True, vloga="kmetovalec", kmetija=SimpleNamespace(id=7, naziv="Pri Novaku"))


def test_porocilo_prikaze_kartici_in_tabelo(app):
    html = _izris(
        app, "kmetovalec-porocila.html", current_user=_kmet_s_kmetijo(), porocilo=_porocilo(), napake=[], od="", do=""
    )

    assert "348,60 €" in html
    assert "28 zaprtih naročil" in html
    assert "179,6 kg · 12 kos" in html
    assert "<td>55 kg</td>" in html
    assert "37,9 %" in html
    assert "od 1. 10. 2026 do 20. 10. 2026" in html


def test_porocilo_brez_prodaje(app):
    html = _izris(
        app,
        "kmetovalec-porocila.html",
        current_user=_kmet_s_kmetijo(),
        porocilo=_porocilo(stevilo_narocil=0, prihodek=Decimal("0"), kolicine_po_enotah={}, izdelki=[]),
        napake=[],
        od="",
        do="",
    )

    assert "V izbranem obdobju ni zaprtih naročil." in html
    assert "0,00 €" in html


def test_porocilo_z_napako_ne_prikaze_podatkov(app):
    html = _izris(
        app,
        "kmetovalec-porocila.html",
        current_user=_kmet_s_kmetijo(),
        porocilo=None,
        napake=["Datum mora biti v obliki LLLL-MM-DD."],
        od="abc",
        do="",
    )

    assert "Datum mora biti v obliki LLLL-MM-DD." in html
    assert "Prodane količine" not in html
    assert 'value="abc"' in html


def test_povezava_porocila_v_meniju_vseh_strani_kmetovalca():
    strani_kmetovalca = [p for p in FRONTEND.glob("*.html") if 'href="/inventar"' in p.read_text(encoding="utf-8")]

    assert len(strani_kmetovalca) >= 8
    for pot in strani_kmetovalca:
        assert 'href="/kmetovalec/porocila"' in pot.read_text(encoding="utf-8"), pot.name


# certifikati (specifikacija 002) #
def test_seznam_certifikatov_in_prazno_stanje(app):
    certifikat = SimpleNamespace(id=3, naziv="Ekološka pridelava", opis="Zveza ekoloških kmetov")
    poln = _izris(
        app, "certifikati.html", current_user=_kmet_s_kmetijo(), certifikati=[certifikat], podatki={}, napake=[]
    )
    prazen = _izris(app, "certifikati.html", current_user=_kmet_s_kmetijo(), certifikati=[], podatki={}, napake=[])

    assert "Ekološka pridelava" in poln
    assert 'href="/kmetovalec/certifikati/3/uredi"' in poln
    assert "Kmetija še nima certifikatov." in prazen


def test_obrazec_certifikata_ohrani_vnos_in_prikaze_napake(app):
    html = _izris(
        app,
        "certifikati.html",
        current_user=_kmet_s_kmetijo(),
        certifikati=[],
        podatki={"naziv": "Bio", "opis": ""},
        napake=["Vnesite opis certifikata."],
    )

    assert 'value="Bio"' in html
    assert "Vnesite opis certifikata." in html


def test_profil_kmetije_prikaze_certifikate(app):
    certifikat = SimpleNamespace(naziv="Zaščitena označba porekla", opis="Kraški pršut")
    html = _izris(
        app,
        "kmetija.html",
        current_user=_kupec(),
        kmetija=_kmetija(certifikati=[certifikat]),
        ocene=[],
        povprecna_ocena=None,
        stevilo_ocen=0,
    )

    assert "Certifikati kakovosti" in html
    assert "Zaščitena označba porekla" in html


def test_povezava_certifikati_v_meniju_vseh_strani_kmetovalca():
    strani_kmetovalca = [p for p in FRONTEND.glob("*.html") if 'href="/inventar"' in p.read_text(encoding="utf-8")]

    assert len(strani_kmetovalca) >= 11
    for pot in strani_kmetovalca:
        assert 'href="/kmetovalec/certifikati"' in pot.read_text(encoding="utf-8"), pot.name
