# Pregled prevzetega projekta

Projekt: **Kmetija na dom** (izvorni repozitorij `leskovar02/kmetija-na-dom`, fork `klemencic/kmetija-na-dom`).
Pregledano stanje: commit `4fca29f` (»dokončan razvoj MVP«, 10. 11. 2026).

## Kako je bil pregled izveden

- Prebrana dokumentacija v `docs/` (zasnova, funkcionalnosti, podatkovni model, arhitektura, uporabniške zgodbe, wireframes) in ADR-ji `docs/adr/0001`–`0006`.
- Pregledana koda zaledja (`backend/*.py`) in vseh 17 predlog Jinja (`frontend/*.html`).
- Aplikacija lokalno zagnana z `docker compose up` (PostgreSQL 15, Flask, nginx) na `http://localhost`.
- Vsi glavni tokovi ročno preizkušeni prek HTTP (registracija obeh vlog, prijava, dodajanje izdelka s sliko, filtriranje, košarica, oddaja naročila, celoten potek stanj, ocena po 24 urah). Kasneje so ti tokovi pokriti tudi z avtomatskimi testi (`backend/tests/`).

## Funkcionalnosti, implementirane za MVP

| # | Funkcionalnost (iz `02-funkcionalnosti-in-obseg.md`) | Stanje |
|---|---|---|
| 1 | Registracija in prijava (kupec / kmetovalec) | ✅ implementirano |
| 2 | Upravljanje zaloge (dodajanje, urejanje, brisanje izdelkov s sliko) | ✅ implementirano |
| 3 | Brskanje in filtriranje izdelkov (kategorija, cena, tip, oddaljenost) | ✅ implementirano |
| 4 | Oddaja naročila (košarica, preverjanje zaloge) | ✅ implementirano |
| 5 | Pregled in spreminjanje statusa naročil (kmetovalec) | ✅ implementirano |
| 6 | Ocenjevanje kmetij po zaprtem naročilu | ✅ implementirano |
| 7–12 | Poročila, zemljevid kmetij, e-pošta, priljubljeni, certifikati, administracija | ❌ ni implementirano (ni del MVP) |

Dodatno, izven zahtev: iskanje po nazivu/opisu, seznam kmetij razvrščen po oddaljenosti (Dijkstra nad grafom 20 slovenskih krajev, `razdalje.py`), ukaz `flask ustvari-admina` za ustvarjanje administratorja.

## Ustreznost uporabniškim zgodbam (US-01 – US-05)

### US-01 Registracija in prijava — **ustreza**

| Sprejemni kriterij | Ocena | Opomba |
|---|---|---|
| Obrazec zahteva ime, priimek, veljaven e-naslov, geslo in vlogo | ✅ | Kmetovalec vnese še podatke kmetije (naziv, naslov, kraj, tip). |
| Preverjanje podvojenega e-naslova s sporočilom | ✅ | Primerja normaliziran (male črke, brez presledkov) naslov; ujame tudi `IntegrityError`. |
| Gesla zgoščena z bcrypt | ✅ | Preverjeno v bazi (`$2b$…`). |
| Preusmeritev glede na vlogo | ✅ | Kupec → `/kmetije`, kmetovalec → profil svoje kmetije. |

Pomanjkljivost: ni zahtev za moč gesla (sprejme tudi 1 znak).

### US-02 Upravljanje zaloge — **večinoma ustreza**

| Sprejemni kriterij | Ocena | Opomba |
|---|---|---|
| Dodajanje izdelka z nazivom, opisom, ceno, enoto, zalogo in sliko | ✅ | Slika se preveri po vsebini (glava JPG/PNG), ne le po končnici. |
| Toleranca ±200 g za enoto kg | ⚠️ | Ni implementirana kot pravilo; košarica dovoli le večkratnike 0,5 kg. |
| Urejanje podatkov in zaloge | ✅ | Ob zamenjavi slike se stara izbriše. |
| Brisanje odstrani izdelek iz pregleda kupcev | ✅ | Mehko brisanje (`aktiven = False`), pretekla naročila ostanejo cela. |
| Prepreči negativno ceno in zalogo | ✅ | Validacija v obrazcu in `CHECK` omejitve v bazi. |

