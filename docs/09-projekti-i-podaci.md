# 09 — Projekti i podaci

## Projekat `.fxseo` (fluxio_crawl_ctrl.py)

Gzip JSON:

```json
{"app": "fluxio-seo-checker", "version": "1.3.0", "saved": "ISO datum",
 "project": {…fluxio_project…}, "input": "URL-ovi za analizu (tekst)", "order": [URL-ovi],
 "pages": [stranice — vidi 03-analiza.md], "robots": {domen: …}, "vitals": [redovi], "site": {domen: provere servera}}
```

Model projekta (`fluxio_project.py`, `FLUXIO_PROJECT_DEFAULT`): `name, client, site, notes`,
`scope` (include/exclude/ignore_params/respect_robots/max_urls/user_agent/threads/delay_ms), `intent` (namerne noindex stranice),
`checks` (`id → {enabled, sev}`), `limits` (pragovi), `keywords` (ključne reči i pravila po stranicama — [13](13-kljucne-reci.md)), `pagespeed` (ručni izbor stranica). Šablon pravila: `.fxprofile`. Stariji projekti se dopunjuju
podrazumevanim vrednostima (`fluxio_project_merge`); mere koje tada nisu postojale prikazuju „pokrenite analizu ponovo“.

## Podešavanja (QSettings: „fluxIO systems“ / „TechnicalSEOChecker“ — na Windows-u registry)

| Grupa | Ključevi |
|---|---|
| Prozor i izgled | `geometry`, `ui/theme`, `ui/sidebar_collapsed`, `ui/workspace`, `ui/url_panel`, `ui/split2_main`, `ui/split2_right`, `ui/split2_top`, `details/follow`, `home/chart`, `tables/<tabela>/hidden` |
| Analiza | `threads`, `user_agent`, `last_project`, `projects/recent` (JSON) |
| Nalog i licenca | `accounts/remember`, `license/email`, `license/key`, `license/trial_start` |
| Aktivnost | `activity/items` (JSON, 40), `activity/seen` |
| Izveštaji | `report/type`, `report/author`, `report/custom_*`, `report/min_sev`, `report/max_rows`, `report/examples`, `report/brief`, `report/fields_open`, `report/q_*` |
| Ponuda | `offer/rate`, `offer/currency`, `offer/discount`, `offer/vat`, `offer/valid`, `offer/intro`, `offer/terms` |
| Slike | `images/mode`, `images/bg`, `images/icons` |
| Prozor napretka | `progress/auto` (otvori pri svakoj analizi) |
| Ostalo | `monitor/interval`, `monitor/threshold`, `monitor/notify`, `psi_key`, `psi/mode`, `psi/count`, `psi/strategy`, `psi/cats`, `psi/parallel`, `updates/auto`, `updates/last_seen`, `log_level`, `feedback/email` |

## Fajlovi u AppData (`%APPDATA%\fluxIO systems\TechnicalSEOChecker\`)

| Fajl | Sadržaj |
|---|---|
| `fluxio_accounts.json` | nalozi (vidi [08](08-nalozi-i-licence.md)) |
| `fluxio_monitor.sqlite` | istorija monitoringa (`checks`: ts, url, status, ttfb_ms, total_ms, kb, error) |
| `fluxio.log` (+ .1–.3) | log aplikacije (rotacija 2 MB × 3); i u Pomoć → Debug konzola |

Brisanje svih podešavanja (vraćanje na početno): obrisati gornji folder i registry ključ
`HKEY_CURRENT_USER\Software\fluxIO systems\TechnicalSEOChecker`.
