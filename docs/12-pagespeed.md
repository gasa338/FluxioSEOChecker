# 12 — PageSpeed (Google Lighthouse): kontrolna tabla i izveštaji

Fajlovi: `fluxio_pagespeed.py` (API, obrada odgovora, izbor stranica), `modules/fluxio_mod_pagespeed.py` (kontrolna
tabla), `fluxio_psi_report.py` (odeljci izveštaja i stavke ponude). Rezultati: `fx["vitals"]` (čuvaju se u `.fxseo`).

## Zašto posebno, a ne u osnovnoj analizi

Jedan test traje 15–60 s i izvršava ga Google (učitava stranicu sa svim resursima). Za sajt od 500 stranica to bi bili
sati, a nema potrebe: stranice istog šablona daju skoro isti rezultat. Zato se PageSpeed pokreće **naknadno**, sa
kontrolne table, i to samo za izabrane stranice. Osnovna analiza ostaje brza i ne čeka Google.

## API ključ (obavezan)

Bez ključa Google sada vraća 429 („Queries per day“ = 0). Ključ je besplatan, 25.000 testova dnevno:

1. Google Cloud Console → napravite projekat.
2. APIs & Services → Library → **PageSpeed Insights API** → Enable.
3. Credentials → Create credentials → **API key** (preporuka: ograničiti ga na PageSpeed Insights API).
4. Nalepite ključ u polje „API ključ“ na kontrolnoj tabli (čuva se kao `psi_key`).

### Uputstvo u aplikaciji (tekst + video)

- Kontrolna tabla → **Uputstvo** (i poruka „potreban je ključ“) otvara `dialogs/fluxio_dlg_guide.py`: jezičci
  **Korak po korak** i **Video**. Isti tekst je i u Dokumentaciji (zaglavlje) → „PageSpeed (Google Lighthouse) i API ključ“.
- **Tekst** se menja na jednom mestu: `dialogs/fluxio_help_content.py` → `FLUXIO_PSI_KEY_GUIDE`.
- **Video** (`fluxio_config.py` → `FLUXIO_GUIDE_VIDEOS["psi_key"]`):
  - `file` — lokalni MP4 (H.264 + AAC), podrazumevano `ui/video/pagespeed-api-kljuc.mp4`; pušta se u aplikaciji
    (QtMultimedia: ▶/❚❚, pozicija, zvuk, „Spoljni plejer“), radi bez interneta i ide u .exe;
  - `url` — npr. YouTube link, otvara se u pregledaču (koristi se ako lokalnog fajla nema);
  - ništa → „Video uputstvo uskoro“. Scenario za snimanje: `ui/video/README.md`.
- Novo uputstvo: dodati unos u `FLUXIO_GUIDES` (`dialogs/fluxio_dlg_guide.py`) i u `FLUXIO_GUIDE_VIDEOS`.
- **Proveri ključ** (`fluxio_psi_check_key`): zahtev sa namerno neispravnim URL-om — Google za 1–2 s kaže da li je ključ
  ispravan, da li je API uključen i da li ključ sme da se koristi za PageSpeed; ne troši pravi test. Iste razumljive
  poruke dobijaju i pravi testovi (`fluxio_key_error`).

## Kontrolna tabla (Brzina i monitoring → PageSpeed)

| Podešavanje | Vrednosti | Ključ |
|---|---|---|
| Stranice | **Najvažnije (automatski)** · Ručni izbor · Prvih N po redu analize | `psi/mode` |
| Broj | 1–500 (podrazumevano 10) | `psi/count` |
| Uređaj | Mobilni · Desktop · Mobilni i desktop | `psi/strategy` |
| Kategorije | Performanse (uvek), Pristupačnost, Najbolje prakse, SEO | `psi/cats` |
| Paralelno | 1–4 (podrazumevano 2) | `psi/parallel` |

- **Najvažnije** (`fluxio_psi_pick`): početna, pa po jedna najpovezanija stranica iz svake sekcije sajta (`/blog`,
  `/proizvodi`…, obično isti šablon), pa ostale po broju internih linkova. Samo HTML 200, indeksabilne prvo.
- Lista desno: kandidati iz osnovne analize (bez nje URL-ovi iz liste za analizu). Ručno označavanje automatski
  prebacuje na „Ručni izbor“; izbor se čuva u projektu (`project["pagespeed"]["urls"]`).
