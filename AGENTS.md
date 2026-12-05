# AGENTS.md – Kmetija na dom

Spletna aplikacija, ki poveže kmete s kupci: Flask (Python 3.12) + predloge Jinja + PostgreSQL 15, Docker.
Vsa besedila v aplikaciji, dokumentacija in imena v kodi so v **slovenščini**.

## Ukazi

Namestitev (enkrat):
```bash
python -m venv .venv                       # Python 3.12 (enako kot CI in Docker)
.venv/Scripts/pip install -r backend/requirements-dev.txt   # Linux/macOS: .venv/bin/pip
npm ci                                     # stylelint za CSS
```

| Namen | Ukaz (iz korena repozitorija, z aktiviranim .venv) |
|---|---|
| Zagon (celotna aplikacija) | `docker compose up --build` → http://localhost |
| Zagon (samo Flask, SQLite) | `cd backend && DATABASE_URL=sqlite:///razvoj.db SECRET_KEY=razvoj flask --app app run` |
| Lint backend | `ruff check . && ruff format --check .` |
| Lint frontend (Jinja) | `djlint frontend --lint` |
| Lint frontend (CSS) | `npm run lint:css` |
| Samodejni popravki | `ruff check --fix . && ruff format . && npm run lint:css:fix` |
| Namestitev MCP strežnika (za teste) | `.venv/Scripts/pip install -r mcp-server/requirements.txt` |
| Testi (backend + frontend + MCP) | `pytest` (SQLite v pomnilniku) |
| Testi proti PostgreSQL | `TEST_DATABASE_URL=postgresql://user:geslo@localhost:5432/baza pytest` |
| Pokritost | `pytest --cov` |

**Pravilo:** preden zaključiš spremembo (commit, PR ali »končano«), poženi **vse tri linte in `pytest`**. Vse mora biti zeleno.
Če kaj pade, popravi vzrok – ne izklapljaj pravil linterja in ne briši ali preskakuj testov.

## Struktura

```
backend/            Flask aplikacija (en Blueprint na področje)
  app.py            create_app(): nastavitve, registracija blueprintov, filtri evro/kolicina/datum
  models.py         SQLAlchemy modeli, dovoljene vrednosti (KATEGORIJE, ENOTE, STANJA, DOVOLJENI_PREHODI)
  auth.py           registracija, prijava, dekorator zahteva_vlogo(...)
  inventar.py       kmetovalec: izdelki (CRUD, slike)
  katalog.py        kupec: iskanje in filtri izdelkov
  nakup.py          košarica (v seji) in oddaja naročila
  kmet_narocila.py  kmetovalec: naročila in prehodi stanj
  ocene.py          ocene in javni profil kmetije
  porocila.py       kmetovalec: poročila o prodaji (spec 001)
  certifikati.py    kmetovalec: certifikati kakovosti (spec 002)
  api.py            JSON API /api za MCP strežnik (seja, napake {"napaka": ...}); logiko kliče iz modulov zgoraj
  kmetije.py, razdalje.py (Dijkstra), seme.py (kraji in razdalje)
  tests/            pytest testi poti in poslovne logike
frontend/           predloge Jinja (*.html), style.css, img/, nginx (Dockerfile, nginx.conf.template)
  tests/            testi izrisa predlog
mcp-server/         MCP strežnik »kmetija« (streznik.py, tests/, README.md) – kliče /api
conftest.py         skupne fixture: app, client, tovarna, prijavi, slika_png
docs/               dokumentacija (glej spodaj)
.github/workflows/  CI/CD (lint → build → test → deploy na Render)
.claude/            nastavitve agenta, hooki, skills
```

## Dokumentacija – kdaj jo prebrati

| Datoteka | Preberi, ko … |
|---|---|
| `docs/05-uporabniske-zgodbe.md` | implementiraš ali spreminjaš funkcionalnost (sprejemni kriteriji US-xx) |
| `docs/02-funkcionalnosti-in-obseg.md` | odločaš, kaj je v obsegu in kaj sme posamezna vloga |
| `docs/03-podatkovni-model.md` | spreminjaš modele ali poizvedbe (pozor: Kraj, Povezava in Ocena so samo v `models.py`) |
| `docs/04-arhitektura-in-tehnoloski-sklad.md`, `docs/adr/` | uvajaš novo knjižnico, orodje ali arhitekturno spremembo → najprej preberi ADR-je, nato napiši novega (skill `nov-adr`) |
| `docs/wireframes/WF-*.png` | delaš novo stran ali spreminjaš izgled. Številke ne sledijo vrstnemu redu v `06-wireframes.md` – odpri sliko. Npr. WF-07 moja naročila, WF-08 dodaj izdelek, WF-09 izdelek, WF-10 poročila, WF11 inventar |
| `docs/07-pregled-projekta.md` | potrebuješ znane pomanjkljivosti in tehnični dolg |
| `docs/specs/NNN-*/` | delaš na funkcionalnosti po specifikaciji: `spec.md` → `plan.md` → `tasks.md` (odkljukaj opravljene naloge) |

## Konvencije

