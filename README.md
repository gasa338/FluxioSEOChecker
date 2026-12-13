# fluxIO systems — Technical SEO Checker v1.3

Desktop aplikacija (PyQt6) za tehničku SEO analizu sajtova **bilo koje platforme**, po uzoru na Screaming Frog SEO Spider.

## Pokretanje (Windows)
Dupli klik na `run.bat` (prvi put pravi `.venv` i instalira pakete) ili:
```
pip install -r requirements.txt
python main.py
```

## Pre distribucije — `fluxio_config.py`
Promenite sve linije označene sa `# TODO`: sajt, e-mail podrške, URL za ažuriranja, **tajni ključ licence**.
Ključ za kupca: `python tools/fluxio_keygen.py kupac@firma.rs` (folder `tools/` NE ide kupcima).

## Struktura
```
main.py                  glavni prozor, meniji, dock raspored (čuva se automatski)
fluxio_config.py         verzija, linkovi, licenca — jedno mesto za podešavanja
fluxio_core.py           analiza: HEAD/BODY, slike i POZADINSKE slike, asseti, robots, sitemap, schema, platforma
fluxio_shared.py         zajedničko stanje (fx) + tabele, filteri, desni klik, CSV
fluxio_crawl_ctrl.py     start/stop analize, projekat (.fxseo), Excel izvoz
fluxio_report.py         ocena sajta, lista problema, izveštaj (kompletan / prilagođeni — sekcije i opcije)
fluxio_offer.py          PONUDA: pravila problem → stavka (prioritet, paket, sati), obračun, HTML
fluxio_summary.py        zbirni pregledi celog sajta (slike, asseti, odziv, linkovi, problemi, JS konzola)
fluxio_monitor.py        monitoring odziva — provere i SQLite istorija
fluxio_render_js.py      JS render u Chromium-u (QtWebEngine): konzola, DOMContentLoaded/Load
fluxio_charts.py         grafikoni (QPainter, bez dodatnih biblioteka)
fluxio_license.py        offline licenca (e-mail + ključ)
fluxio_export.py         Excel · fluxio_pagespeed.py — PageSpeed API
modules/                 SVAKI DOCK MODUL U SVOM FAJLU  (fluxio_mod_*.py)
dialogs/                 Licenca, Pomoć/FAQ (+ fluxio_help_content.py), Povratna info, Ažuriranja, O programu
ui/fluxio_main.ui        glavni prozor + SVI MENIJI (Qt Designer)
ui/fluxio_header.ui      gornja traka · ui/fluxio_savebar.ui — donja traka
ui/modules/*.ui          izgled svakog modula · ui/dialogs/*.ui — izgled dijaloga
ui/fluxio_style.qss      stil (Fluxio admin.css)
```

## Dodavanje novog modula
1. `ui/modules/novi.ui` (QWidget) u Qt Designer-u
2. `modules/fluxio_mod_novi.py` sa `KEY = "novi"`, `TITLE`, `AREA` (`left` / `right` / `bottom`),
   `fluxio_setup(w)` i opciono `fluxio_render(w)` (poziva se samo kad je modul vidljiv) i `HIDDEN = True`
3. Dodati ga u `modules/__init__.py` i povećati `FLUXIO_LAYOUT_VERSION` u `fluxio_config.py`

## Qt Designer pravila
- Ne menjajte `objectName` widgeta i akcija (`actReport`, `btnAnalyze`, `table`, `txtFilter`…) — kod ih koristi po imenu.
- Meniji se menjaju u `ui/fluxio_main.ui` (tekst, redosled, prečice). Podmeni „Moduli“ puni kod.
- Stil: `fxVariant` = `accent` / `ghost` / `darkghost`, `fxSize` = `sm`, `fxCard = true`,
  `fxRole` = `eyebrow` / `cardTitle` / `panelTitle` / `muted` / `fieldLabel` / `pill` / `modbar` / `panel`.

## Pakovanje u .exe
```
pyinstaller --noconsole --name "fluxIO SEO Checker" --add-data "ui;ui" main.py
```

## Novo u 1.2
- **Detalji reda** (donji modul), **Prelomi tekst** iznad svake tabele i dupli klik na ćeliju — ceo tekst bez „…“.
- **Zbirni pregled**: problemi, sve slike, svi asseti, vreme odziva, svi linkovi, JS konzola.
- **TTFB** (vreme do prvog bajta) u analizi + modul **Monitoring odziva** (interval, prag, istorija, grafikon, obaveštenja).
- **Prilagođeni izveštaj** (izbor sekcija, prioriteta, dužine) i **Ponuda za klijenta** (Mora / Treba / Može, sati, cena, PDV).
- Ponuda: satnice i procene sati po vrsti problema menjate u `FLUXIO_OFFER_RULES` u `fluxio_offer.py`.

## Novo u 1.3
- **Početna** strana: firma, usluge, brza analiza, nedavni projekti, licenca. Tekstovi: `FLUXIO_COMPANY_INFO` u `fluxio_config.py`.
- **Projekti sa pravilima** (`fluxio_project.py`, Fajl → Podešavanja projekta): obim analize, namerno isključene stranice,
  uključene/isključene provere i njihov prioritet, pragovi; šabloni `.fxprofile`.
- **Ocena sa obrazloženjem**: registar provera `FLUXIO_CHECKS` (stabilni ID-jevi) u `fluxio_report.py`, kolona „Odbitak“,
  dugme „Kako je izračunato?“ i sekcija u izveštaju.
- **Licence**: Besplatna / Pro probni (14 dana) / Pro / Agency — sve granice u `FLUXIO_TIERS`, cene u `FLUXIO_PRICES`.
  Ključ: `python tools/fluxio_keygen.py email@kupca.rs pro 365` (ili `agency 730`).
