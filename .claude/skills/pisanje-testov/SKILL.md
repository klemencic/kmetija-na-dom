---
name: pisanje-testov
description: Pisanje pytest testov za Kmetija na dom po dogovorjenih konvencijah (fixture tovarna/prijavi, izolacija app contexta, SQLite in PostgreSQL, testi predlog). Uporabi vedno, ko dodajaš ali spreminjaš teste, ko implementiraš novo funkcionalnost ali popravek, ali ko uporabnik prosi za teste ali večjo pokritost.
---

# Pisanje testov

## Kam

| Kaj testiraš | Datoteka |
|---|---|
| poti, validacije, poslovna logika modula `backend/x.py` | `backend/tests/test_x.py` |
| izris predlog, filtri `evro/kolicina/datum`, meni glede na vlogo | `frontend/tests/test_*.py` |

Skupne fixture so v korenskem `conftest.py` – **ne** ustvarjaj novih conftest datotek, razširi obstoječo.

## Fixture

- `app` – sveža aplikacija s prazno bazo (SQLite v pomnilniku ali `TEST_DATABASE_URL`), kraji so že vneseni.
- `client` – neprijavljen odjemalec.
- `tovarna` – ustvarja podatke in **vrača id-je**: `kupec()`, `kmet()` → `(uporabnik_id, kmetija_id)`,
  `izdelek(kmetija_id, ...)`, `narocilo(kupec_id, kmetija_id, [(izdelek_id, kolicina)], status=..., datum=...)`,
  `zapri_v_bazi_pred(narocilo_id, timedelta)` (zapre naročilo glede na čas baze).
- `prijavi(email)` – vrne nov odjemalec, prijavljen kot ta uporabnik (geslo je vedno `GESLO`).
- `slika_png()` – `(BytesIO, "slika.png")` za nalaganje slik.

## Pravila

1. **Nikoli ne drži app contexta odprtega med HTTP zahtevami** – Flask-Login hrani uporabnika v `g` in bi se prijava »prelila« med odjemalci.
   Podatke beri v kratkem bloku:
   ```python
   with app.app_context():
       assert db.session.get(Izdelek, izdelek_id).zaloga == Decimal("7")
   ```
2. Ime: `test_<kaj_se_zgodi>` v slovenščini, npr. `test_zavrnitev_vrne_zalogo`. En test = eno vedenje.
3. Struktura: pripravi / izvedi / preveri, ločeno s praznimi vrsticami.
4. Za vsako novo pot pokrij: uspeh, napačna vloga (`403`), neprijavljen (`302` na `/`), tuj zapis (`404`), neveljaven vhod (`400` + besedilo napake).
5. Denar primerjaj kot `Decimal("6.00")`, v HTML kot `"6,00 €"`.
6. Čas: ne uporabljaj `datetime.now()` za primerjave z bazo – uporabi `tovarna.zapri_v_bazi_pred` ali fiksne datume (`datum=datetime(2026, 11, 3, 10, 0)`).
7. Test mora delovati na **SQLite in PostgreSQL** (CI teče na PostgreSQL 15). Ne zanašaj se na vrstni red brez `order_by`.
8. Testi predlog: `with app.test_request_context(): render_template("x.html", current_user=SimpleNamespace(...), ...)` – kontekst podaj sam, brez baze.
9. Ne briši in ne oslabljaj obstoječih testov, da bi nova koda prešla.

## Zagon

```bash
pytest backend/tests/test_x.py -q          # en modul
pytest -k porocil -q                        # po imenu
pytest --cov                                # vse + pokritost
TEST_DATABASE_URL=postgresql://user_kmetija:geslo_kmetija@localhost:5432/kmetija_test pytest -q
```
Lokalni PostgreSQL za teste: `docker run -d --rm --name kmetija_test_db -e POSTGRES_USER=user_kmetija -e POSTGRES_PASSWORD=geslo_kmetija -e POSTGRES_DB=kmetija_test -p 55432:5432 postgres:15-alpine` (vrata 55432).

## Primer

```python
def test_kupec_nima_dostopa_do_porocil(tovarna, prijavi):
    tovarna.kupec()
    kupec = prijavi("kupec@test.si")

    odgovor = kupec.get("/kmetovalec/porocila")

    assert odgovor.status_code == 403
```
