# Specifikacija 001: Poročila o prodaji za kmetovalce

Status: osnutek pripravil agent iz US-07, pregled uporabnika v PR · Uporabniška zgodba: **US-07** (`docs/05-uporabniske-zgodbe.md`) · Funkcionalnost #7 (`docs/02-funkcionalnosti-in-obseg.md`) · Wireframe: `docs/wireframes/WF-10.png`

## Uporabniška zgodba

Kot **kmetovalec** želim generirati osnovna poročila o prodaji in prihodkih, da lahko analiziram uspešnost svojega poslovanja na platformi.

## Obseg

**Vključeno**
- Nova stran »Poročila« v meniju kmetovalca.
- Izbira časovnega obdobja (od – do, oba dneva vključena).
- Povzetek: skupni prihodek, število zaprtih naročil, prodane količine po enotah.
- Razčlenitev po izdelkih.

**Ni vključeno**
- Grafa »Prihodki po obdobjih« in »Prodaja – zaprta naročila« ter gumb »Izvozi CSV« iz WF-10 (kasnejša nadgradnja), primerjava obdobij, poročila za administratorja.
- Spremembe podatkovnega modela (poročilo se izračuna iz obstoječih tabel `narocilo` in `narocilo_izdelek`).

## Zahteve

| ID | Zahteva |
|---|---|
| Z1 | Stran je dostopna na `/kmetovalec/porocila` samo prijavljenim uporabnikom z vlogo `kmetovalec`. Kupec dobi `403`, neprijavljen uporabnik je preusmerjen na vstopno stran. |
| Z2 | Upoštevajo se **izključno naročila s stanjem »zaprto«** kmetije prijavljenega kmetovalca. Naročila drugih kmetij in naročila v drugih stanjih ne vplivajo na poročilo. |
| Z3 | Obdobje se izbere s parametroma `od` in `do` (format `YYYY-MM-DD`). Naročilo spada v obdobje glede na **datum zaprtja** (takrat je bila prodaja realizirana ob prevzemu). Oba dneva sta vključena. |
| Z4 | Brez parametrov je privzeto obdobje **zadnjih 30 dni** (od danes − 29 dni do danes). |
| Z5 | Neveljaven datum ali `od` > `do` → stran se prikaže s sporočilom o napaki (status `400`) in brez podatkov poročila. |
| Z6 | Povzetek (kartici »Prihodki« in »Prodane količine« kot v WF-10) prikaže: skupni prihodek (v €), število zaprtih naročil in prodane količine, **ločeno po enotah** (npr. »179,6 kg · 12 kos«; enote se ne seštevajo med seboj). |
| Z7 | Razčlenitev po izdelkih (tabela kot v WF-10): naziv, prodana količina z enoto, prihodek in delež prihodkov (v %, 1 decimalka); razvrščeno po prihodku padajoče (pri enakem prihodku po nazivu). Vključeni so tudi izdelki, ki so bili medtem odstranjeni iz ponudbe. |
| Z8 | Prihodek se računa iz cene ob oddaji naročila (`narocilo_izdelek.cena × kolicina`), ne iz trenutne cene izdelka. Zneski so `Decimal`, zaokroženi na 2 decimalki. |
| Z9 | Ob odsotnosti prodaje v obdobju stran prikaže »V izbranem obdobju ni zaprtih naročil.« in prihodek 0,00 €. |
| Z10 | Povezava »Poročila« je v stranskem meniju vseh strani kmetovalca in v meniju kmetovalca na profilu kmetije. |

## Sprejemni kriteriji

1. **Dano** kmetovalec z zaprtimi naročili v obdobju, **ko** odpre poročilo za to obdobje, **potem** vidi skupni prihodek, ki je enak vsoti `cena × količina` vseh postavk teh naročil.
2. **Dano** naročila v stanjih »potrjeno«, »v pripravi«, »za prevzem«, »zavrnjeno«, **ko** odpre poročilo, **potem** ta naročila niso upoštevana.
3. **Dano** zaprto naročilo druge kmetije, **ko** kmetovalec odpre poročilo, **potem** to naročilo ni upoštevano.
4. **Dano** naročilo zaprto zadnji dan obdobja ob 23:30, **ko** je `do` ta dan, **potem** je naročilo upoštevano; naročilo, zaprto naslednji dan, ni.
5. **Dano** prodaja 2,5 kg jabolk in 10 kos jajc, **ko** odpre poročilo, **potem** povzetek prikaže »2,5 kg« in »10 kos« ločeno, razčlenitev pa ima dve vrstici, razvrščeni po prihodku.
6. **Dano** `od=2026-12-10&do=2026-12-01` ali `od=abc`, **ko** odpre poročilo, **potem** dobi sporočilo o napaki in status 400.
7. **Dano** kupec, **ko** odpre `/kmetovalec/porocila`, **potem** dobi 403.
8. **Dano** spremenjena cena izdelka po oddaji naročila, **ko** odpre poročilo, **potem** prihodek temelji na ceni ob oddaji.

## Odprta vprašanja (razrešena)

- *Datum naročila ali datum zaprtja?* → Datum zaprtja (Z3), ker se denar prejme ob prevzemu, ko kmetovalec naročilo zapre.
- *Kako šteti »število prodanih enot« pri različnih enotah?* → Ločeno po enoti (Z6).
