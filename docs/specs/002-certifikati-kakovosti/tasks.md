# Naloge 002: Certifikati kakovosti

Vhod: [`plan.md`](plan.md). Naloge izvajaj po vrsti; po vsaki poženi teste. Odkljukaj `[x]`, ko je naloga končana in testi zeleni.

## T1 – Model in validacija
- [x] T1.1 `Certifikat` v `backend/models.py` + relacija `Kmetija.certifikati`
- [x] T1.2 `preveri_certifikat(...)` v `backend/certifikati.py` (Z2, Z3)
- [x] T1.3 Enotski testi validacije (prazno, predolgo, podvojeno s šumniki in velikimi črkami, urejanje istega)
- [x] T1.4 `docs/03-podatkovni-model.md`: entiteta Certifikat

## T2 – Poti
- [x] T2.1 Blueprint `certifikati`: seznam + dodajanje, urejanje, brisanje (Z1, Z4–Z7)
- [x] T2.2 Registracija v `create_app()`; `certifikati` v `known-first-party` (`pyproject.toml`)
- [x] T2.3 Testi poti: K1–K7

## T3 – Predloge
- [x] T3.1 `certifikati.html`, `certifikat-uredi.html`, `certifikat-izbrisi.html`
- [x] T3.2 Razdelek »Certifikati kakovosti« na `kmetija.html` (Z8)
- [x] T3.3 Povezava »Certifikati« v meniju vseh strani kmetovalca (Z9)
- [x] T3.4 Testi predlog: izris seznama, prazno stanje, profil s certifikati, povezava v meniju

## T4 – Zaključek
- [x] T4.1 Lint in testi (SQLite + PostgreSQL) zeleni
- [x] T4.2 Ročni preizkus v `docker compose up` (tudi obstoječa baza: nova tabela se ustvari ob zagonu)
- [ ] T4.3 PR z opisom (orodje, model, posegi, spremembe AGENTS.md / skillov)
