"""Skupne pytest fixture za backend in frontend teste.

Baza: privzeto SQLite v pomnilniku; v CI (in po želji lokalno) PostgreSQL prek
okoljske spremenljivke TEST_DATABASE_URL, npr.
postgresql://user_kmetija:geslo_kmetija@localhost:5432/kmetija_test
"""

import io
import os
import sys
from datetime import timedelta
from decimal import Decimal

import bcrypt
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

from app import create_app  # noqa: E402
from auth import zgosti_geslo  # noqa: E402
from models import Certifikat, Izdelek, Kmetija, Kraj, Narocilo, NarociloIzdelek, Uporabnik, db  # noqa: E402

GESLO = "geslo123"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


@pytest.fixture(autouse=True)
def hiter_bcrypt(monkeypatch):
    # manj krogov zgoščevanja = hitrejši testi (produkcija ostane na privzetih 12) #
    izvirni = bcrypt.gensalt
    monkeypatch.setattr(bcrypt, "gensalt", lambda rounds=4, prefix=b"2b": izvirni(4, prefix))


@pytest.fixture
def app(tmp_path):
    aplikacija = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "testni-kljuc",
            "SQLALCHEMY_DATABASE_URI": os.environ.get("TEST_DATABASE_URL", "sqlite://"),
            "SLIKE_DIR": str(tmp_path / "slike"),
        }
    )
    yield aplikacija
    with aplikacija.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


class Tovarna:
    """Ustvarja testne podatke. Metode vračajo id-je (ne ORM objektov), ker se
    seja zapre ob koncu vsakega app contexta."""

    def __init__(self, app):
        self.app = app

    def _kraj_id(self, naziv):
        return Kraj.query.filter_by(naziv=naziv).one().id

    def kupec(self, email="kupec@test.si", ime="Ana", priimek="Kos"):
        with self.app.app_context():
            u = Uporabnik(ime=ime, priimek=priimek, email=email, geslo=zgosti_geslo(GESLO), vloga="kupec")
            db.session.add(u)
            db.session.commit()
            return u.id

    def kmet(self, email="kmet@test.si", naziv="Kmetija Novak", kraj="Ljubljana", tip="ekoloska"):
        """Vrne (uporabnik_id, kmetija_id)."""
        with self.app.app_context():
            u = Uporabnik(ime="Janez", priimek="Novak", email=email, geslo=zgosti_geslo(GESLO), vloga="kmetovalec")
            k = Kmetija(kmetovalec=u, kraj_id=self._kraj_id(kraj), naziv=naziv, tip=tip, naslov="Vas 1")
            db.session.add_all([u, k])
            db.session.commit()
            return u.id, k.id

    def izdelek(self, kmetija_id, naziv="Jabolka", cena="2.50", zaloga="10", enota="kg", kategorija="sadje"):
        with self.app.app_context():
            i = Izdelek(
                kmetija_id=kmetija_id,
                naziv=naziv,
                opis=f"Sveža {naziv.lower()}",
                kategorija=kategorija,
                cena=Decimal(cena),
                enota=enota,
                zaloga=Decimal(zaloga),
                slika="test.png",
            )
            db.session.add(i)
            db.session.commit()
            return i.id

    def narocilo(self, kupec_id, kmetija_id, postavke, status="caka-na-potrditev", datum=None, datum_zaprtja=None):
        """postavke: seznam (izdelek_id, kolicina). datum_zaprtja: fiksen datetime (za poročila)."""
        with self.app.app_context():
            n = Narocilo(kupec_id=kupec_id, kmetija_id=kmetija_id, status=status, skupni_znesek=Decimal("0"))
            if datum is not None:
                n.datum_narocila = datum
            if datum_zaprtja is not None:
                n.datum_zaprtja = datum_zaprtja
            for izdelek_id, kolicina in postavke:
                izdelek = db.session.get(Izdelek, izdelek_id)
                kolicina = Decimal(str(kolicina))
                n.postavke.append(NarociloIzdelek(izdelek=izdelek, kolicina=kolicina, cena=izdelek.cena))
                n.skupni_znesek += (izdelek.cena * kolicina).quantize(Decimal("0.01"))
            db.session.add(n)
            db.session.commit()
            return n.id

    def certifikat(self, kmetija_id, naziv="Ekološka pridelava", opis="Certifikat Zveze ekoloških kmetov."):
        with self.app.app_context():
            c = Certifikat(kmetija_id=kmetija_id, naziv=naziv, opis=opis)
            db.session.add(c)
            db.session.commit()
            return c.id

    def zapri_v_bazi_pred(self, narocilo_id, pred: timedelta):
        """Nastavi datum zaprtja relativno na čas baze (PostgreSQL in SQLite imata lahko različen pas)."""
        with self.app.app_context():
            zdaj = db.session.scalar(db.select(db.func.now())).replace(tzinfo=None)
            n = db.session.get(Narocilo, narocilo_id)
            n.status = "zaprto"
            n.datum_zaprtja = zdaj - pred
            db.session.commit()


@pytest.fixture
def tovarna(app):
    return Tovarna(app)


@pytest.fixture
def prijavi(app):
    """Vrne funkcijo, ki ustvari nov testni odjemalec, prijavljen z danim e-naslovom."""

    def _prijavi(email):
        odjemalec = app.test_client()
        odgovor = odjemalec.post("/prijava", data={"email": email, "geslo": GESLO})
        assert odgovor.status_code == 302, "prijava ni uspela"
        return odjemalec

    return _prijavi


@pytest.fixture
def slika_png():
    return lambda: (io.BytesIO(PNG), "slika.png")
