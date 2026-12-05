"""JSON API za programske odjemalce (MCP strežnik v mcp-server/).

Avtentikacija: obstoječa prijava (POST /prijava) in sejni piškotek. Napake so JSON {"napaka": "..."}.
Poslovna logika je skupna s HTML stranmi (katalog, inventar, kmet_narocila, porocila, certifikati).
"""

from decimal import Decimal

from flask import Blueprint, abort, jsonify, request
from flask_login import current_user, login_required
from werkzeug.exceptions import HTTPException

from auth import zahteva_vlogo
from certifikati import preveri_certifikat, shrani
from inventar import napaka_cene, napaka_zaloge, preberi_stevilo
from katalog import filtriraj_izdelke
from kmet_narocila import spremeni_stanje_narocila
from models import (
    DOVOLJENI_PREHODI,
    ENOTE,
    KATEGORIJE_IMENA,
    STANJA_IMENA,
    STANJA_NAROCILA,
    TIPI_KMETIJE,
    Certifikat,
    Izdelek,
    Narocilo,
    Ocena,
    db,
)
from porocila import izracunaj_porocilo, preberi_obdobje

api = Blueprint("api", __name__, url_prefix="/api")

NAJVEC_REZULTATOV = 50


PRIVZETE_NAPAKE = {
    400: "Neveljavna zahteva.",
    403: "Za to dejanje nimate dovoljenja.",
    404: "Ne obstaja.",
    405: "Metoda ni dovoljena.",
}


@api.errorhandler(HTTPException)
def _napaka_http(napaka):
    # abort(koda) brez opisa ima angleški privzeti opis - zamenjamo ga s slovenskim #
    opis = napaka.description
    if opis == type(napaka).description:
        opis = PRIVZETE_NAPAKE.get(napaka.code, opis)
    return jsonify(napaka=opis), napaka.code


# pretvorbe v JSON #
def _stevilo(vrednost):
    return f"{Decimal(vrednost).normalize():f}"


def _izdelek(izdelek):
    return {
        "id": izdelek.id,
        "naziv": izdelek.naziv,
        "kategorija": izdelek.kategorija,
        "cena": f"{izdelek.cena:.2f}",
        "enota": izdelek.enota,
        "zaloga": _stevilo(izdelek.zaloga),
        "kmetija": {"id": izdelek.kmetija.id, "naziv": izdelek.kmetija.naziv, "kraj": izdelek.kmetija.kraj.naziv},
    }


def _certifikat(certifikat):
    return {"id": certifikat.id, "naziv": certifikat.naziv, "opis": certifikat.opis}


def _narocilo(narocilo):
    return {
        "id": narocilo.id,
        "kupec": f"{narocilo.kupec.ime} {narocilo.kupec.priimek}",
        "datum_narocila": narocilo.datum_narocila.isoformat(timespec="minutes") if narocilo.datum_narocila else None,
        "stanje": narocilo.status,
        "skupni_znesek": f"{narocilo.skupni_znesek:.2f}",
        "postavke": [
            {
                "izdelek": p.izdelek.naziv,
                "kolicina": _stevilo(p.kolicina),
                "enota": p.izdelek.enota,
                "cena": f"{p.cena:.2f}",
            }
            for p in narocilo.postavke
        ],
        "dovoljeni_prehodi": list(DOVOLJENI_PREHODI[narocilo.status]),
    }


def _json_telo():
    telo = request.get_json(silent=True)
    if not isinstance(telo, dict):
        abort(400, "Telo zahteve mora biti JSON objekt.")
    return telo


def _moja_kmetija():
    if current_user.kmetija is None:
        abort(403, "Uporabnik nima kmetije.")
    return current_user.kmetija


# skupno #
@api.route("/sifranti")
@login_required
def sifranti():
    return jsonify(
        kategorije=KATEGORIJE_IMENA,
        enote=list(ENOTE),
        tipi_kmetije=list(TIPI_KMETIJE),
        stanja=STANJA_IMENA,
        dovoljeni_prehodi={k: list(v) for k, v in DOVOLJENI_PREHODI.items()},
    )


@api.route("/izdelki")
@login_required
def izdelki():
    a = request.args
    filtri = {k: a.get(k, "").strip() for k in ("iskanje", "kategorija", "tip", "cena_od", "cena_do")}
    return jsonify(izdelki=[_izdelek(i) for i in filtriraj_izdelke(filtri)[:NAJVEC_REZULTATOV]])


# kmetovalec #
@api.route("/kmetovalec/kmetija")
@zahteva_vlogo("kmetovalec")
def moja_kmetija():
    kmetija = _moja_kmetija()
    povprecje, stevilo = db.session.execute(
        db.select(db.func.avg(Ocena.ocena), db.func.count(Ocena.id)).filter(Ocena.kmetija_id == kmetija.id)
    ).one()
    return jsonify(
        id=kmetija.id,
        naziv=kmetija.naziv,
        naslov=kmetija.naslov,
        kraj=kmetija.kraj.naziv,
        tip=kmetija.tip,
        informacije=kmetija.informacije,
        povprecna_ocena=round(float(povprecje), 1) if povprecje is not None else None,
        stevilo_ocen=stevilo,
        certifikati=[_certifikat(c) for c in kmetija.certifikati],
    )


