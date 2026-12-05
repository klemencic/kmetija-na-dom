# Kmetija na dom

[![CI/CD](https://github.com/klemencic/kmetija-na-dom/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/klemencic/kmetija-na-dom/actions/workflows/ci-cd.yml)

### Opis

Kmetija na dom je spletna aplikacija in storitev, ki neposredno poveže kmete s kupci njihovih pridelkov oziroma izdelkov. Skozi aplikacijo je možno izbirati kmetije, brskati po inventarju izbrane kmetije, filtrirati izdelke glede na dane kriterije ter naročevati le-te.

Ob oddanem naročilu kmet pripravi njegovo vsebino ter pozove kupca za prevzem. Ta nato obišče kmetijo in prevzame naročene artikle.

Namen aplikacije je omogočanje kupcem nakupa sveže, doma pridelane hrane, ki ne prepotuje velikih razdalj, ter kmetom omogočiti pravičen zaslužek.

### Uporabljene tehnologije

HTML5, CSS, Jinja, Python (+ venv), Flask (+ Flask-Login), PostgreSQL, Docker, Git, GitHub Actions, Render

### Dokumentacija

Za dostop in uporabo celotne spletne aplikacije so potrebni naslednji koraki:
1) Pull iz GitHuba na svoj osebni računalnik
2) Odprite cmd / terminalno okno v direktoriju mape, ki je bila prenesena z GitHuba
3) Potrebno je zagnati Docker Desktop z komando `docker desktop start`
4) Nato je potrebno pognati Docker kontejner, ki zažene vse vsebnike z komando `docker compose up --build`
5) Po končanem zagonu odpremo katerikoli brskalnik in v naslovno vrstico vnesemo `http://localhost`, če se ta ne odzove poskusimo na `http://localhost:5000`
6) Zdaj bi morali videti naslovno stran spletne aplikacije v katero lahko vstopimo
7) Da vse skupaj ugasnemo izvršimo komandi `docker compose stop` ali `docker compose down`, če želimo umakniti kontejner in njegove vsebnike z računalnika, na koncu pa še `docker desktop stop` za zaustavitev Docker pogona

Pregled projekta ob prevzemu: [`docs/07-pregled-projekta.md`](docs/07-pregled-projekta.md).

Kmetovalec ima na voljo tudi **poročila o prodaji** (`/kmetovalec/porocila`, US-07, [specifikacija 001](docs/specs/001-porocila-prodaje/spec.md)).

### Razvoj, lint in testi

```bash
python -m venv .venv
.venv/Scripts/activate            # Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements-dev.txt
npm ci                            # stylelint za CSS

# lint
ruff check . && ruff format --check .     # backend (Python)
djlint frontend --lint                    # frontend (Jinja predloge)
npm run lint:css                          # frontend (CSS)

# testi (privzeto SQLite v pomnilniku; za PostgreSQL nastavite TEST_DATABASE_URL)
pytest --cov
```

Testi so v `backend/tests/` (poti, poslovna logika, validacije) in `frontend/tests/` (izris predlog, filtri, meni glede na vlogo).

### CI/CD

Cevovod [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml) se sproži ob vsakem pull requestu v `main` in ob vsakem pushu na `main`:

| Job | Kaj naredi |
|---|---|
| `lint` | `ruff check`, `ruff format --check`, `djlint`, `stylelint` (pip in npm cache) |
| `build` | preveri zagon aplikacije, zgradi Docker sliki `kmetija-backend` in `kmetija-frontend` (cache plasti `type=gha`), shrani ju kot artefakt `docker-images` |
| `test` | `pytest` proti PostgreSQL 15 (service container); artefakt `coverage-report` (XML, HTML, JUnit) |
| `deploy` | samo ob pushu na `main` in če so `lint`, `build`, `test` uspešni; okolje `production`. Naloži sliki iz artefakta, ju objavi na `ghcr.io` in sproži Render deploy hooka |

Odločitev je opisana v [ADR 0007](docs/adr/0007-ci-cd.md). Veja `main` je zaščitena: združitev je mogoča le prek PR z uspešnimi preverbami `lint`, `build` in `test`.

#### Nastavitev namestitve (enkratno)

