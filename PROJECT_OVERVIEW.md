# fluxIO Technical SEO Checker — pregled projekta

> **Detaljna dokumentacija po delovima aplikacije: [docs/README.md](docs/README.md)** (arhitektura, interfejs, analiza, ocene, dizajn i kod, izveštaji, slike, nalozi i licence, podaci, razvoj).

> Verzija **1.3.0** (build 2026-11-29) · Python 3 + PyQt6 · ~7.100 linija Python koda
> Uputstvo za pokretanje, pakovanje i istoriju verzija: [README.md](README.md)

## 1. Šta je ovo

Desktop aplikacija za Windows za **tehničku SEO analizu sajtova** bilo koje platforme (WordPress, WooCommerce,
Shopify, Joomla, Drupal, custom, SPA…), po uzoru na Screaming Frog SEO Spider. Pored same analize, alat je i
**prodajni alat agencije fluxIO systems**: pravi izveštaj za klijenta, računa ocenu sajta i generiše **ponudu**
(stavke, sati, cena, PDV) za ispravku pronađenih problema.

Glavne mogućnosti:

- Analiza liste URL-ova ili sitemap-a (višenitno): HEAD/BODY, meta tagovi, naslovi, paragrafi, linkovi,
  slike (uključujući CSS pozadinske), asseti (CSS/JS/fontovi), robots.txt, sitemap, Schema.org (JSON-LD), TTFB,
  prepoznavanje platforme.
- **Kvalitet izrade sajta** (`fluxio_quality.py`, modul *Kvalitet izrade*): 63 provere u oblastima bezbednost, server i HTTPS, performanse, pristupačnost (WCAG 2.1 AA), kvalitet koda, mobilni prikaz + tehnički SEO; svaka sa nalazom, preporukom i standardom (WCAG, Lighthouse, OWASP, W3C, RFC). Izveštaj *Tehnički izveštaj izrade sajta* (HTML/PDF) i list u Excel izvozu.
- **Ocena sajta** sa obrazloženjem — registar od 44 provere (`FLUXIO_CHECKS`) sa stabilnim ID-jevima.
- **Izveštaji**: kompletan, prilagođeni (izbor sekcija), i **ponuda za klijenta** — HTML i PDF.
- **Zbirni pregledi** celog sajta, **grafikoni** i stablo URL-ova.
- **Core Web Vitals** preko Google PageSpeed Insights API-ja.
- **JS renderovanje** u Chromium-u (opciono, QtWebEngine): JS konzola, DOMContentLoaded/Load.
- **Monitoring odziva** sa SQLite istorijom, pragovima i obaveštenjima.
- **Projekti** (`.fxseo`) sa pravilima: obim analize, namerno isključene stranice, uključene provere i pragovi;
  šabloni pravila (`.fxprofile`).
- **Excel izvoz** (svaki tab = poseban list) i CSV izvoz tabela.
- **Offline licenciranje** sa nivoima Besplatna / Pro probni (14 dana) / Pro / Agency.
- **Sve tabele** se sortiraju klikom na zaglavlje (rastuće / opadajuće / bez) i imaju izbor kolona (desni klik na zaglavlje ili dugme „Kolone“).
- **Jednostavan fiksan raspored**: levo stalni glavni meni sa logom (Kontrolna tabla → kategorije projekta → Novi projekat → Podešavanja, Podrška, Nalog → Nadogradnja); skuplja se na ikonice i skroluje. Gore zaglavlje (☰ svi meniji, pretraga Ctrl+K, akciona traka, Dokumentacija, Zajednica, obaveštenja, tema, nalog). Sadržaj desno: izabrana kategorija = jedna strana sa jezičcima modula, levo Ulaz + URL-ovi kada su potrebni, dole Detalji reda kod tabela. Nema pokretnih/plutajućih panela. Uvek se otvara Kontrolna tabla (predstavljanje firme + „Započnite“; posle analize rezultati).
- **Svetla i tamna tema** — prema sistemu ili ručno (Prikaz → Tema, dugme ☀/☾ u zaglavlju).

## 2. Tehnologije

| Paket | Namena |
|---|---|
| `PyQt6` | GUI, moduli, `.ui` fajlovi iz Qt Designer-a, PDF (QTextDocument), grafikoni (QPainter) |
| `requests` | HTTP preuzimanje stranica, asseta, robots.txt, sitemap-a, PageSpeed API |
| `beautifulsoup4` + `lxml` | parsiranje HTML-a |
| `openpyxl` | Excel izvoz |
| `Pillow` | dimenzije i format slika |
| `PyQt6-WebEngine` *(opciono)* | JS renderovanje u Chromium-u |
| `sqlite3`, `gzip`, `json`, `hmac` (stdlib) | monitoring istorija, format projekta, licence |

## 3. Arhitektura

