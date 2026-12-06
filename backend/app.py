import os
from decimal import Decimal

import click
from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_login import LoginManager

from api import api
from auth import auth, zgosti_geslo
from certifikati import certifikati
from inventar import inventar
from katalog import katalog
from kmet_narocila import kmet_narocila
from kmetije import kmetije
from models import KATEGORIJE_IMENA, STANJA_IMENA, Uporabnik, db
from nakup import nakup
from ocene import ocene
from porocila import porocila
from seme import napolni_kraje

PRIVZETA_MAPA_FRONTENDA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend")


def _url_baze(url):
    # Render vrača "postgres://"; gonilnik psycopg2 navedemo izrecno (SQLAlchemy 2.1 privzeto išče psycopg 3) #
    for predpona in ("postgres://", "postgresql://"):
        if url and url.startswith(predpona):
            return "postgresql+psycopg2://" + url[len(predpona) :]
    return url


# filtri za predloge #
def evro(znesek):
    return f"{Decimal(znesek):.2f}".replace(".", ",")


def kolicina(vrednost):
    return f"{Decimal(vrednost).normalize():f}".replace(".", ",")


def datum(vrednost):
    return vrednost.strftime("%d. %m. %Y %H:%M") if vrednost else ""


def odstotek(vrednost):
    return f"{Decimal(vrednost):.1f}".replace(".", ",")


def create_app(nastavitve=None):
    nastavitve = nastavitve or {}
    mapa_frontenda = os.path.abspath(
        nastavitve.get("FRONTEND_DIR") or os.environ.get("FRONTEND_DIR", PRIVZETA_MAPA_FRONTENDA)
    )

    app = Flask(
        __name__,
        template_folder=mapa_frontenda,
        static_folder=mapa_frontenda,
        static_url_path="",
    )

    # nastavitve #
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
    app.config["SLIKE_DIR"] = os.environ.get("SLIKE_DIR", os.path.join(os.path.dirname(__file__), "slike"))
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
    if "SQLALCHEMY_DATABASE_URI" not in nastavitve:
        app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
    if "SECRET_KEY" not in nastavitve:
        app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
    app.config.update(nastavitve)
    app.config["SQLALCHEMY_DATABASE_URI"] = _url_baze(app.config["SQLALCHEMY_DATABASE_URI"])

    db.init_app(app)

    # prijava #
    login_manager = LoginManager(app)

    @login_manager.user_loader
    def nalozi_uporabnika(uporabnik_id):
        return db.session.get(Uporabnik, int(uporabnik_id))

    @login_manager.unauthorized_handler
    def neprijavljen():
        if request.path.startswith("/api/"):
            return jsonify(napaka="Prijava je potrebna (POST /prijava)."), 401
        return redirect(url_for("vstopna_stran"))

    @app.after_request
    def brez_predpomnjenja(odgovor):
        if odgovor.mimetype == "text/html":
            odgovor.headers["Cache-Control"] = "no-store"
        return odgovor

    # moduli #
    app.register_blueprint(auth)
    app.register_blueprint(inventar)
    app.register_blueprint(katalog)
    app.register_blueprint(nakup)
    app.register_blueprint(kmet_narocila)
    app.register_blueprint(ocene)
    app.register_blueprint(kmetije)
    app.register_blueprint(porocila)
    app.register_blueprint(certifikati)
    app.register_blueprint(api)

    # filtri za predloge #
    app.add_template_filter(evro, "evro")
    app.add_template_filter(kolicina, "kolicina")
    app.add_template_filter(datum, "datum")
    app.add_template_filter(odstotek, "odstotek")
    app.jinja_env.globals["KATEGORIJE_IMENA"] = KATEGORIJE_IMENA
    app.jinja_env.globals["STANJA_IMENA"] = STANJA_IMENA

    # nazaj na vstop #
    @app.route("/")
    def vstopna_stran():
        return render_template("index.html")

    # zdravje storitve (za Render in docker) #
    @app.route("/zdravje")
    def zdravje():
        return {"status": "ok"}

    # baza init #
    with app.app_context():
        db.create_all()
        napolni_kraje()

    # ukazi #
    @app.cli.command("ustvari-admina")
    @click.option("--ime", prompt="Ime")
    @click.option("--priimek", prompt="Priimek")
    @click.option("--email", prompt="E-poštni naslov")
    @click.option("--geslo", prompt="Geslo", hide_input=True, confirmation_prompt=True)
    def ustvari_admina(ime, priimek, email, geslo):
        email = email.strip().lower()
        if Uporabnik.query.filter_by(email=email).first():
            raise click.ClickException("Uporabnik s tem e-poštnim naslovom že obstaja.")
        db.session.add(
            Uporabnik(
                ime=ime.strip(),
                priimek=priimek.strip(),
                email=email,
                geslo=zgosti_geslo(geslo),
                vloga="admin",
            )
        )
        db.session.commit()
        click.echo(f"Administrator {email} je ustvarjen.")

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
