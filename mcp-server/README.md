# MCP strežnik »kmetija« – Kmetija na dom

MCP strežnik, prek katerega kodirni agent (npr. Claude Code) **uporablja** aplikacijo Kmetija na dom v imenu kmetovalca:
pregleduje ponudbo in inventar, posodablja zalogo in cene, vodi naročila skozi stanja, dodaja certifikate in bere poročila o prodaji.

- SDK: uradni Python SDK [`mcp`](https://pypi.org/project/mcp/) 2.x (`MCPServer`), transport **stdio** (teče lokalno).
- Kliče obstoječi **JSON API** zaledja (`backend/api.py`, predpona `/api`) – lokalno (`docker compose`) ali na Renderju.
- Poslovna pravila (validacija, dovoljeni prehodi stanj, lastništvo) ostanejo v zaledju; strežnik vhode preveri še sam (sheme argumentov).

```
Claude Code ──stdio/MCP──> streznik.py ──HTTPS + sejni piškotek──> Flask /api/* ──> PostgreSQL
                              (orodja, viri)      (prijava: POST /prijava z računom agenta)
```

## Poverilnice (ločen račun agenta)

Strežnik se prijavi z **ločenim uporabniškim računom agenta** prek obstoječe prijave (`POST /prijava`), z vlogo *kmetovalec*.
Agent ima tako natanko pravice kmetovalca svoje kmetije – nič več.

1. V aplikaciji registrirajte nov račun (npr. `agent@kmetija.local`, vloga **kmetovalec**, z močnim naključnim geslom).
2. Poverilnice nastavite **samo kot okoljske spremenljivke** (nikoli v repozitorij ali `.mcp.json`):

| Spremenljivka | Pomen | Privzeto |
|---|---|---|
| `KMETIJA_API_URL` | naslov aplikacije (lokalno ali Render, npr. `https://kmetija-frontend.onrender.com`) | `http://localhost` |
| `KMETIJA_EMAIL` | e-naslov računa agenta | – (obvezno) |
| `KMETIJA_GESLO` | geslo računa agenta | – (obvezno) |

```powershell
# PowerShell
$env:KMETIJA_EMAIL = "agent@kmetija.local"
$env:KMETIJA_GESLO = "<geslo agenta>"
```
```bash
# bash
export KMETIJA_EMAIL=agent@kmetija.local KMETIJA_GESLO='<geslo agenta>'
```

## Zagon

Strežnik zažene agent sam iz [`.mcp.json`](../.mcp.json) (strežnik `kmetija`) z [uv](https://docs.astral.sh/uv/):

```json
"kmetija": {
  "command": "uv",
  "args": ["run", "--no-project", "--with-requirements", "mcp-server/requirements.txt", "python", "mcp-server/streznik.py"],
  "env": { "KMETIJA_API_URL": "${KMETIJA_API_URL:-http://localhost}", "KMETIJA_EMAIL": "${KMETIJA_EMAIL}", "KMETIJA_GESLO": "${KMETIJA_GESLO}" }
}
```

Ročni zagon (za razhroščevanje; strežnik nato čaka na MCP sporočila na stdin):
```bash
pip install -r mcp-server/requirements.txt      # ali: uv run --no-project --with-requirements mcp-server/requirements.txt ...
python mcp-server/streznik.py
```

Preverjanje povezave v Claude Code: `claude` v korenu repozitorija → potrdite strežnik iz `.mcp.json` → `/mcp` mora pokazati **kmetija: connected**.

## Orodja

| Orodje | Vrsta | Argumenti (validacija) | Kaj naredi |
|---|---|---|---|
| `isci_izdelke` | branje | `iskanje` ≤ 100 znakov, `kategorija` ∈ {zelenjava, sadje, mlecni-izdelki, jajca, med, drugo}, `tip_kmetije` ∈ {ekoloska, integrirana, mesana}, `cena_do` 0–10 000 | iskanje po ponudbi vseh kmetij (aktivni izdelki z zalogo, ≤ 50 zadetkov) |
| `moj_inventar` | branje | – | aktivni izdelki kmetije agenta z `id` |
| `seznam_narocil` | branje | `stanje` ∈ 6 stanj naročila | naročila s kupcem, postavkami, zneskom in `dovoljeni_prehodi` |
| `porocilo_prodaje` | branje | `od`, `do` datuma ISO, `od ≤ do` | prihodek, količine po enotah in razčlenitev po izdelkih (zaprta naročila) |
| `posodobi_izdelek` | **pisanje** | `izdelek_id` ≥ 1; `zaloga` 0–1 000 000, ≤ 3 decimalke; `cena` 0–100 000, ≤ 2 decimalki; vsaj eno od obeh | spremeni zalogo in/ali ceno svojega izdelka (pri enoti *kos* zaledje zahteva celo število) |
| `spremeni_stanje_narocila` | **pisanje** | `narocilo_id` ≥ 1; `novo_stanje` ∈ {potrjeno, zavrnjeno, v-pripravi, za-prevzem, zaprto} | premakne naročilo po dovoljenem poteku; *zavrnjeno* vrne zalogo |
| `dodaj_certifikat` | **pisanje** | `naziv` 1–150 znakov, `opis` 1–2000 znakov, ne samo presledki | doda certifikat na javni profil (naziv enoličen) |

Vsa orodja imajo opis, JSON shemo argumentov (iz tipov in `pydantic.Field`) ter oznake `readOnlyHint`.
Neveljavni argumenti so zavrnjeni **pred** klicem zaledja; napake zaledja (npr. nedovoljen prehod, podvojen naziv)
se agentu vrnejo kot berljivo sporočilo (`is_error`), npr. *»Aplikacija je zavrnila zahtevo (400): Iz stanja "Potrjeno" ni mogoče preiti v izbrano stanje.«*

## Viri

| URI | Vsebina |
|---|---|
| `kmetija://podatkovni-model` | opis entitet in pravil + **živi šifranti** iz `/api/sifranti` (kategorije, enote, tipi kmetij, dovoljeni prehodi stanj) |
| `kmetija://moja-kmetija` | profil kmetije agenta (JSON): naziv, naslov, kraj, tip, povprečna ocena, certifikati |

## Varnost

- Agent ima le pravice kmetovalca svoje kmetije (preverja zaledje: tuji izdelki/naročila → 404, druge vloge → 403).
- V [`.claude/settings.json`](../.claude/settings.json) so bralna orodja v `allow`, **pisalna v `ask`**: Claude Code pred vsako spremembo vpraša uporabnika.
- Poverilnice samo v okoljskih spremenljivkah; `.env*` je agentu prepovedan (`deny`).

## Testi

```bash
pytest mcp-server -q
```
Testi (`tests/test_streznik.py`) povežejo pravega MCP odjemalca (`mcp.Client`, v procesu) s strežnikom, ta pa kliče **pravo Flask zaledje**
prek `httpx.WSGITransport` s testno bazo (SQLite ali PostgreSQL v CI): seznam orodij in shem, branje, pisanje (preverjeno v bazi),
validacija argumentov, napačne in manjkajoče poverilnice.

## Primer uporabe z agentom

Lokalno okolje: `docker compose up`, račun agenta `agent@kmetija.local` (Kmetija Pri Novaku), 5 izdelkov, kupec z 3 naročili v stanju »čaka na potrditev«.
Ukaz (Claude Code, Sonnet 5.5):

```text
claude -p "Si pomočnik Kmetije Pri Novaku. Uporabi izključno orodja in vire MCP strežnika kmetija.
1) preberi vir kmetija://podatkovni-model; 2) preglej inventar in vsem izdelkom z zalogo manjšo od 5 nastavi zalogo na 20;
3) poišči naročila, ki čakajo na potrditev, in jih potrdi; 4) dodaj certifikat 'Ekološka pridelava' z opisom '…';
5) na koncu kratko povzemi, kaj si spremenil." --mcp-config .mcp.json
```

**1. zagon – privzete nastavitve projekta (pisalna orodja v `ask`, brez uporabnika v načinu `-p`).**
Agent je prebral vir in podatke, vse spremembe pa so bile zavrnjene – varnostna omejitev deluje:

```
ReadMcpResourceTool kmetija://podatkovni-model
mcp__kmetija__moj_inventar {}
mcp__kmetija__seznam_narocil {"stanje": "caka-na-potrditev"}
mcp__kmetija__posodobi_izdelek {"izdelek_id": 3, "zaloga": 20}   → zavrnjeno: »haven't granted it yet«
… (vse pisalne zahteve zavrnjene; baza nespremenjena)
```

**2. zagon – uporabnik izrecno dovoli orodja strežnika `kmetija` (`--allowedTools "mcp__kmetija__*"`).** 9 klicev MCP:

```
mcp__kmetija__moj_inventar {}
mcp__kmetija__seznam_narocil {}
ReadMcpResourceTool {"server": "kmetija", "uri": "kmetija://podatkovni-model"}
mcp__kmetija__posodobi_izdelek {"izdelek_id": 3, "zaloga": 20}
mcp__kmetija__posodobi_izdelek {"izdelek_id": 2, "zaloga": 20}
mcp__kmetija__spremeni_stanje_narocila {"narocilo_id": 1, "novo_stanje": "potrjeno"}
mcp__kmetija__spremeni_stanje_narocila {"narocilo_id": 2, "novo_stanje": "potrjeno"}
mcp__kmetija__spremeni_stanje_narocila {"narocilo_id": 3, "novo_stanje": "potrjeno"}
mcp__kmetija__dodaj_certifikat {"naziv": "Ekološka pridelava", "opis": "Certifikat Zveze ekoloških kmetov Slovenije, velja za vso zelenjavo."}
```

Povzetek agenta (skrajšano):
> **Zaloge:** Buče (id 3) 2 → 20 kos, Rdeča pesa (id 2) 2 → 20 kg; ostali izdelki (Cvetlični med 11, Jajca 48, Korenje 21) nespremenjeni.
> **Naročila:** št. 1 (15,20 €), št. 2 (3,60 €) in št. 3 (15,00 €) kupca Maja Kovač so zdaj »potrjeno«.
> **Certifikat:** dodan »Ekološka pridelava«.

Preverjeno v bazi in v dnevniku zaledja (`docker logs kmetija_backend`): `PATCH /api/kmetovalec/izdelki/2` in `/3` → 200,
`POST /api/kmetovalec/narocila/{1,2,3}/stanje` → 200, `POST /api/kmetovalec/certifikati` → 201.
