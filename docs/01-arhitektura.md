# 01 — Arhitektura

## Slojevi

```
GUI          main.py                 QApplication, tema, prijava (nalog), sklapanje prozora, meniji
             fluxio_shell.py         okvir: glavni meni levo, zaglavlje, strane po kategorijama, pretraga, obaveštenja
             fluxio_startbar.py      traka „Sajt / Niti / ▶ Pokreni analizu“ + URL liste (Analiza sajta i ostale strane analize)
             modules/fluxio_mod_*.py moduli (jezičci) — svaki ima svoj ui/modules/<key>.ui
             dialogs/fluxio_dlg_*.py dijalozi (nalog, licenca, projekat, slike, pomoć…)
             fluxio_widgets.py       grafikoni kontrolne table (QPainter)
             fluxio_icons.py         SVG ikonice u bojama teme
             fluxio_theme.py         svetla/tamna tema (QSS šablon + paleta)

Kontrola     fluxio_crawl_ctrl.py    start/stop analize, prijem rezultata, projekat (.fxseo), Excel izvoz
             fluxio_shared.py        globalno stanje `fx`, FluxioWorker (QThread), tabele (sortiranje, kolone, CSV), aktivnost

Logika       fluxio_core.py          preuzimanje i analiza stranica, provere servera (bez GUI-ja)
(bez GUI-ja) fluxio_report.py        SEO provere (FLUXIO_CHECKS), ocena, SEO izveštaj (HTML)
             fluxio_quality.py       kvalitet izrade (FLUXIO_Q_CHECKS), ocena, tehnički izveštaj (HTML)
             fluxio_design.py        dizajn i kod (framework-ci, boje, tipografija, kontrast)
             fluxio_findings.py      spojeni nalazi (SEO + kvalitet) po kategorijama i po stranici
             fluxio_offer.py         ponuda za klijenta (pravila, obračun, HTML)
             fluxio_summary.py       zbirni pregledi
             fluxio_images_dl.py     preuzimanje slika (backup)
             fluxio_project.py       model projekta (obim, namerno, provere, pragovi)
             fluxio_accounts.py      nalozi i uloge
             fluxio_license.py       licencni ključevi (offline, HMAC)
             fluxio_monitor.py       monitoring odziva (SQLite)
             fluxio_pagespeed.py     Google PageSpeed Insights API
             fluxio_render_js.py     Chromium render (QtWebEngine, opciono)
             fluxio_charts.py        grafikoni za izveštaje (QPainter → slike)
             fluxio_export.py        Excel (openpyxl)
             fluxio_config.py        verzija, URL-ovi, nivoi licenci, tajni ključ, podaci o firmi
```

Pravilo: fajlovi u sloju „Logika“ ne uvoze PyQt widgete (osim gde je navedeno) — mogu se koristiti i iz skripti/testova.

## Globalno stanje `fx` (fluxio_shared.py)

Jedan rečnik koji dele svi delovi:

| Ključ | Sadržaj |
|---|---|
| `win`, `header`, `savebar`, `settings` | glavni prozor, zaglavlje (u njemu je i akciona traka), `QSettings` |
| `pages`, `order` | rezultat analize po URL-u (vidi [03](03-analiza.md#model-podataka-stranice)) i redosled |
| `robots`, `site`, `vitals`, `skipped` | robots.txt po domenu, provere servera po domenu, Web Vitals redovi, preskočeni URL-ovi |
| `selected` | izabrana stranica (filtrira module) ili `None` = sve |
| `modules` | `key → {mod, w, dock}`; `dock` je `FluxioPane` (prikaz modula na njegovoj strani) |
| `project`, `project_path` | aktivni projekat i putanja `.fxseo` |
| `account` | prijavljeni nalog (vidi [08](08-nalozi-i-licence.md)) |
| `worker`, `vworker` | pozadinske niti (analiza / Web Vitals); `worker.stop = True` zaustavlja |
| `layout`, `startbar`, `side`, `shell` | delovi okvira (fluxio_shell / fluxio_startbar) |
| `findings_cache` | keš spojenih nalaza (fluxio_mod_findings) |
| `theme_hooks`, `activity_hooks`, `on_license`, `open_module` | povratni pozivi (tema, aktivnost, licenca, otvaranje modula) |

## Tok podataka

```
Traka „Pokreni analizu“  →  fluxio_crawl_ctrl.fluxio_start()
   → FluxioWorker (QThread) → fluxio_core.fluxio_crawl(urls, threads, …)
        1. sitemap .xml → lista URL-ova         2. obim projekta + limit licence
        3. robots.txt po domenu (on_item kind="robots")
        4. provere servera po domenu (on_item kind="site")  — TLS, HTTP/2, http→https, www, 404…
        5. fluxio_analyze_page() paralelno → on_item(page)
   → fx["pages"][url] = page; moduli označeni „dirty“
   → fluxio_on_done(): fluxio_postprocess (duplikati, inlinkovi), osvežavanje
Prikaz: fluxio_refresh() crta samo VIDLJIVE module (fluxio_render); ostali se iscrtaju kada se prikažu.
Ocene/nalazi se računaju iz fx["pages"] + fx["site"] + projekta, pa promena podešavanja projekta odmah preračunava sve.
```

## Konvencije

- Svi identifikatori aplikacije počinju sa `fluxio_` / `Fluxio` / `FLUXIO_`.
- Moduli: `KEY`, `TITLE`, `AREA`, `fluxio_setup(w)`, opciono `fluxio_render(w)`, `DETAILS = False` (bez „Detalji reda“).
- Tekst interfejsa je na srpskom (latinica); `objectName` widgeta se ne menjaju jer ih kod koristi po imenu.
- Boje u QSS-u su `@nazivi` iz `FLUXIO_THEMES` (nikad direktno hex u šablonu).