Aplikacija je podeljena na tri sloja:

```
┌──────────────────────────────────────────────────────────────────────┐
│ GUI                                                                  │
│  main.py + fluxio_shell.py ── prozor, glavni meni, strane            │
│  modules/fluxio_mod_*.py ── 23 modula (svaki + svoj ui/*.ui)         │
│  dialogs/fluxio_dlg_*.py ── dijalozi (licenca, pomoć, projekat…)     │
├──────────────────────────────────────────────────────────────────────┤
│ Kontrola i zajedničko stanje                                         │
│  fluxio_crawl_ctrl.py ── start/stop, prijem rezultata, projekat      │
│  fluxio_shared.py ── globalni rečnik `fx`, FluxioWorker (QThread),   │
│                      tabele, filteri, osvežavanje modula             │
├──────────────────────────────────────────────────────────────────────┤
│ Logika bez GUI-ja                                                    │
│  fluxio_core.py (analiza) · fluxio_report.py (ocena, izveštaj)       │
│  fluxio_offer.py · fluxio_summary.py · fluxio_project.py             │
│  fluxio_monitor.py · fluxio_pagespeed.py · fluxio_license.py         │
│  fluxio_export.py · fluxio_charts.py · fluxio_render_js.py*          │
└──────────────────────────────────────────────────────────────────────┘
  * render_js koristi QtWebEngine i radi u GUI niti
```

### Zajedničko stanje — `fx` (fluxio_shared.py)

Jedan globalni rečnik koji dele svi delovi aplikacije:

| Ključ | Sadržaj |
|---|---|
| `win`, `header`, `savebar`, `settings` | glavni prozor, gornja traka, `QSettings` |
| `pages`, `order` | rezultati analize po URL-u i redosled |
| `robots`, `vitals`, `skipped` | robots.txt po domenu, Web Vitals, preskočeni URL-ovi |
| `selected` | trenutno izabrani URL |
| `modules` | `KEY → {mod, w, dock}` za svaki modul (`dock` = FluxioPane: prikaz modula na njegovoj strani) |
| `dirty`, `timer` | koji moduli treba da se osveže (lenjo osvežavanje) |
| `worker`, `vworker` | pozadinske niti (analiza, vitals) |
| `project`, `project_path` | aktivni projekat i putanja `.fxseo` fajla |

### Tok analize

```
Unos (modul Input / sitemap / fajl)
  → fluxio_crawl_ctrl.fluxio_start()
  → FluxioWorker (QThread) → fluxio_core.fluxio_crawl()
       1. sitemap .xml → proširenje u listu URL-ova
       2. filtriranje po obimu projekta + limit licence
       3. robots.txt za svaki domen
       4. fluxio_analyze_page() paralelno (N niti) — HEAD, BODY, slike, asseti, schema, DOM
       5. fluxio_postprocess() — duplikati, međusobne veze
  → signali fluxio_item / fluxio_progress / fluxio_done
  → fx["pages"] se puni, moduli označeni kao "dirty"
  → fluxio_refresh() osvežava samo VIDLJIVE module (fluxio_render)
```

Ocena i izveštaji se računaju iz `fx["pages"]` + pravila projekta (`fluxio_report.fluxio_site_issues()` →
`fluxio_scores()`), pa promena podešavanja projekta odmah preračunava ocenu bez nove analize.

## 4. Struktura foldera

