# 03 — Analiza (jezgro, fluxio_core.py)

## Crawl

`fluxio_crawl(urls, threads, on_item, on_progress, stop, log, user_agent, limit, project)`:

1. URL-ovi koji se završavaju na `.xml` / `.xml.gz` se tretiraju kao sitemap i proširuju (`fluxio_sitemap_discover`).
2. Obim projekta (`fluxio_project.fluxio_scope_filter`): include/exclude šabloni, `?parametri`, maksimum; zatim limit licence.
3. `robots.txt` za svaki domen → `on_item({"kind": "robots", …})`; opciono poštovanje robots-a za Googlebot.
4. **Provere servera** po domenu (`fluxio_site_probe`) → `on_item({"kind": "site", "data": {base: …}})`.
5. Stranice paralelno (`threads`, podrazumevano 4) — `fluxio_analyze_page()`; jedan deljen keš za CSS/slike/assete.
   `threads` je ujedno **najveći broj istovremenih zahteva prema jednom sajtu** (vidi „Zaštita servera“ dole).

Mreža: `requests` sesija sa izabranim User-Agent-om (`FLUXIO_USER_AGENTS`), timeout 20 s. Asseti se proveravaju HEAD
zahtevom (GET ako server ne podržava HEAD), slike GET-om (zbog dimenzija, Pillow). Svi resursi idu kroz
`fluxio_get_asset` sa `Referer`-om stranice i `Accept` zaglavljem kao u pregledaču — inače sajtovi sa zaštitom od
hotlinkovanja vraćaju 403 (vidi [07-slike](07-slike.md#zaštita-od-hotlinkovanja-403-na-slikama)).

## Šta se meri po stranici

- **Meta**: status, preusmerenja, TTFB, vreme, HTTPS, kompresija, title/description (dužine, duplikati), canonical,
  robots meta / X-Robots-Tag, og:*, lang, charset, viewport, H1, broj reči, indeksabilnost, problemi.
- **Struktura**: H1–H6 (redosled, preskočeni nivoi, prazni), paragrafi, outline (Header / Sadržaj / Footer), DOM stablo.
- **Linkovi**: tip (interni/eksterni/kontakt/sidro…), anchor (prazan/generički), rel, nofollow, target.
- **Slike**: `<img>`, `<picture>`, srcset, video poster, **pozadinske** (inline style, `<style>`, CSS fajlovi, data-*) —
  format, veličina, dimenzije, ALT, lazy, width/height, mixed content.
- **Asseti**: CSS, JS, fontovi, ikonice, preload… — učitavanje (blokira prikaz/async/defer), veličina, **keširanje**
  (Cache-Control/Expires), **kompresija**.
- **Schema.org** (JSON-LD, microdata), **robots** pravila po botovima (Googlebot + AI botovi).
- **Kvalitet** (`p["quality"]`, `fluxio_quality_facts`): bezbednosna zaglavlja, kolačići, DOCTYPE, DOM veličina/dubina,
  duplirani id, inline stilovi/skripte, zastareli tagovi, pristupačnost (alt, labele, dugmad, linkovi, iframe, tabindex,
  zoom, `<main>`, skip link), mobilno (viewport, ikonice, manifest), jQuery verzija, treće strane, font-display, CSS minifikacija.
- **Dizajn i kod** (`p["design"]`): vidi [05](05-dizajn-i-kod.md).

## Provere servera (`fluxio_site_probe`, po domenu)

| Provera | Kako |
|---|---|
| http → https | GET `http://domen/`, lanac statusa |
| www / bez www | GET alternativnog hosta (preusmerava li 301 na glavni) |
| 404 | GET nasumične nepostojeće adrese — mora vratiti 404/410 (inače soft 404) |
| security.txt | `/.well-known/security.txt` sa `Contact:` |
| favicon | `/favicon.ico` |
| Brotli | `Accept-Encoding: br` na početnoj |
| TLS i HTTP/2 | TLS veza (certifi CA), verzija, ALPN `h2`, datum isteka sertifikata |

## Model podataka stranice

```python
page = {
  "kind": "page", "url": "...",
  "meta": [ {kolone FLUXIO_COLUMNS["meta"]} ],     # jedan red
  "structure": [...], "all_meta": [...], "headings": [...], "paragraphs": [...], "links": [...],
  "images": [...], "assets": [...], "robots": [...], "schema": [...],   # redovi tabela (kolone u FLUXIO_COLUMNS)
  "outline": [...], "dom": {...},
  "quality": {...},   # sirove mere kvaliteta (fluxio_quality_facts)
  "design": {...},    # dizajn i kod (fluxio_design)
  "render": {...}, "console": [...],   # posle JS rendera (opciono)
}
```

Redovi asseta imaju i skrivena polja `_ttl`, `_static`, `_textual`, `_enc`, `_internal` (koriste ih provere keša/kompresije).

## Pragovi

`FLUXIO_LIMITS` (core) i `FLUXIO_LIMITS_DEFAULT` (projekat): title 30–60, description 70–155, H1 ≤ 70, slika 150/300 KB,
spor odziv 1500 ms, tanak sadržaj 300 reči, teška stranica 3072 KB. Menjaju se po projektu (Podešavanja projekta → Pragovi).

## Dodavanje nove mere

1. Izračunati je u `fluxio_analyze_page` ili `fluxio_quality_facts` (pre brisanja `<script>/<style>` ako zavisi od njih).
2. Upisati u red tabele (i kolonu u `FLUXIO_COLUMNS`) ili u `p["quality"]` / `p["design"]`.
3. Proveru/ocenu dodati u [04](04-nalazi-i-ocene.md). Stari projekti nemaju novu meru — provera treba da vrati „na“.

## Zaštita servera koji se analizira (fluxio_polite.py)

Većina servera nema problem sa analizom i tada se radi **punom brzinom**. Deljeni hosting (CloudLinux LVE, LiteSpeed,
Imunify360) ograničava broj istovremenih PHP procesa, CPU, memoriju i IO po nalogu. Kad analiza to premaši, u cPanel-u
→ *Resource Usage* rastu **faults**, server vraća **508 Resource Limit Is Reached**, 503 ili 429, a Imunify može
privremeno da blokira IP. Aplikacija zato **usporava tek kada server to javi** i o tome uvek obaveštava korisnika.

Sve `requests` sesije (`fluxio_core.fluxio_session` → `FluxioSession`) idu kroz **kapiju po domenu**, zajedničku za ceo
proces (analiza, pronalaženje stranica, pregled i preuzimanje slika, monitoring):

| Mera | Vrednost |
|---|---|
| Stranice paralelno | **Niti** (traka, 1–16; podrazumevano 4) |
| Istovremeni zahtevi prema domenu | najviše Niti × 3 (`FLUXIO_CONN_PER_THREAD`) — stranice + slike/CSS/JS |
| Pauza između početaka zahteva | `scope.delay_ms` — Podešavanja projekta → Obim → **Pauza** (podrazumevano 0) |
| Crawl-delay iz robots.txt | poštuje se kada je uključeno „Poštuj robots.txt“ (najviše 10 s) |
| Slike | `Range: bytes=0-131071` — samo zaglavlje za dimenzije, veličina iz `Content-Range` (≈ 80 % manje prenosa) |
| Preopterećenje (429, 503, 508, 509, 52x, isteklo vreme, prekinuta veza) | poštuje `Retry-After`, prepolovi broj veza, udvostruči pauzu (do 8 s), ponovi zahtev (do 2×) |
| Oporavak | posle 10 uspešnih zahteva: +1 veza, pauza / 2 (do zadatih vrednosti) |
| Server stalno preopterećen | posle 6 udara na najsporijem tempu analiza se **zaustavlja** |
| Sporo odgovara (prosek poslednjih 20 > 3 s) | samo obaveštenje, bez usporavanja |

Talas odgovora na zahteve poslate pre poslednjeg usporavanja se samo broji (ne usporava dodatno).
Ograničenje važi do prijema zaglavlja odgovora; telo (npr. slika pri preuzimanju) se čita posle toga.

### Prozor napretka (dialogs/fluxio_dlg_progress.py)

Otvara se pri pokretanju analize (isključivo: „Otvori pri svakoj analizi“, `progress/auto`), nije modalan — **Zatvori**
ga sakriva, a analiza nastavlja. Ponovo: klik na status ili traku napretka u zaglavlju.

- Napredak: stranice n / N, proteklo vreme, procena preostalog, stranica u minuti; **Zaustavi**.
- Kartica **Server** (osvežava se na 0,5 s iz `fluxio_polite_state()`): zeleno „odgovara normalno“ / žuto „javio
  opterećenje — usporeno“ ili „sporo odgovara“ / crveno „zaustavljeno“; broj zahteva, prosečan odziv, poslednji kôd,
  trenutni i zadati tempo, odbrojavanje do nastavka.
- Kad server javi opterećenje: objašnjenje šta se desilo i šta je aplikacija uradila, dugme **Primeni preporuku za
  ovaj projekat** (Niti 2, Pauza 800 ms — važi od sledeće analize). Prvo opterećenje u analizi otvara prozor ako je
  bio zatvoren, upisuje se u Aktivnost (zvonce), a status u zaglavlju dobija „⚠ Server usporen“.
- **Više informacija**: *Stranice* (status, odziv, broj problema; dvoklik otvara stranicu u aplikaciji), *Server*
  (događaji: Usporeno / Oporavak / Zaustavljeno / Sporo — `fluxio_polite_events()`), *Log*.
- Na kraju: status u zaglavlju dobija dodatak (npr. „⚠ Server je 2× javio opterećenje — analiza je bila usporena“).

Preporuka za mali sajt na deljenom hostingu: Niti 1–2, Pauza 500–1000 ms.

## Ponašanje servera u nalazima i izveštajima

Na kraju analize `fluxio_server_load` šalje `{"kind": "server_load"}` → `fx["site"][domen]["load"]` (čuva se u projektu):
zahtevi, prosečan odziv, broj udara opterećenja i kodovi (429/503/508…), najsporiji tempo (`min_conn`, `max_delay`),
zaustavljanje (`blocked`), „sporo odgovara“, događaji. `fluxio_server_load_text` daje rečenicu za klijenta.

| Gde | Šta |
|---|---|
| SEO nalazi (`fluxio_report`) | `server_overload` (Kritično: zaustavljeno ili ≥ 5 udara) · `server_strain` (Upozorenje: 1–4 udara ili sporo) |
| Kvalitet izrade | `srv.load` „Server podnosi opterećenje“ (tehnički izveštaj; u „Svim nalazima“ se ne duplira) |
| Generalni izveštaj | sekcija `server` „Stabilnost servera tokom analize“ (i uz „Vreme odziva servera“) |
| Ponuda | paket „Server i hosting“ (stabilizacija / keširanje) |
| Panel „Analiza“ | „⚠ Server N× javio opterećenje (u izveštaju)“ |

Izveštaji čitaju `fx["site"]` preko `fluxio_report.FLUXIO_SITE` (`fluxio_set_site`, postavlja `fluxio_crawl_ctrl.fluxio_set_project`).
