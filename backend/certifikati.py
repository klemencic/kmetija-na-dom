from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError

from auth import zahteva_vlogo
from models import Certifikat, db

certifikati = Blueprint("certifikati", __name__)

NAJDALJSI_NAZIV = 150
NAJDALJSI_OPIS = 2000
NAPAKA_PODVOJEN = "Certifikat s tem nazivom že obstaja."


# validacija (uporablja jo tudi JSON API) #
def preveri_certifikat(naziv, opis, obstojeci, izkljuci_id=None):
    """Vrne (naziv, opis, napake). obstojeci: certifikati kmetije; izkljuci_id: certifikat, ki ga urejamo."""
    naziv = (naziv or "").strip()
    opis = (opis or "").strip()
    napake = []

    if not naziv:
        napake.append("Vnesite naziv certifikata.")
    elif len(naziv) > NAJDALJSI_NAZIV:
        napake.append(f"Naziv je lahko dolg največ {NAJDALJSI_NAZIV} znakov.")
    if not opis:
        napake.append("Vnesite opis certifikata.")
    elif len(opis) > NAJDALJSI_OPIS:
        napake.append(f"Opis je lahko dolg največ {NAJDALJSI_OPIS} znakov.")

    # primerjava v Pythonu: SQLite lower() ne pretvori šumnikov #
    if naziv and any(c.naziv.casefold() == naziv.casefold() and c.id != izkljuci_id for c in obstojeci):
        napake.append(NAPAKA_PODVOJEN)

    return naziv, opis, napake


def shrani(certifikat):
    """Shrani certifikat; vrne napako ob sočasnem podvojenem vnosu (UniqueConstraint)."""
    db.session.add(certifikat)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return NAPAKA_PODVOJEN
    return None


# pomožne funkcije #
def _moja_kmetija():
    if current_user.kmetija is None:
        abort(403)
    return current_user.kmetija


def _moj_certifikat(certifikat_id):
    certifikat = db.session.get(Certifikat, certifikat_id)
    if certifikat is None or certifikat.kmetija_id != _moja_kmetija().id:
        abort(404)
    return certifikat


def _prikazi_seznam(podatki=None, napake=None, status=200):
    return render_template(
        "certifikati.html",
        certifikati=_moja_kmetija().certifikati,
        podatki=podatki or {},
        napake=napake or [],
    ), status


# strani #
@certifikati.route("/kmetovalec/certifikati", methods=["GET", "POST"])
@zahteva_vlogo("kmetovalec")
def seznam():
    if request.method == "GET":
        return _prikazi_seznam()

    kmetija = _moja_kmetija()
    naziv, opis, napake = preveri_certifikat(request.form.get("naziv"), request.form.get("opis"), kmetija.certifikati)
    if not napake:
        napaka = shrani(Certifikat(kmetija_id=kmetija.id, naziv=naziv, opis=opis))
        if napaka is None:
            flash(f'Certifikat "{naziv}" je dodan.')
            return redirect(url_for("certifikati.seznam"))
        napake.append(napaka)

    return _prikazi_seznam({"naziv": naziv, "opis": opis}, napake, status=400)


@certifikati.route("/kmetovalec/certifikati/<int:certifikat_id>/uredi", methods=["GET", "POST"])
@zahteva_vlogo("kmetovalec")
def uredi(certifikat_id):
    certifikat = _moj_certifikat(certifikat_id)

    if request.method == "GET":
        podatki = {"naziv": certifikat.naziv, "opis": certifikat.opis}
        return render_template("certifikat-uredi.html", certifikat=certifikat, podatki=podatki, napake=[])

    naziv, opis, napake = preveri_certifikat(
        request.form.get("naziv"), request.form.get("opis"), _moja_kmetija().certifikati, izkljuci_id=certifikat.id
    )
    if not napake:
        certifikat.naziv, certifikat.opis = naziv, opis
        napaka = shrani(certifikat)
        if napaka is None:
            flash(f'Spremembe certifikata "{naziv}" so shranjene.')
            return redirect(url_for("certifikati.seznam"))
        napake.append(napaka)

    podatki = {"naziv": naziv, "opis": opis}
    return render_template("certifikat-uredi.html", certifikat=certifikat, podatki=podatki, napake=napake), 400


@certifikati.route("/kmetovalec/certifikati/<int:certifikat_id>/izbrisi", methods=["GET", "POST"])
@zahteva_vlogo("kmetovalec")
def izbrisi(certifikat_id):
    certifikat = _moj_certifikat(certifikat_id)

    if request.method == "GET":
        return render_template("certifikat-izbrisi.html", certifikat=certifikat)

    naziv = certifikat.naziv
    db.session.delete(certifikat)
    db.session.commit()
    flash(f'Certifikat "{naziv}" je izbrisan.')
    return redirect(url_for("certifikati.seznam"))
