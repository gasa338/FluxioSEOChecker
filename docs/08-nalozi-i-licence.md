# 08 — Nalozi i licence

Fajlovi: `fluxio_accounts.py` (nalozi), `fluxio_license.py` (ključevi), `dialogs/fluxio_dlg_account.py` (prozori),
`dialogs/fluxio_dlg_license.py` (aktivacija), `tools/fluxio_keygen.py` (generator), `fluxio_config.py` (nivoi, tajna).

## Nalozi

Pri pokretanju (`main.fluxio_main` → `fluxio_account_startup`):

1. nema naloga → **prvi nalog** (postaje **administrator**);
2. zapamćena prijava (`accounts/remember`) → automatski;
3. inače → **prijava** (e-mail + lozinka). Odustajanje zatvara aplikaciju.

Nalozi: `<AppData>/fluxIO systems/TechnicalSEOChecker/fluxio_accounts.json`:

```json
{"version": 1, "accounts": [{
  "id": "uuid", "name": "Ime", "email": "ime@firma.rs", "role": "admin",
  "password": "pbkdf2$200000$<so>$<heš>",
  "license_key": "FXSEO-…", "license_email": "",
  "created": "…", "last_login": "…",
  "server_id": null, "sync": {"updated": 0, "pending": true}
}]}
```

### Uloge i prava (`fluxio_effective_role`, `fluxio_can`)

| Uloga | Kako se dobija | Upravljanje nalozima | Generator licenci | Sve funkcije bez ograničenja |
|---|---|---|---|---|
| **developer** | **samo** važećim ključem nivoa `D` za e-mail naloga | ✓ | ✓ | ✓ |
| **admin** | prvi nalog na računaru, ili admin dodeli | ✓ | — | prema licenci |
| **user** | admin doda nalog | — | — | prema licenci |

`role` u JSON-u može biti samo `admin` ili `user`; ručno upisan `developer` bez ključa daje **user** (zaštita od izmene fajla).

Meni naloga (gore desno): Moj nalog (ime, lozinka, ključ), Upravljanje nalozima (dodaj, nova lozinka, admin/korisnik,
obriši — uvek ostaje bar jedan admin), Generator licenci (developer), Licenca, Odjavi se.
Zaboravljena lozinka: admin/developer postavlja novu u Upravljanju nalozima.

## Licencni ključevi

Format: `FXSEO-<N><YYMMDD>-XXXXX-XXXXX-XXXXX-XXXXX`

- `N` = nivo: `P` Pro, `A` Agency, `D` Developer (`FLUXIO_TIER_CODES`); `YYMMDD` = važi do.
- Potpis = prvih 20 znakova Base32(`HMAC-SHA256(FLUXIO_LICENSE_SECRET, "email|N|YYMMDD")`) — ključ važi **samo za taj e-mail**.
- Bez ključa: 14 dana Pro probni period (`FLUXIO_TRIAL_DAYS`), zatim Besplatna verzija.
- Ograničenja po nivou: `FLUXIO_TIERS` u `fluxio_config.py` (`None` = bez ograničenja). Cene: `FLUXIO_PRICES`.

### Kako napraviti ključ

```powershell
# Pro na godinu (kupac)
python tools/fluxio_keygen.py kupac@firma.rs pro 365
# Agency na 2 godine
python tools/fluxio_keygen.py agencija@firma.rs agency 730
# DEVELOPER — pun pristup (za vas, autora aplikacije); 3650 dana = 10 godina
python tools/fluxio_keygen.py vas@email.rs developer 3650
```

Ili u aplikaciji (developer nalog): meni naloga → **Generator licenci** (isto, sa dugmetom Kopiraj).

### Licenca za administratora / za sebe

- **Vi (autor)**: napravite developer ključ za svoj e-mail i unesite ga pri pravljenju prvog naloga (ili Moj nalog →
  Licencni ključ). Nalog postaje *Developer*: sve bez ograničenja + generator licenci.
- **Administrator kod kupca** (vlasnik instalacije): to je prvi nalog na njegovom računaru; njegova licenca je običan
  Pro/Agency ključ za **njegov e-mail**. Administrator ne dobija developer prava.
- Licenca je vezana za **nalog**: unos u prozoru Licenca upisuje ključ u prijavljeni nalog (`fluxio_account_set_license`);
  pri prijavi se ključ naloga prenosi u podešavanja koja čita ostatak aplikacije (`fluxio_apply_license`).

### Bezbednost (važno)

- `FLUXIO_LICENSE_SECRET` potpisuje **sve** ključeve, uključujući developer. Promenite ga pre izdavanja, ne objavljujte
  ga (repozitorijum/izvorni kod kod kupaca), a posle promene svi stari ključevi prestaju da važe.
- `tools/` ne ide kupcima. Offline provera se može zaobići izmenom programa — pravu zaštitu daje web aktivacija (dole).
- Lozinke: PBKDF2-SHA256, 200.000 iteracija, nasumična so; lozinka se nigde ne čuva u čitljivom obliku.

## Plan: povezivanje sa webom (sledeća faza)

Struktura je već pripremljena (`FLUXIO_ACCOUNT_API_URL`, `server_id`, `sync`). Predlog:

| Endpoint | Ulaz | Izlaz |
|---|---|---|
| `POST /api/v1/auth/login` | email, lozinka, device_id | access token (kratak), refresh token, nalog |
| `POST /api/v1/auth/refresh` | refresh token | novi access token |
| `GET /api/v1/license` | token | `{tier, expires, limits, devices_used, devices_max, signature}` |
| `POST /api/v1/license/activate` | token, key, device_id | potvrda ili greška (broj uređaja, istekla) |
| `POST /api/v1/license/deactivate` | token, device_id | oslobađa uređaj |
| `POST /api/v1/accounts/sync` | token, izmene lokalnih naloga | serverska stanja + `server_id` |

Tok u aplikaciji:

1. Ako je `FLUXIO_ACCOUNT_API_URL` popunjen, prijava ide na server; lokalni nalog se poveže po e-mailu (`server_id`).
2. Server vraća **potpisani** odgovor o licenci (Ed25519 — u aplikaciji je samo javni ključ, pa se odgovor ne može
   falsifikovati kao HMAC čija je tajna u programu). Odgovor se kešira lokalno sa datumom.
3. Offline: važi poslednji potpisani odgovor još N dana (npr. 14), zatim traži ponovnu proveru.
4. `devices` iz `FLUXIO_TIERS` postaje stvarno ograničenje (device_id = heš mašine).
5. Developer/admin uloge dolaze sa servera; lokalni developer ključ ostaje kao rezervna opcija za razvoj.

Mesta u kodu za izmenu: `fluxio_account_startup` / `fluxio_dlg_login` (poziv servera), `fluxio_license_state` (čitanje
keširanog serverskog odgovora umesto/pored ključa), `fluxio_account_set_license` (aktivacija na serveru).