```
main.py                 ulazna tačka: QApplication, stil, logovanje, prozor, meniji, raspored
run.bat                 Windows pokretanje (pravi .venv i instalira pakete pri prvom startu)
requirements.txt
fluxio_config.py        verzija, URL-ovi, tajni ključ licence, nivoi (FLUXIO_TIERS), cene, podaci o firmi
fluxio_core.py          jezgro analize (najveći fajl, ~1.500 linija)
fluxio_shared.py        stanje `fx`, worker nit, tabele/filteri/CSV, osvežavanje modula
fluxio_crawl_ctrl.py    start/stop, projekti (.fxseo = gzip JSON), Excel izvoz
fluxio_project.py       model projekta: obim, namerno, provere, pragovi, šabloni .fxprofile
fluxio_report.py        FLUXIO_CHECKS, problemi, ocena, HTML izveštaj
fluxio_quality.py       kvalitet izrade: registar provera FLUXIO_Q_CHECKS, ocene po oblastima, tehnički izveštaj (HTML)
fluxio_design.py        dizajn i kod: framework-ci, page builder-i, JS, boje, tipografija, HTML vs. tekst, CSS, kontrast (JS render)
fluxio_findings.py      nalazi: SEO + kvalitet izrade u jednoj listi po kategorijama, indeks po stranici, HTML analize stranice
fluxio_startbar.py      traka „Sajt / ▶ Pokreni analizu“ + URL-ovi za analizu (redosled, izmena) i obrađene stranice
fluxio_accounts.py      nalozi (PBKDF2 lozinke, uloge admin/user/developer), licenca vezana za nalog, polja za web sinhronizaciju
fluxio_images_dl.py     preuzimanje slika (backup): po stranicama u foldere ili u jedan folder, izabrane, slike.csv
fluxio_offer.py         ponuda: problem → stavka (prioritet, paket, sati), obračun, HTML
fluxio_summary.py       zbirni pregledi (slike, asseti, odziv, linkovi, problemi, JS konzola)
fluxio_monitor.py       monitoring odziva, SQLite istorija
fluxio_pagespeed.py     Google PageSpeed Insights API
fluxio_render_js.py     JS render u Chromium-u
fluxio_charts.py        grafikoni (QPainter, bez dodatnih biblioteka)
fluxio_shell.py         okvir prozora: glavni meni, strane po kategorijama (FLUXIO_WORKSPACES), zaglavlje, pretraga, obaveštenja, nalog
fluxio_icons.py         linijske SVG ikonice u bojama teme, avatar, ikonice sa podlogom
fluxio_widgets.py       grafikoni kontrolne table (mini stubići, površinska kriva) i kartice
fluxio_theme.py         teme: palete svetla/tamna, praćenje sistemske teme, boje statusa (FLUXIO_COLORS)
fluxio_export.py        Excel izvoz
fluxio_license.py       offline licenca (HMAC-SHA256)
modules/                moduli — registar u modules/__init__.py (FLUXIO_MODULES)
dialogs/                dijalozi + fluxio_help_content.py (tekst uputstva i FAQ)
ui/                     Qt Designer fajlovi (.ui) + fluxio_style.qss (ŠABLON sa @bojama) + icons/
tools/fluxio_keygen.py  generator licencnih ključeva (NE ide kupcima)
fluxio-zbirno-images.csv  primer izvoza zbirnog pregleda slika
```

## 5. Dock moduli

Svaki modul je par `modules/fluxio_mod_<key>.py` + `ui/modules/<key>.ui` i definiše `KEY`, `TITLE`, `AREA`,
`fluxio_setup(w)` i opciono `fluxio_render(w)` (poziva se samo kad je modul vidljiv) i `HIDDEN`.

| Oblast | Modul | Namena |
|---|---|---|
| **Levo** | `input` | unos URL-ova, učitavanje fajla/sitemap-a |
| | `urls` | lista analiziranih stranica sa statusom i filterom |
| **Desno (tabovi)** | `home` | početna: firma, usluge, brza analiza, nedavni projekti, licenca |
| | `overview` | ocena sajta, lista problema, „Kako je izračunato?“ |
| | `findings` | Svi nalazi (centar Analize sajta): lista → pogođene stranice → analiza stranice |
| | `findpanel` | panel Nalazi po kategorijama (desno na Analizi sajta) sa objašnjenjem |
| | `quality` | kvalitet izrade: ocene po oblastima, provere sa nalazom, preporukom i standardom |
| | `design` | dizajn i kod po stranici i zbirno (paleta, tipografija, framework-ci, kod/tekst, CSS) |
| | `summary` | zbirni pregledi celog sajta + JS konzola |
| | `sitemap` | stablo sitemap-a, slanje grana u analizu |
| | `meta`, `all_meta` | meta podaci izabrane stranice / svih stranica |
| | `structure` | DOM i outline stranice |
| | `headings`, `paragraphs` | naslovi H1–H6, paragrafi |
| | `links`, `images`, `assets` | linkovi, slike (sa pregledom), CSS/JS/fontovi |
| | `robots`, `schema` | robots.txt pravila po botovima, Schema.org |
| | `vitals` | Core Web Vitals (PageSpeed) |
| | `monitor` | monitoring odziva |
| | `charts` | grafikoni i stablo URL-ova, PNG izvoz |
| | `report` | kompletan / prilagođeni izveštaj i ponuda, HTML/PDF |
| **Dole** | `details` | ceo sadržaj izabranog reda tabele |
| | `debug` | log konzola i sistemske informacije (skriven) |

Veličine panela (Ulaz/URL-ovi, Detalji reda) i širina prozora čuvaju se automatski u `QSettings`. Novi modul se prikazuje
kada se upiše u kategoriju u `FLUXIO_WORKSPACES` (`fluxio_shell.py`).

## 6. Podaci i fajlovi

| Šta | Gde / format |
|---|---|
| Projekat (rezultati + pravila + provere servera `site`) | `*.fxseo` — gzip JSON |
| Šablon pravila projekta | `*.fxprofile` |
| Podešavanja, raspored, licenca, tema (`ui/theme`), skrivene kolone (`tables/<tabela>/hidden`) | `QSettings("fluxIO systems", "TechnicalSEOChecker")` (Windows registry) |
| Monitoring istorija | `AppData/.../fluxIO systems/TechnicalSEOChecker/fluxio_monitor.sqlite` |
| Log | `fluxio.log` (rotacija 2 MB × 3) u log folderu aplikacije |
| Izvozi | Excel (.xlsx), CSV, HTML, PDF, PNG |

