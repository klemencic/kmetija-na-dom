---
name: nova-stran
description: Doda novo stran (pot v Flask Blueprintu + predlogo Jinja + povezavo v meniju + teste) v aplikacijo Kmetija na dom. Uporabi, kadar uporabnik želi novo stran, pogled, poročilo ali obrazec za kupca ali kmetovalca, ali kadar naloga v docs/specs/*/tasks.md zahteva novo pot ali predlogo.
---

# Nova stran (Blueprint + Jinja predloga)

Aplikacija je strežniško izrisana: vsaka stran = ena pot v `backend/<modul>.py` + ena predloga v `frontend/<ime>.html`.
Ni skupne `base.html` – glava in meni se kopirata iz obstoječe predloge iste vloge.

## Koraki

1. **Preberi zahteve**: ustrezno zgodbo v `docs/05-uporabniske-zgodbe.md` (ali `docs/specs/NNN-*/spec.md`) in wireframe v `docs/wireframes/`, če obstaja.
2. **Modul**: obstoječe področje → dodaj pot v obstoječi Blueprint; novo področje → nov modul `backend/<podrocje>.py`
   po predlogi [`blueprint.py`](blueprint.py) in ga registriraj v `create_app()` v `backend/app.py`
   (`app.register_blueprint(...)`, uvoz po abecedi; ime modula dodaj v `known-first-party` v `pyproject.toml` – zahteva potrditev).
3. **Dostop**: `@zahteva_vlogo("kmetovalec")` ali `@zahteva_vlogo("kupec")` (iz `auth.py`), za vse prijavljene `@login_required`.
   Podatke vedno filtriraj po lastniku (`current_user.kmetija.id` / `current_user.id`); tuj zapis → `abort(404)`.
4. **Logika ločeno od poti**: izračune (vsote, filtre) napiši kot čisto funkcijo z jasnimi vhodi (id-ji, datumi), da jo lahko testiraš brez HTTP.
   Denar in količine kot `Decimal`; vhodne parametre beri iz `request.args` (GET) / `request.form` (POST) in jih validiraj → seznam `napake`.
5. **Predloga**: kopiraj [`predloga.html`](predloga.html) v `frontend/<ime>.html` (ime s pomišljaji, npr. `kmetovalec-porocila.html`).
   - meni kmetovalca: stranski meni `stranski-meni` (kot `inventar.html`); meni kupca: `glava-meni` (kot `narocila.html`),
   - zneski `{{ x|evro }} €`, količine `{{ x|kolicina }} {{ enota }}`, datumi `{{ x|datum }}`,
   - prazno stanje z `{% else %}` v zanki, sporočila z `get_flashed_messages()`,
   - obstoječi razredi iz `frontend/style.css` (`tabela-okvir`, `vsebina-glava`, `sporocilo`, `obvestilo`); nov CSS dodaj na konec `style.css`.
6. **Meni**: novo povezavo dodaj v **vse** predloge te vloge. Seznam poišči z
   `grep -l 'href="/inventar"' frontend/*.html` (kmetovalec) oziroma `grep -l 'href="/kosarica"' frontend/*.html` (kupec).
   Pozor: `kmetija.html` ima meni za obe vlogi v `{% if current_user.vloga == "kmetovalec" %}`.
7. **Testi** (skill `pisanje-testov`): vsaj
   - backend: uspešen prikaz, dostop napačne vloge (403), neprijavljen (302 na `/`), izolacija tuje kmetije, validacija vhodov, čista funkcija;
   - frontend (`frontend/tests/`): izris predloge s praznim in polnim kontekstom.
8. **Preveri**: `ruff check . && ruff format --check . && djlint frontend --lint && npm run lint:css && pytest`.
9. Če delaš po specifikaciji, odkljukaj opravljene naloge v `docs/specs/NNN-*/tasks.md`.

## Pogoste napake

- Pozabljena registracija Blueprinta → 404 na novi poti.
- Povezava v meniju dodana le v eno predlogo.
- `float` namesto `Decimal` → napačno zaokroževanje zneskov.
- Datumski filter »do« mora vključiti cel dan (`< do + 1 dan`).
- Združevanje po nazivu namesto po `id` – dva izdelka imata lahko enako ime.
- Wireframe: številke `WF-xx` ne sledijo seznamu v `06-wireframes.md` – odpri sliko in preveri naslov strani.