1. Po prvem uspešnem jobu `deploy` (ali ročno) na GitHubu → *Packages* nastavite paketa `kmetija-na-dom-backend` in `kmetija-na-dom-frontend` na **Public**.
2. Na [Render](https://render.com) ustvarite:
   - **PostgreSQL** (Free) in kopirajte *Internal Database URL*,
   - **Web Service → Existing image** `ghcr.io/klemencic/kmetija-na-dom-backend:latest` z okoljskima spremenljivkama `DATABASE_URL` (iz baze) in `SECRET_KEY` (naključen niz), Health check path `/zdravje`,
   - **Web Service → Existing image** `ghcr.io/klemencic/kmetija-na-dom-frontend:latest` z okoljsko spremenljivko `BACKEND_URL=https://<backend>.onrender.com`.
3. Pri obeh storitvah v *Settings → Deploy Hook* kopirajte URL in ga na GitHubu (*Settings → Environments → production*) shranite kot secret `RENDER_DEPLOY_HOOK_BACKEND` oziroma `RENDER_DEPLOY_HOOK_FRONTEND`. V istem okolju dodajte spremenljivko `FRONTEND_URL` (javni URL aplikacije).
4. Ponovno zaženite job `deploy` (*Actions → Re-run jobs*).

Javni URL aplikacije: *(dopolnite po prvi namestitvi)*

### Agentno programiranje

Projekt je pripravljen za delo s kodirnim agentom **[Claude Code](https://docs.claude.com/en/docs/claude-code)** (Anthropic).

**Zagon**

```bash
# enkratna priprava okolja (agent sam poganja lint in teste iz .venv)
python -m venv .venv && .venv/Scripts/pip install -r backend/requirements-dev.txt && npm ci

# žeton za MCP strežnik github in poverilnice računa agenta za strežnik kmetija (ne zapisujte jih v datoteke)
export GITHUB_PERSONAL_ACCESS_TOKEN=$(gh auth token)
export KMETIJA_EMAIL=agent@kmetija.local KMETIJA_GESLO='<geslo agenta>'   # glej mcp-server/README.md

claude          # v korenu repozitorija; ob prvem zagonu potrdite zaupanje mapi in strežnik iz .mcp.json
```

Claude Code je na voljo tudi kot razširitev za VS Code. Za strežnik `github` mora teči Docker, za `kmetija` pa [uv](https://docs.astral.sh/uv/) in aplikacija (lokalno ali Render).

**Datoteke za agenta**

| Datoteka | Namen |
|---|---|
| [`AGENTS.md`](AGENTS.md) | glavna navodila: ukazi, struktura, dokumentacija, konvencije, prepovedane spremembe, varnost |
| [`CLAUDE.md`](CLAUDE.md) | za Claude Code: uvozi `AGENTS.md` (`@AGENTS.md`) |
| [`.claude/settings.json`](.claude/settings.json) | dovoljenja (`allow` / `ask` / `deny`) in hook `PostToolUse` |
| [`.claude/hooks/lint_spremenjeno.py`](.claude/hooks/lint_spremenjeno.py) | po urejanju datoteke zažene ruff / djlint / stylelint in napake vrne agentu |
| [`.claude/skills/nova-stran/`](.claude/skills/nova-stran/SKILL.md) | skill: nova stran (Blueprint + predloga + meni + testi), s predlogama `blueprint.py` in `predloga.html` |
| [`.claude/skills/pisanje-testov/`](.claude/skills/pisanje-testov/SKILL.md) | skill: testi po konvencijah projekta (fixture, SQLite/PostgreSQL) |
| [`.claude/skills/nov-adr/`](.claude/skills/nov-adr/SKILL.md) | skill: nov ADR po predlogi |
| [`.mcp.json`](.mcp.json) | MCP strežnika `kmetija` (lasten, `mcp-server/`) in `github` (Docker, žeton iz `GITHUB_PERSONAL_ACCESS_TOKEN`) |
| [`mcp-server/`](mcp-server/README.md) | lasten MCP strežnik: agent prek JSON API (`/api`) uporablja aplikacijo – 7 orodij, 2 vira ([ADR 0008](docs/adr/0008-json-api-in-mcp-streznik.md)) |
| [`docs/specs/`](docs/specs/) | specifikacijski tok `spec.md` → `plan.md` → `tasks.md`: 001 poročila o prodaji, 002 certifikati kakovosti |
| [`docs/adr/`](docs/adr/), [`docs/05-uporabniske-zgodbe.md`](docs/05-uporabniske-zgodbe.md), [`docs/wireframes/`](docs/wireframes/) | kontekst, ki ga agent prebere pred delom (glej tabelo v `AGENTS.md`) |
