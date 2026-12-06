---
status: sprejeto
datum: 05-12-2026
---

# JSON API v zaledju in lasten MCP strežnik (Python SDK) za uporabo aplikacije iz agenta

## Kontekst in problem
Kodirni agent naj aplikacijo ne le razvija, ampak jo tudi **uporablja** (pregled zaloge, naročila, certifikati, poročila).
Zaledje je bilo do zdaj izključno strežniško izrisano (HTML obrazci, ADR 0001) in ni imelo programskega vmesnika.
MCP strežnik potrebuje stabilen, strojno berljiv vmesnik in lastne poverilnice.

## Dejavniki odločanja
* Ena sama implementacija poslovnih pravil (validacija, prehodi stanj, lastništvo) za HTML in za agenta
* Agent ne sme imeti več pravic kot kmetovalec; poverilnice izven repozitorija
* Uradni MCP SDK, isti jezik kot zaledje (Python), testi v obstoječem CI
* Čim manj nove infrastrukture

## Obravnavane možnosti
* JSON API (`/api`) v obstoječi Flask aplikaciji + MCP strežnik v Pythonu, prijava z ločenim računom agenta prek `POST /prijava`
* MCP strežnik, ki razčlenjuje HTML strani (brez sprememb zaledja)
* MCP strežnik z neposrednim dostopom do baze (SQLAlchemy)
* API ključ namesto računa agenta

## Sprejeta odločitev in utemeljitev
Izbrana opcija: "JSON API v Flasku + MCP strežnik v Pythonu z računom agenta", ker API kliče iste funkcije kot HTML strani
(`filtriraj_izdelke`, `napaka_zaloge`, `spremeni_stanje_narocila`, `preveri_certifikat`, `izracunaj_porocilo`), zato pravila ostanejo na enem mestu.
Razčlenjevanje HTML bi bilo krhko ob vsaki spremembi predlog; neposreden dostop do baze bi obšel preverjanje vlog in lastništva.
Račun agenta z vlogo *kmetovalec* uporablja obstoječo prijavo in obstoječi model pravic, brez nove sheme za ključe.
SDK: uradni `mcp` 2.x (`MCPServer`), transport stdio; teste poganja pravi MCP odjemalec proti pravemu zaledju (WSGI).

### Pozitivne posledice
* Brez podvajanja poslovne logike; refaktor je zaščiten z obstoječimi testi
* Agent ima natanko pravice kmetovalca svoje kmetije (403/404 preverja zaledje)
* Pisalna orodja so v Claude Code nastavljena na `ask` – uporabnik potrdi vsako spremembo
* API je uporaben tudi za druge odjemalce (npr. mobilno aplikacijo iz »kasnejših nadgradenj«)

### Negativne posledice
* Sejna prijava prek HTML obrazca ni idealna za API (ni žetonov z omejenim obsegom, ni rotacije); ob širši uporabi → žetoni/API ključi
* Ni CSRF zaščite (enako kot pri obstoječih obrazcih, `docs/07-pregled-projekta.md`)
* Račun agenta je vezan na eno kmetijo (model 1 kmetovalec : 1 kmetija); za upravljanje obstoječe kmetije bi potrebovali več uporabnikov na kmetijo
* MCP SDK 2.x je nov – spremembe API (npr. `FastMCP` → `MCPServer`) zahtevajo zaklenjeno različico in pozornost ob nadgradnji