## 7. Licenciranje

- Ključ: `FXSEO-<N><YYMMDD>-XXXXX-XXXXX-XXXXX-XXXXX` — `N` = nivo (`P` Pro, `A` Agency), `YYMMDD` = datum isteka.
- Potpis = `HMAC-SHA256(FLUXIO_LICENSE_SECRET, "email|N|YYMMDD")`, provera je potpuno offline.
- Bez ključa: 14 dana Pro probni period, zatim Besplatna verzija.
- Sve granice (broj projekata, URL-ova, monitoring, JS stranice, ponuda, white-label…) su u `FLUXIO_TIERS`;
  aplikacija ih čita preko `fluxio_license.fluxio_feature()`.
- Generisanje: `python tools/fluxio_keygen.py email@kupca.rs pro 365`

## 7a. Nalozi

- Pri pokretanju: prvi nalog (administrator) → zapamćena prijava → prijava. Nalozi su u `<AppData>/fluxio_accounts.json`.
- Uloge: **admin** (upravlja nalozima), **user**, **developer** (pun pristup + Generator licenci) — developer samo uz ključ nivoa `D`:
  `python tools/fluxio_keygen.py email developer 3650`.
- Licenca je vezana za nalog (`license_key`, `license_email`); svaki nalog ima `server_id` i `sync` za buduću web prijavu
  (`FLUXIO_ACCOUNT_API_URL` u `fluxio_config.py`).

## 8. Proširivanje — gde šta menjati

| Želim da… | Fajl |
|---|---|
| dodam novi modul | `ui/modules/x.ui` + `modules/fluxio_mod_x.py` + `modules/__init__.py` + kategorija u `FLUXIO_WORKSPACES` (`fluxio_shell.py`) |
| dodam/izmenim SEO proveru i njen odbitak | `FLUXIO_CHECKS` u `fluxio_report.py` (+ logika u `fluxio_core.py`) |
| promenim satnice/procene u ponudi | `FLUXIO_OFFER_RULES` u `fluxio_offer.py` |
| promenim nivoe licence ili cene | `FLUXIO_TIERS`, `FLUXIO_PRICES` u `fluxio_config.py` |
| promenim tekstove početne strane | `FLUXIO_COMPANY_INFO` u `fluxio_config.py` |
| izmenim menije | `ui/fluxio_main.ui` (povezivanje u `main.py → fluxio_connect_menus`) |
| izmenim izgled | `ui/fluxio_style.qss` (koristi `@naziv` boje) i property-ji `fxVariant`, `fxSize`, `fxCard`, `fxRole` |
| dodam/izmenim proveru kvaliteta izrade | `FLUXIO_Q_CHECKS` u `fluxio_quality.py` (sirove mere: `fluxio_quality_facts` / `fluxio_site_probe` u `fluxio_core.py`) |
| dodam prepoznavanje framework-a / builder-a / alata | `FLUXIO_CSS_FW`, `FLUXIO_BUILDERS`, `FLUXIO_JS_FW`… u `fluxio_design.py` |
| promenim kategorije bočnog menija (koji moduli se vide zajedno) | `FLUXIO_WORKSPACES` u `fluxio_shell.py` |
| promenim boje svetle/tamne teme | `FLUXIO_THEMES` u `fluxio_theme.py` |
| dodam tabelu sa sortiranjem i izborom kolona | `fluxio_table_bind()` ili `fluxio_table_enhance()` u `fluxio_shared.py`; ćelije kao `FluxioItem` |
| izmenim uputstvo / FAQ | `dialogs/fluxio_help_content.py` |

## 9. Pre distribucije

- [ ] Zameniti sve `# TODO` vrednosti u `fluxio_config.py` (sajt, e-mail, URL ažuriranja, telefon, grad).
- [ ] **Promeniti `FLUXIO_LICENSE_SECRET`** i čuvati ga van javnog repozitorijuma.
- [ ] Ne pakovati folder `tools/`.
- [ ] Postaviti JSON za ažuriranja na `FLUXIO_UPDATE_URL`: `{"version", "url", "notes"}`.
- [ ] Build: `pyinstaller --noconsole --name "fluxIO SEO Checker" --add-data "ui;ui" main.py`

## 10. Napomene i poznata ograničenja

- Offline licenca se može zaobići — za jaču zaštitu planirana je online aktivacija.
- JS renderovanje zahteva `PyQt6-WebEngine` (~100 MB) i radi stranicu po stranicu u GUI niti.
- Projekat nema automatske testove niti git repozitorijum.