- Procena trajanja ≈ testova × 30 s / paralelno. Dok traje, ostatak aplikacije radi normalno (posebna nit, `fx["vworker"]`).
- KPI kartice: performanse mobilni/desktop, pristupačnost, najbolje prakse, SEO, Core Web Vitals (stvarni korisnici).
- Jezičci: **Rezultati po stranicama** (izbor reda → detalji: ocene, metrike, preporuke, neispunjene provere, LCP
  element, snimak ekrana), **Najveće uštede** (spojeno preko svih stranica), **Neispunjene provere**.
- Tabela **Web Vitals** (isti podaci kao kolone, CSV) ostaje kao drugi jezičak.

## Šta se čuva po testu (`fluxio_psi_parse`)

Vidljive kolone: Performanse, Pristupačnost, Najbolje prakse, SEO (Lighthouse), CWV ocena, LCP/CLS/TBT/FCP/Speed Index
(lab), LCP/CLS/INP/FID (field, CrUX), Field izvor, Status. Skrivena polja: `_metrics`, `_field`, `_opps` (preporuke:
id, naslov, opis, ušteda ms/KB, do 5 pogođenih resursa), `_fails` (neispunjene provere po kategoriji), `_lcp_el`,
`_shot` (JPEG snimak ekrana), `_lh` (verzija Lighthouse-a), `_tested`.

- Preporuke: klasične „opportunity“ provere i novi Lighthouse 12+ „insights“ (`render-blocking-insight`,
  `image-delivery-insight`…). Ušteda se uzima iz `overallSavingsMs/Bytes`, `metricSavings`, `wastedBytes` stavki ili `debugData`.
- Naslovi su na srpskom (`locale=sr-Latn`).
- **CWV ocena**: Prolazi = LCP, CLS i INP stvarnih korisnika u zoni „dobro“; Nema podataka = premalo poseta za CrUX.
- Greške su čitljive (kvota, Google nije mogao da učita stranicu…). Na 429/5xx do 2 ponovna pokušaja (10 s, 30 s),
  osim kada je dnevna kvota potrošena.

## U dokumentima (`fluxio_psi_report.py`)

`fluxio_psi_summary(vitals)` spaja testove sajta: proseci po uređaju, CWV, medijane metrika, preporuke spojene preko
stranica (najveća ušteda, broj stranica, uređaji), neispunjene provere. `fluxio_report.fluxio_psi_for(vitals, pages)`
bira testove za domen izveštaja.

| Dokument | Šta dobija |
|---|---|
| **Kompletan / Prilagođeni izveštaj** (generalni pregled) | rečenica u Rezimeu + odeljak „Google PageSpeed (Lighthouse) i Core Web Vitals“ (sekcija `vitals`, uključena podrazumevano): ocene po uređaju, ključne metrike, 8 najvećih ušteda, 10 najslabijih stranica |
| **Tehnički izveštaj izrade** (tehnička specifikacija) | opcija „Google PageSpeed / Lighthouse“: sve gore + stvarni korisnici (CrUX), pragovi, sve preporuke sa opisom i pogođenim resursima, svi testovi, neispunjene provere pristupačnosti/praksi/SEO, metodologija (verzija Lighthouse-a, datum) |
| **Ponuda** | u „1. Šta smo primetili“: „Brzina po Google PageSpeed-u“ jezikom vlasnika sajta; preporuke postaju stavke (`FLUXIO_PSI_TASKS`) |

### Stavke ponude iz PageSpeed-a

- Preporuke se grupišu u poslove (`FLUXIO_PSI_TASKS`: render-blocking, slike, JavaScript, CSS, keširanje, server,
  fontovi, LCP, CLS, DOM); sati = osnova + po stranici (do max). „Mora“ samo ako je ušteda ≥ 300 ms.
- Neispunjene provere pristupačnosti / najboljih praksi / SEO → po jedna stavka (neuključena podrazumevano).
- Sa PageSpeed stavkama se ne nudi opšta „Optimizacija Core Web Vitals“ (`pagespeed_poor`).
- **Bez duplog naplaćivanja** (`FLUXIO_PSI_COVERS`): kada PageSpeed stavka pokriva isti posao kao stavka iz osnovne
  analize (npr. slike → `img_format`, `img_critical`, `img_heavy`; server → `slow_server`, `no_compression`), stara
  stavka se izbacuje, a njen nalaz se dopisuje u osnov PageSpeed stavke (kritičan nalaz podiže prioritet na „Mora“).

## Napomene

- Testovi postoje i za stranice van osnovne analize (isti domen) — ulaze u izveštaje tog domena.
- Laboratorijski rezultat varira ±5–10 poena između merenja; za poređenje pre/posle koristite iste stranice i uređaj.
- Google pri testu učitava sajt: za mali/deljeni hosting ostavite Paralelno 1–2.
