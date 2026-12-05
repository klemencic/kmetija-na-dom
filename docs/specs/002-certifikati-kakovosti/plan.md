# Načrt 002: Certifikati kakovosti

Vhod: [`spec.md`](spec.md) · Postopek po skillu `nova-stran`, testi po skillu `pisanje-testov`.

## Pregled rešitve

Nov model `Certifikat` in nov Blueprint `certifikati` (`backend/certifikati.py`) s potmi za seznam + dodajanje,
urejanje in brisanje. Validacija je ločena čista funkcija `preveri_certifikat(naziv, opis, obstojeci, izkljuci_id=None)`,
ki jo bo kasneje uporabil tudi JSON API (MCP strežnik). Javni profil (`ocene.profil_kmetije` → `kmetija.html`) dobi razdelek s certifikati.

## Podatkovni model

```python
class Certifikat(db.Model):
    __tablename__ = "certifikat"
    id = PK
    kmetija_id = FK kmetija.id, not null, index
    naziv = String(150), not null
    opis = Text, not null
    datum_dodajanja = DateTime, server_default now()
    kmetija = relationship(back_populates="certifikati")
    UniqueConstraint(kmetija_id, naziv)          # varovalka v bazi (točen naziv)

Kmetija.certifikati = relationship(order_by=Certifikat.naziv, cascade="all, delete-orphan")
```

Nova tabela → `db.create_all()` jo ustvari v obstoječi bazi (lokalno in na Renderju) brez migracije. Obstoječe tabele se ne spreminjajo.
Dopolni `docs/03-podatkovni-model.md`.

## Validacija

- `naziv.strip()`, `opis.strip()`; prazen → napaka; naziv > 150 ali opis > 2000 znakov → napaka.
- Enoličnost: primerjava `naziv.casefold()` z nazivi obstoječih certifikatov kmetije **v Pythonu**
  (SQLite `lower()` ne pretvori šumnikov, npr. `Š`), pri urejanju brez trenutnega certifikata.
- Ob `IntegrityError` (sočasen vnos) → `rollback` in ista napaka o podvojenem nazivu.

## Poti

| Pot | Metoda | Opis |
|---|---|---|
| `/kmetovalec/certifikati` | GET | seznam + prazen obrazec |
| `/kmetovalec/certifikati` | POST | dodaj; napaka → 400 z istim seznamom in vnesenimi podatki |
| `/kmetovalec/certifikati/<id>/uredi` | GET, POST | obrazec za urejanje |
| `/kmetovalec/certifikati/<id>/izbrisi` | GET, POST | potrditev / trajno brisanje |

Vse z `@zahteva_vlogo("kmetovalec")`; `_moj_certifikat(id)` vrne `404` za tujega ali neobstoječega.

## Predloge

| Datoteka | Vsebina |
|---|---|
| `frontend/certifikati.html` | **nova**: tabela (Naziv, Opis, Dejanja: Uredi · Izbriši) kot v inventarju + obrazec »Dodaj certifikat« |
| `frontend/certifikat-uredi.html` | **nova**: obrazec za urejanje |
| `frontend/certifikat-izbrisi.html` | **nova**: potrditev po vzoru `izdelek-izbrisi.html` |
| `frontend/kmetija.html` | razdelek »Certifikati kakovosti« (vidno vsem) + povezava v meniju kmetovalca |
| 8 obstoječih predlog kmetovalca | povezava `<li><a href="/kmetovalec/certifikati">Certifikati</a></li>` za »Poročila« |

## Preslikava na teste

| Kriterij | Test |
|---|---|
| K1, Z1, Z8 | `test_kmetovalec_doda_certifikat_viden_na_profilu` |
| K2, Z2, Z6 | `test_neveljaven_certifikat` (parametriziran) |
| K3, Z3 | `test_podvojen_naziv_ne_glede_na_velike_crke`, `test_enak_naziv_na_drugi_kmetiji` |
| K4, Z4 | `test_urejanje_certifikata` |
| K5, Z5 | `test_brisanje_certifikata` |
| K6, Z7 | `test_tuj_certifikat_vrne_404` |
| K7, Z7 | `test_kupec_403_a_vidi_certifikate_na_profilu`, `test_neprijavljen_preusmerjen` |
| Z9 | frontend: `test_povezava_certifikati_v_meniju_vseh_strani_kmetovalca` |
| validacija | enotski testi `preveri_certifikat` |

## Tveganja

- Sprememba `models.py` je na seznamu »ask« v `AGENTS.md`: gre za **novo** tabelo in relacijo, obstoječi stolpci se ne spreminjajo – potrditev uporabnika v PR.
- `kmetija.html` uporabljata obe vlogi – meni kmetovalca je v `{% if %}`, razdelek s certifikati izven njega.
