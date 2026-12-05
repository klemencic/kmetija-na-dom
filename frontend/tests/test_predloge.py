"""Testi frontenda: izris Jinja predlog z nadzorovanim kontekstom (brez baze in poti)."""

import pathlib
import re
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from flask import render_template

from app import datum, evro, kolicina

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