### US-03 Brskanje in filtriranje — **večinoma ustreza**

| Sprejemni kriterij | Ocena | Opomba |
|---|---|---|
| Filter po cenovnem razponu | ✅ | Sprejme decimalno vejico. |
| Filter po tipu kmetije ali kategoriji | ✅ | |
| Seznam se »dinamično posodobi« | ⚠️ | Filtri se uporabijo ob oddaji obrazca (ponovno nalaganje strani), ne sproti brez osvežitve. |
| Prikaz naziva, cene, enote in kmetije | ✅ | Izdelki brez zaloge so skriti. |

### US-04 Oddaja naročila — **ustreza**

| Sprejemni kriterij | Ocena | Opomba |
|---|---|---|
| Košarica s skupnim zneskom | ✅ | Vmesna vsota po kmetijah in skupni znesek. |
| Preverjanje zaloge ob oddaji | ✅ | Vrstice izdelkov se zaklenejo (`SELECT … FOR UPDATE`), kar prepreči prodajo iste zaloge dvakrat. |
| Shranjeno s stanjem »čaka na potrditev«, časom ter povezavo s kupcem in kmetijo | ✅ | Košarica z izdelki več kmetij ustvari po eno naročilo na kmetijo (skladno s podatkovnim modelom). |
| Potrditveni zaslon s povzetkom in podatki o prevzemu | ✅ | Prikaže naslov kmetije za prevzem. |

### US-05 Statusi naročil — **ustreza**

| Sprejemni kriterij | Ocena | Opomba |
|---|---|---|
| Pregled vseh prejetih naročil z izdelki in kupcem | ✅ | Možen filter po stanju. |
| Samo dovoljeni prehodi stanj | ✅ | `DOVOLJENI_PREHODI` v `models.py`; končni stanji »zavrnjeno« in »zaprto«. |
| Sprememba se takoj shrani | ✅ | Ob zavrnitvi se zaloga vrne. |
| Le naročila lastne kmetije | ✅ | Tuje naročilo vrne 404. |

US-06 (ocene) je prav tako v celoti implementirana (ocena 1–5 s komentarjem šele 24 ur po zaprtju, ena ocena na naročilo, povprečje in javni prikaz na profilu kmetije).

## Ugotovitve in tehnični dolg ob prevzemu

- **Ni bilo testov, linterja ali CI** — dodano v tej nalogi (glej spodaj).
- Ni zaščite pred CSRF na obrazcih (ni Flask-WTF ali lastnih žetonov).
- Gesla in `SECRET_KEY` so zapisani v `docker-compose.yml` (sprejemljivo le za lokalni razvoj).
- Shema se ustvari z `db.create_all()`; ni migracij (Alembic), zato spremembe obstoječih tabel niso podprte.
- `03-podatkovni-model.md` ne opisuje tabel `Kraj`, `Povezava` in `Ocena`, ki obstajajo v kodi.
- Odvisnosti niso bile zaklenjene na različice; `Flask-Session` je naveden, a ni uporabljen.
- `backend/route.py` je bil ostanek zgodnjega prototipa, ki se ne uporablja.
- Docker je zaganjal razvojni strežnik Flask.

## Spremembe v okviru naloge 5

- Aplikacija preoblikovana v tovarno `create_app()` (omogoča teste z ločeno bazo), dodana pot `/zdravje`.
- Produkcijski strežnik `gunicorn`, zaklenjene različice odvisnosti, odstranjen `route.py`.
- Lint: `ruff` (backend), `djlint` (predloge Jinja) in `stylelint` (CSS); koda poenotena.
- 50+ testov (`pytest`) za backend in frontend, poročilo o pokritosti.
- Docker slike se gradijo iz korena repozitorija; nginx dobi URL zaledja prek `BACKEND_URL`.
- GitHub Actions cevovod `lint → build → test → deploy` (`.github/workflows/ci-cd.yml`) in ADR `0007`.
