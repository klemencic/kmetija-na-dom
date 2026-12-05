---
name: nov-adr
description: Napiše nov Architecture Decision Record (ADR) v docs/adr/ po predlogi projekta. Uporabi, ko se uvaja nova knjižnica, orodje, storitev ali arhitekturni vzorec, ko se spreminja ali razveljavlja obstoječa odločitev, ali ko uporabnik prosi za ADR.
---

# Nov ADR

1. Preberi obstoječe ADR-je v `docs/adr/` – preveri, da odločitev še ni zapisana in s katero je povezana.
2. Številka: naslednja prosta (`ls docs/adr/`), štirimestna: `0008`, `0009`…
   Ime datoteke: `docs/adr/NNNN-kratek-opis.md` (male črke, pomišljaji, brez šumnikov).
3. Vsebina po `docs/adr/adr-template.md`, v slovenščini:
   - frontmatter `status:` ena od `predlagano`, `sprejeto`, `zavrnjeno`, `zastarelo`, `preglašeno`; `datum:` v obliki `DD-MM-YYYY` (današnji),
   - naslov = odločitev (»Uporaba X za Y«),
   - vsaj dve obravnavani možnosti in utemeljitev, zakaj je izbrana boljša,
   - pozitivne **in** negativne posledice (iskreno; negativne niso prazne).
4. Če nova odločitev nadomešča staro: v stari spremeni le `status: preglašeno (NNNN)` – vsebine stare ne spreminjaj (urejanje `0001`–`0007` zahteva potrditev uporabnika).
5. Dodaj povezavo na ADR tam, kjer je odločitev uporabljena (README ali `docs/04-arhitektura-in-tehnoloski-sklad.md`), če je pomembna za razvijalce.
6. ADR je dokumentacija – lint/testi niso potrebni, preveri pa, da se Markdown pravilno prikaže (tabele, seznami).