@api.route("/kmetovalec/izdelki")
@zahteva_vlogo("kmetovalec")
def moji_izdelki():
    izdelki = Izdelek.query.filter_by(kmetija_id=_moja_kmetija().id, aktiven=True).order_by(Izdelek.naziv).all()
    return jsonify(izdelki=[_izdelek(i) for i in izdelki])


@api.route("/kmetovalec/izdelki/<int:izdelek_id>", methods=["PATCH"])
@zahteva_vlogo("kmetovalec")
def posodobi_izdelek(izdelek_id):
    izdelek = db.session.get(Izdelek, izdelek_id)
    if izdelek is None or not izdelek.aktiven or izdelek.kmetija_id != _moja_kmetija().id:
        abort(404, "Izdelek ne obstaja.")

    telo = _json_telo()
    if not {"zaloga", "cena"} & telo.keys():
        abort(400, "Podajte vsaj eno od polj: zaloga, cena.")

    napake = []
    if "zaloga" in telo:
        zaloga = preberi_stevilo(str(telo["zaloga"]))
        napake += [n for n in [napaka_zaloge(zaloga, izdelek.enota)] if n]
    if "cena" in telo:
        cena = preberi_stevilo(str(telo["cena"]))
        napake += [n for n in [napaka_cene(cena)] if n]
    if napake:
        return jsonify(napaka=" ".join(napake)), 400

    if "zaloga" in telo:
        izdelek.zaloga = zaloga
    if "cena" in telo:
        izdelek.cena = cena
    db.session.commit()
    return jsonify(_izdelek(izdelek))


@api.route("/kmetovalec/narocila")
@zahteva_vlogo("kmetovalec")
def moja_narocila():
    stanje = request.args.get("stanje", "")
    if stanje and stanje not in STANJA_NAROCILA:
        abort(400, f"Neznano stanje. Dovoljena: {', '.join(STANJA_NAROCILA)}.")
    poizvedba = Narocilo.query.filter_by(kmetija_id=_moja_kmetija().id)
    if stanje:
        poizvedba = poizvedba.filter_by(status=stanje)
    return jsonify(narocila=[_narocilo(n) for n in poizvedba.order_by(Narocilo.datum_narocila.desc()).all()])


@api.route("/kmetovalec/narocila/<int:narocilo_id>/stanje", methods=["POST"])
@zahteva_vlogo("kmetovalec")
def spremeni_stanje(narocilo_id):
    novo = _json_telo().get("stanje", "")
    narocilo = Narocilo.query.filter_by(id=narocilo_id, kmetija_id=_moja_kmetija().id).with_for_update().first()
    if narocilo is None:
        abort(404, "Naročilo ne obstaja.")

    napaka = spremeni_stanje_narocila(narocilo, novo)
    if napaka:
        return jsonify(napaka=napaka, dovoljeni_prehodi=list(DOVOLJENI_PREHODI[narocilo.status])), 400
    return jsonify(_narocilo(narocilo))


@api.route("/kmetovalec/porocilo")
@zahteva_vlogo("kmetovalec")
def porocilo():
    od, do, napake = preberi_obdobje(request.args)
    if napake:
        abort(400, " ".join(napake))
    p = izracunaj_porocilo(_moja_kmetija().id, od, do)
    return jsonify(
        od=p.od.isoformat(),
        do=p.do.isoformat(),
        stevilo_narocil=p.stevilo_narocil,
        prihodek=f"{p.prihodek:.2f}",
        kolicine_po_enotah={enota: _stevilo(k) for enota, k in p.kolicine_po_enotah.items()},
        izdelki=[
            {
                "naziv": v.naziv,
                "enota": v.enota,
                "kolicina": _stevilo(v.kolicina),
                "prihodek": f"{v.prihodek:.2f}",
                "delez": f"{v.delez:.1f}",
            }
            for v in p.izdelki
        ],
    )


@api.route("/kmetovalec/certifikati")
@zahteva_vlogo("kmetovalec")
def moji_certifikati():
    return jsonify(certifikati=[_certifikat(c) for c in _moja_kmetija().certifikati])


@api.route("/kmetovalec/certifikati", methods=["POST"])
@zahteva_vlogo("kmetovalec")
def dodaj_certifikat():
    telo = _json_telo()
    kmetija = _moja_kmetija()
    naziv, opis, napake = preveri_certifikat(telo.get("naziv"), telo.get("opis"), kmetija.certifikati)
    if not napake:
        certifikat = Certifikat(kmetija_id=kmetija.id, naziv=naziv, opis=opis)
        napaka = shrani(certifikat)
        if napaka is None:
            return jsonify(_certifikat(certifikat)), 201
        napake.append(napaka)
    return jsonify(napaka=" ".join(napake)), 400
