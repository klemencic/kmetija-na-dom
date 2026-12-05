# Načrt 001: Poročila o prodaji za kmetovalce

Vhod: [`spec.md`](spec.md) · Postopek po skillu `nova-stran` (`.claude/skills/nova-stran/SKILL.md`), testi po skillu `pisanje-testov`.

## Pregled rešitve

Nov Blueprint `porocila` v `backend/porocila.py` z eno potjo `GET /kmetovalec/porocila` in čisto funkcijo
`izracunaj_porocilo(kmetija_id, od, do)`, ki iz obstoječih tabel izračuna povzetek in razčlenitev.
Nova predloga `frontend/kmetovalec-porocila.html` po WF-10 (brez grafov in CSV). Shema baze se ne spreminja.

## Podatki in izračun

```
Narocilo (status = "zaprto", kmetija_id = moja, od <= datum_zaprtja < do + 1 dan)
  └─ NarociloIzdelek (kolicina, cena ob oddaji) ─> Izdelek (naziv, enota)
```

- Poizvedba: zaprta naročila kmetije v obdobju z `selectinload(Narocilo.postavke).selectinload(NarociloIzdelek.izdelek)`
  (2–3 poizvedbe, brez N+1). Seštevanje v Pythonu z `Decimal` – deluje enako na SQLite in PostgreSQL in ohrani natančnost.
- Prihodek postavke = `(cena × kolicina).quantize(0.01)` – enako kot pri oddaji naročila (`nakup.py`), zato se vsota ujema s `skupni_znesek`.
- Rezultat (dataclass `Porocilo`):
  - `od`, `do` (`date`), `stevilo_narocil` (int), `prihodek` (`Decimal`),
  - `kolicine_po_enotah`: `dict[enota → Decimal]` v vrstnem redu `ENOTE` (`kg`, `kos`, `liter`), le enote s prodajo,
  - `izdelki`: seznam `VrsticaIzdelka(naziv, enota, kolicina, prihodek, delez)`, združen po `izdelek_id` (ne po nazivu – dva izdelka imata lahko enako ime), razvrščen po `(-prihodek, naziv)`;
    `delez` = `prihodek / skupni × 100`, zaokrožen na 1 decimalko (0 pri skupnem prihodku 0).
- Odstranjeni izdelki (`aktiven = False`) so vključeni, ker gre poizvedba prek postavk, ne prek aktivnih izdelkov.

## Validacija obdobja (`_preberi_obdobje(args, danes)`)

| Vhod | Rezultat |
|---|---|
| ni `od` in `do` | `danes − 29 dni` … `danes` |
| samo eden od parametrov | manjkajoči: `od` = `do − 29 dni` oz. `do` = `danes` |
| neveljaven format (`date.fromisoformat` vrže `ValueError`) | napaka »Datum mora biti v obliki LLLL-MM-DD.« |
| `od > do` | napaka »Začetek obdobja mora biti pred koncem.« |

Ob napaki: predloga z `napake`, `porocilo=None`, status `400`. `danes` je parameter (za teste), privzeto `date.today()`.

## Datoteke

| Datoteka | Sprememba |
|---|---|
| `backend/porocila.py` | **nov**: Blueprint, `_preberi_obdobje`, `izracunaj_porocilo`, pot `prikaz` z `@zahteva_vlogo("kmetovalec")` |
| `backend/app.py` | registracija `porocila` v `create_app()`, nov filter `odstotek` (`37,9`) |
| `frontend/kmetovalec-porocila.html` | **nova** predloga: obrazec obdobja, kartici Prihodki / Prodane količine, tabela izdelkov, noga z virom |
| `frontend/style.css` | razred `porocilo-kartice` (dve kartici v vrsti), `porocilo-znesek` (velika številka) |
| 7 predlog kmetovalca | povezava `<li><a href="/kmetovalec/porocila">Poročila</a></li>` v meniju (`inventar.html`, `izdelek-dodaj.html`, `izdelek-uredi.html`, `izdelek-izbrisi.html`, `kmetovalec-narocila.html`, `kmetovalec-narocilo.html`, `kmetija.html` v veji kmetovalca) |
| `pyproject.toml` | `porocila` je že v `known-first-party` – brez spremembe |
| `backend/tests/test_porocila.py` | **nov**: testi sprejemnih kriterijev 1–8 + validacija + funkcija |
| `frontend/tests/test_predloge.py` | izris poročila (polno, prazno, napaka) in povezava v meniju |

## Preslikava zahtev na rešitev in teste

| Zahteva / kriterij | Rešitev | Test |
|---|---|---|
| Z1, K7 | `@zahteva_vlogo("kmetovalec")` | `test_kupec_nima_dostopa`, `test_neprijavljen_preusmerjen` |
| Z2, K2, K3 | filter `status == "zaprto"` in `kmetija_id` | `test_upostevana_le_zaprta_narocila_moje_kmetije` |
| Z3, K4 | `datum_zaprtja >= od` in `< do + 1 dan` | `test_meje_obdobja_vkljucujejo_cel_zadnji_dan` |
| Z4 | `_preberi_obdobje` | `test_privzeto_obdobje_zadnjih_30_dni` |
| Z5, K6 | `_preberi_obdobje` → napake, 400 | `test_neveljavno_obdobje` (parametriziran) |
| Z6, Z7, K1, K5 | `izracunaj_porocilo` | `test_povzetek_in_razclenitev_po_izdelkih` |
| Z8, K8 | cena iz `NarociloIzdelek` | `test_prihodek_po_ceni_ob_oddaji` |
| Z9 | prazen rezultat, sporočilo v predlogi | `test_prazno_obdobje`, frontend test |
| Z10 | povezava v 7 predlogah | frontend test `test_povezava_porocila_v_meniju_kmetovalca` |

## Tveganja in odločitve

- **Časovni pas:** `datum_zaprtja` je čas baze (`now()`), privzeti `danes` pa čas strežnika. Na Renderju sta oba UTC, lokalno Europe/Ljubljana – razlika največ en dan na robu obdobja, sprejemljivo za MVP.
- **Zmogljivost:** seštevanje v Pythonu je primerno za obseg kmetije (do nekaj tisoč postavk na obdobje). Pri večjem obsegu → agregacija v SQL.
- Brez nove knjižnice in brez spremembe sheme → ADR ni potreben.
