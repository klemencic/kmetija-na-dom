# Specifikacija 002: Certifikati kakovosti na profilu kmetije

Status: osnutek pripravil agent iz US-11, pregled uporabnika v PR · Uporabniška zgodba: **US-11** (`docs/05-uporabniske-zgodbe.md`) · Funkcionalnost #11 (`docs/02-funkcionalnosti-in-obseg.md`) · Wireframe: ni posebnega; meni »Certifikati kakovosti« je v WF-08/WF-10/WF11, tabela po vzoru inventarja (WF11)

## Uporabniška zgodba

Kot **kmetovalec** želim upravljati certifikate kakovosti na profilu svoje kmetije, da kupcem dokažem verodostojnost in visoko kakovost svojih pridelkov.

## Obseg

**Vključeno**
- Seznam, dodajanje, urejanje in brisanje certifikatov za kmetovalca.
- Prikaz certifikatov na javnem profilu kmetije (`/kmetije/<id>`).
- Nova tabela `certifikat` (nova tabela je varna: `db.create_all()` jo ustvari ob zagonu; obstoječe tabele se ne spreminjajo).

**Ni vključeno**
- Nalaganje datotek (PDF/slike certifikata), datum veljavnosti, potrjevanje certifikatov s strani administratorja (US-12).
- Filtriranje izdelkov po certifikatih.

## Zahteve

| ID | Zahteva |
|---|---|
| Z1 | Stran `/kmetovalec/certifikati` prikaže certifikate kmetije prijavljenega kmetovalca (razvrščene po nazivu) in obrazec za nov certifikat. |
| Z2 | Certifikat ima **naziv** (obvezen, 1–150 znakov po odstranitvi presledkov) in **opis** (obvezen, 1–2000 znakov). |
| Z3 | Naziv mora biti znotraj ene kmetije enoličen ne glede na velike/male črke (»Certifikat s tem nazivom že obstaja.«). Različni kmetiji lahko imata certifikat z enakim nazivom. |
| Z4 | Urejanje na `/kmetovalec/certifikati/<id>/uredi` (GET obrazec, POST shrani) z enakimi pravili kot Z2, Z3. |
| Z5 | Brisanje na `/kmetovalec/certifikati/<id>/izbrisi`: GET prikaže potrditev, POST certifikat trajno izbriše. |
| Z6 | Ob napaki validacije se obrazec prikaže znova z vnesenimi podatki, seznamom napak in statusom `400`; ob uspehu `flash` sporočilo in preusmeritev na seznam. |
| Z7 | Dostop: samo vloga `kmetovalec` (kupec `403`, neprijavljen preusmeritev na `/`). Certifikat druge kmetije → `404` (pri urejanju in brisanju). |
| Z8 | Javni profil kmetije prikaže razdelek »Certifikati kakovosti« z nazivom in opisom vsakega certifikata; brez certifikatov: »Kmetija nima navedenih certifikatov.« Viden je vsem prijavljenim uporabnikom. |
| Z9 | Povezava »Certifikati« je v meniju vseh strani kmetovalca (tudi na novih straneh). |

## Sprejemni kriteriji

1. **Dano** kmetovalec, **ko** doda certifikat »Ekološka pridelava« z opisom, **potem** se ta prikaže na seznamu in na javnem profilu njegove kmetije.
2. **Dano** prazen naziv ali opis oziroma naziv daljši od 150 znakov, **ko** odda obrazec, **potem** dobi sporočilo o napaki in status 400; certifikat ni shranjen.
3. **Dano** certifikat »Ekološka pridelava«, **ko** doda »ekološka PRIDELAVA«, **potem** dobi napako o podvojenem nazivu.
4. **Dano** obstoječ certifikat, **ko** ga uredi, **potem** sta na profilu nova naziv in opis.
5. **Dano** obstoječ certifikat, **ko** potrdi brisanje, **potem** certifikata ni več na seznamu in profilu.
6. **Dano** certifikat druge kmetije, **ko** kmetovalec odpre urejanje ali pošlje brisanje, **potem** dobi 404 in certifikat ostane nespremenjen.
7. **Dano** kupec, **ko** odpre `/kmetovalec/certifikati`, **potem** dobi 403; na profilu kmetije pa certifikate vidi.
