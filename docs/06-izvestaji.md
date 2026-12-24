# 06 — Izveštaji, ponuda i izvoz

Meni levo → **Izveštaji i ponude** (`modules/fluxio_mod_report.py`). Vrste (`FLUXIO_TYPES`):

| Vrsta | Generiše | Opcije |
|---|---|---|
| Kompletan izveštaj (`full`) | `fluxio_report.fluxio_report_html` | sve sekcije |
| Prilagođeni (`custom`) | isto, sa `opts` | sekcije (`FLUXIO_REPORT_SECTIONS`), min. prioritet, broj redova, primeri, kratko |
| Ponuda (`offer`) | `fluxio_offer.fluxio_offer_html` | stavke Mora/Treba/Može, satnica, valuta, popust, PDV, rok, uvod, uslovi |
| Tehnički izveštaj izrade (`quality`) | `fluxio_quality.fluxio_quality_html` | ispunjene provere, primeri, dizajn i kod, ručna provera, metodologija |

- **HTML**: slike (grafikoni, ocena) kao `data:` URI. **PDF**: isti HTML kroz `QTextDocument` + `QPdfWriter` (A4, 14 mm).
  HTML je pisan tabelama da bi isto izgledao u pregledaču i u PDF-u.
- „Podaci za dokument ▾“: klijent, pripremio, napomena (sklopivo).
- **White-label**: u nivoima bez `white_label` na kraj ide poziv na saradnju (`fluxio_cta_html`, tekst u `FLUXIO_COMPANY_INFO["cta"]`).

## Ponuda (fluxio_offer.py)

`FLUXIO_OFFER_RULES`: `(ID SEO provere, prioritet, paket, stavka, sati osnova, sati po stranici, max stranica)` →
sati = osnova + po_stranici × min(pogođenih, max), zaokruženo na pola sata. Problemi bez pravila → 1 h po stavci.
`FLUXIO_OFFER_EXTRA` = stalne stavke (npr. izveštaj posle radova). Satnica i ostalo se pamte u `offer/*`.

## Excel (Fajl → Izvezi u Excel)

`fluxio_crawl_ctrl.fluxio_export_excel_all` → `fluxio_export.fluxio_export_excel(path, [(naziv lista, kolone, redovi)])`:
svi listovi modula (`FLUXIO_SHEETS`), zbirni pregledi, robots preporuke, **Kvalitet izrade** (sa zašto/rešenje/primeri)
i **Dizajn i kod**. Svaki list: stilizovano zaglavlje, zamrznut red, autofilter. Izveštaji → „Lista problema (Excel)“.

## CSV

Svaka tabela: dugme CSV ili desni klik → izvoz **vidljivih kolona u redosledu na ekranu** (`;`, UTF-8 sa BOM — otvara se u Excelu).

## Google PageSpeed u dokumentima

Ako je na kontrolnoj tabli **PageSpeed** pokrenut test, rezultati ulaze u generalni pregled (sekcija `vitals`), tehničku specifikaciju (opcija „Google PageSpeed / Lighthouse“) i ponudu („Šta smo primetili“ + stavke iz Google preporuka, bez duplog naplaćivanja). Detalji: [12 — PageSpeed](12-pagespeed.md).

## Ključne reči i stabilnost servera

- Sekcija `keywords` („Ključne reči i sadržaj (Pro)“) — samo uz licencu sa `keywords` i podešene reči ([13](13-kljucne-reci.md)).
- Sekcija `server` („Stabilnost servera tokom analize“) — ako je server tokom analize javljao opterećenje ili sporo
  odgovarao, klijent to vidi sa objašnjenjem; nalazi `server_overload` / `server_strain` ulaze u ocenu i ponudu.
