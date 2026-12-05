from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from flask import Blueprint, abort, render_template, request
from flask_login import current_user
from sqlalchemy.orm import selectinload

from auth import zahteva_vlogo
from models import ENOTE, Narocilo, NarociloIzdelek

porocila = Blueprint("porocila", __name__)

PRIVZETO_OBDOBJE = timedelta(days=29)
STOTINKA = Decimal("0.01")


@dataclass
class VrsticaIzdelka:
    naziv: str
    enota: str
    kolicina: Decimal = Decimal("0")
    prihodek: Decimal = Decimal("0")
    delez: Decimal = Decimal("0")


@dataclass
class Porocilo:
    od: date
    do: date
    stevilo_narocil: int = 0
    prihodek: Decimal = Decimal("0")
    kolicine_po_enotah: dict = field(default_factory=dict)
    izdelki: list = field(default_factory=list)


# obdobje #
def _preberi_obdobje(args, danes=None):
    """Vrne (od, do, napake). Brez parametrov: zadnjih 30 dni do danes (oba dneva vključena)."""
    danes = danes or date.today()
    besedilo_od = args.get("od", "").strip()
    besedilo_do = args.get("do", "").strip()

    try:
        do = date.fromisoformat(besedilo_do) if besedilo_do else danes
        od = date.fromisoformat(besedilo_od) if besedilo_od else do - PRIVZETO_OBDOBJE
    except ValueError:
        return None, None, ["Datum mora biti v obliki LLLL-MM-DD."]

    if od > do:
        return od, do, ["Začetek obdobja mora biti pred koncem."]
    return od, do, []


# izračun #
def izracunaj_porocilo(kmetija_id, od, do):
    """Povzetek prodaje kmetije iz zaprtih naročil, zaprtih med od in do (oba dneva vključena)."""
    narocila = (
        Narocilo.query.filter(
            Narocilo.kmetija_id == kmetija_id,
            Narocilo.status == "zaprto",
            Narocilo.datum_zaprtja >= datetime.combine(od, time.min),
            Narocilo.datum_zaprtja < datetime.combine(do + timedelta(days=1), time.min),
        )
        .options(selectinload(Narocilo.postavke).selectinload(NarociloIzdelek.izdelek))
        .all()
    )

    porocilo = Porocilo(od=od, do=do, stevilo_narocil=len(narocila))
    po_izdelkih = {}
    kolicine = {}

    for narocilo in narocila:
        for postavka in narocilo.postavke:
            izdelek = postavka.izdelek
            znesek = (postavka.cena * postavka.kolicina).quantize(STOTINKA)
            vrstica = po_izdelkih.setdefault(izdelek.id, VrsticaIzdelka(naziv=izdelek.naziv, enota=izdelek.enota))
            vrstica.kolicina += postavka.kolicina
            vrstica.prihodek += znesek
            kolicine[izdelek.enota] = kolicine.get(izdelek.enota, Decimal("0")) + postavka.kolicina
            porocilo.prihodek += znesek

    for vrstica in po_izdelkih.values():
        if porocilo.prihodek > 0:
            vrstica.delez = (vrstica.prihodek * 100 / porocilo.prihodek).quantize(Decimal("0.1"))

    porocilo.izdelki = sorted(po_izdelkih.values(), key=lambda v: (-v.prihodek, v.naziv))
    porocilo.kolicine_po_enotah = {enota: kolicine[enota] for enota in ENOTE if enota in kolicine}
    return porocilo


# stran #
@porocila.route("/kmetovalec/porocila")
@zahteva_vlogo("kmetovalec")
def prikaz():
    kmetija = current_user.kmetija
    if kmetija is None:
        abort(403)

    od, do, napake = _preberi_obdobje(request.args)
    porocilo = None if napake else izracunaj_porocilo(kmetija.id, od, do)

    return render_template(
        "kmetovalec-porocila.html",
        porocilo=porocilo,
        napake=napake,
        od=request.args.get("od", od.isoformat() if od else ""),
        do=request.args.get("do", do.isoformat() if do else ""),
    ), (400 if napake else 200)
