# Predloga za nov modul v backend/. Zamenjaj <podrocje>, <pot> in <ime-predloge>.
from flask import Blueprint, abort, render_template, request
from flask_login import current_user

from auth import zahteva_vlogo
from models import db  # noqa: F401  (uvozi modele, ki jih potrebuješ)

podrocje = Blueprint("podrocje", __name__)


def _id_moje_kmetije():
    if current_user.kmetija is None:
        abort(403)
    return current_user.kmetija.id


# čista funkcija: testiraj jo neposredno #
def izracunaj(kmetija_id, parametri):
    return {}


@podrocje.route("/kmetovalec/pot")
@zahteva_vlogo("kmetovalec")
def prikaz():
    napake = []
    parametri = request.args.get("parameter", "").strip()
    rezultat = izracunaj(_id_moje_kmetije(), parametri) if not napake else None
    status = 400 if napake else 200
    return render_template("ime-predloge.html", rezultat=rezultat, napake=napake), status
