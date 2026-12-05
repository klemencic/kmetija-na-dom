# Naloge 001: Poročila o prodaji

Vhod: [`plan.md`](plan.md). Naloge izvajaj po vrsti; po vsaki poženi teste. Odkljukaj `[x]`, ko je naloga končana in testi zeleni.

## T1 – Izračun poročila (backend, brez HTTP)
- [x] T1.1 `backend/porocila.py`: dataclassa `VrsticaIzdelka`, `Porocilo`; funkcija `izracunaj_porocilo(kmetija_id, od, do)` (Z2, Z3, Z6–Z8)
- [x] T1.2 `_preberi_obdobje(args, danes)` s privzetim obdobjem in napakami (Z4, Z5)
- [x] T1.3 Testi funkcij: zaprta/nezaprta, tuja kmetija, meje obdobja, enote ločeno, razvrstitev in delež, cena ob oddaji, odstranjen izdelek, prazno obdobje, privzeto in neveljavno obdobje

## T2 – Pot in registracija
- [x] T2.1 Blueprint `porocila`, pot `GET /kmetovalec/porocila` z `@zahteva_vlogo("kmetovalec")` (Z1)
- [x] T2.2 Registracija v `create_app()`; filter `odstotek`
- [x] T2.3 Testi poti: 200 za kmetovalca, 403 za kupca, 302 za neprijavljenega, 400 za neveljavno obdobje

## T3 – Predloga in meni (frontend)
- [x] T3.1 `frontend/kmetovalec-porocila.html` po WF-10: obrazec obdobja, kartici, tabela, prazno stanje, napake (Z6, Z7, Z9)
- [x] T3.2 CSS za kartice poročila v `frontend/style.css`
- [x] T3.3 Povezava »Poročila« v meniju vseh 7 predlog kmetovalca (Z10)
- [x] T3.4 Testi predloge: polno poročilo, prazno, napaka; povezava v meniju vseh predlog kmetovalca

## T4 – Zaključek
- [x] T4.1 `ruff check . && ruff format --check . && djlint frontend --lint && npm run lint:css && pytest` – vse zeleno (tudi proti PostgreSQL)
- [x] T4.2 Ročni preizkus v `docker compose up` (kmetovalec z zaprtimi naročili)
- [x] T4.3 `docs/05-uporabniske-zgodbe.md` ostane nespremenjen (zgodba velja); implementacija je zabeležena v README in PR
- [ ] T4.4 PR v `main` forka z opisom (orodje, model, posegi, uporabljeni skilli)