- **Jezik:** imena funkcij, spremenljivk, poti URL, predlog in testov so slovenska, brez šumnikov v identifikatorjih (`narocilo`, `kosarica`). Uporabniška besedila s šumniki.
- **Python:** ruff (vrstica do 120 znakov), uvoz razvrščen. Zasebne pomožne funkcije z `_` (`_moja_kmetija`). Komentarji v obliki `# kratek opis #`.
- **Poti:** vsako področje ima svoj `Blueprint` v svojem modulu; registriraj ga v `create_app()`. Dostop omeji z `@zahteva_vlogo("kmetovalec")` / `@login_required`.
- **Lastništvo:** kmetovalec vidi le podatke svoje kmetije – tuje vrne `404` (ne `403`), napačna vloga `403`.
- **Obrazci:** POST → validacija → ob napaki ista predloga s seznamom `napake` in status `400`; ob uspehu `flash(...)` + `redirect`.
- **Denar in količine:** vedno `Decimal` (nikoli `float`); prikaz s filtroma `|evro` in `|kolicina` (decimalna vejica).
- **Predloge:** vsaka stran je samostojna (ni `base.html`): kopiraj glavo in meni iz obstoječe predloge iste vloge; povezave kot poti (`/inventar`), ne `url_for`. `lang="sl"`, `/style.css`, `alt` pri slikah.
- **Testi:** glej skill `pisanje-testov`. Ime `test_<kaj_se_preverja>`, vzorec pripravi / izvedi / preveri.
- **Git:** veja `<naloga|feature>/<opis>`, commiti `tip: opis` v slovenščini (`feat`, `fix`, `test`, `docs`, `refactor`, `style`, `ci`, `chore`).
  Pred commitom preveri `git status` in dodajaj **izrecne poti** (`git add pot/datoteka`) – staged datoteke iz `git mv`/`git rm` sicer zaidejo v napačen commit.
- Spremembe v `main` samo prek pull requesta; cevovod (`lint`, `build`, `test`) mora biti zelen.

## Česa ne spreminjaj brez izrecne potrditve uporabnika

- `.github/workflows/` (CI/CD cevovod in namestitev)
- `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf.template`
- `backend/models.py` – shema baze (ni migracij! `db.create_all()` ne spremeni obstoječih tabel; nove tabele so v redu, spremembe stolpcev ne)
- `backend/requirements*.txt`, `package.json` – različice so zaklenjene namenoma (Docker in CI morata imeti iste)
- `.claude/settings.json`, `.mcp.json`, konfiguracija linterjev v `pyproject.toml` / `.stylelintrc.json`
- `docs/adr/0001`–`0007` (sprejete odločitve; nova odločitev = nov ADR)
- okoljske datoteke `.env*`, skrivnosti, GitHub Secrets / okolje `production`

## Varnostne omejitve (`.claude/settings.json`)

- **deny:** branje/urejanje `.env*`, `*.pem`, `*.key`, `id_rsa*`; `rm -rf`, `git push --force`, `git reset --hard`, `git clean -f`.
- **ask (potrditev uporabnika):** urejanje datotek iz seznama zgoraj, `git push`, `gh pr merge`, `docker compose down -v` (izbriše bazo).
- **allow:** lint, testi, `git status/diff/log`, branje stanja PR in CI.
- **Hook** `PostToolUse` (`.claude/hooks/lint_spremenjeno.py`): po vsakem urejanju `.py` zažene `ruff format` + `ruff check --fix`, za `.html` `djlint --lint`, za `.css` `stylelint --fix`. Preostale napake vrne agentu (izhod 2) – popravi jih takoj.
- Gesla in žetonov nikoli ne zapisuj v kodo ali konfiguracijo; uporabi okoljske spremenljivke.

## MCP

`.mcp.json` definira strežnika **kmetija** in **github**.

**kmetija** (`mcp-server/`, zagon z `uv`): uporaba aplikacije v imenu računa agenta (kmetovalec) – inventar, zaloga, naročila,
certifikati, poročila. Poverilnice `KMETIJA_EMAIL`, `KMETIJA_GESLO` (in `KMETIJA_API_URL`) iz okolja. Bralna orodja so dovoljena,
pisalna zahtevajo potrditev. Podrobnosti: `mcp-server/README.md`.
**Ko spreminjaš `/api` (`backend/api.py`), posodobi tudi orodja v `mcp-server/streznik.py`, njihove opise in teste.**

**github** (uradni `github-mcp-server` v Dockerju; nabori orodij: repos, pull_requests, actions).
Žeton prebere iz okoljske spremenljivke `GITHUB_PERSONAL_ACCESS_TOKEN` (npr. `export GITHUB_PERSONAL_ACCESS_TOKEN=$(gh auth token)`).
Uporabi ga za branje PR-jev, stanja GitHub Actions in logov neuspelih jobov. Repozitorij: `klemencic/kmetija-na-dom` (fork; PR-ji gredo v `main` forka, **ne** v `leskovar02/…`).

## Znane pasti

- Testni odjemalec ne sme deliti app contexta s testom (Flask-Login hrani uporabnika v `g`) → fixture `tovarna` vrača id-je.
- Python lokalno mora biti 3.12 kot v CI; različice paketov so zaklenjene (SQLAlchemy 2.1 bi privzeto zahteval psycopg 3).
- Ročni HTTP preizkusi na Windows (Git Bash): `curl --data-urlencode` kodira šumnike v cp1250, ne UTF-8 → uporabi Python (`urllib`/`httpx`).
- Primerjava besedil brez velikih/malih črk s šumniki: v Pythonu s `casefold()`, ne s SQL `lower()` (SQLite pretvori le ASCII).
- MCP SDK je **v2** (`mcp==2.3.0`): `from mcp.server.mcpserver import MCPServer` – `FastMCP` iz v1 ne obstaja več. Pred uporabo API preveri nameščeni paket.
- `claude -p` (brez uporabnika) zavrne orodja iz `ask` – za demonstracijo jih uporabnik izrecno dovoli z `--allowedTools`.
- `func.now()` vrne čas baze (PostgreSQL: Europe/Ljubljana, SQLite: UTC) – v testih uporabi `tovarna.zapri_v_bazi_pred(...)`.
