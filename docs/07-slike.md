# 07 — Preuzimanje slika (backup)

Logika: `fluxio_images_dl.py` (bez GUI-ja) · Prozor: `dialogs/fluxio_dlg_images.py` · Dugmad: modul **Slike**.

## Kako se koristi

| Gde | Šta |
|---|---|
| Analiza sajta → Slike → **Preuzmi sve slike…** (ili Fajl → Preuzmi sve slike sa sajta…) | prozor sa izborom rasporeda, stranica i foldera |
| Slike → izaberite redove (Ctrl/Shift + klik) → **Preuzmi izabrane** | izabrane slike u izabrani folder |
| Slike → red → **Sačuvaj sliku…** (panel pregleda) | jedna slika, „Sačuvaj kao“ |

## Rasporedi

```
Po stranicama ("pages")                 Sve u jedan folder ("flat")
fluxio-slike-primer.rs-2026-12-18/      fluxio-slike-primer.rs-2026-12-18/
├── 001-pocetna/                        ├── logo.png
│   ├── logo.png                        ├── hero.webp
│   └── hero.webp                       ├── tim.jpg
├── 002-o-nama/                         └── slike.csv
│   ├── logo.png      (ista slika i ovde)
│   └── tim.jpg
└── slike.csv
```

- Folder stranice: redni broj + putanja stranice (`/o-nama/` → `002-o-nama`), bez dijakritika i nedozvoljenih znakova.
- Po stranicama: slika koja je na više stranica upisuje se u svaki folder, a **preuzima se samo jednom**.
- Jedan folder: svaka slika samo jednom; isto ime različitih slika → `slika.jpg`, `slika-2.jpg`…
- Ekstenzija se dopunjuje iz `Content-Type` kada je URL nema. `data:` slike se dekodiraju bez mrežnog zahteva.
- **slike.csv**: fajl, URL slike, stranice, tip (IMG / Pozadina …), ALT, veličina, status (OK / Greška).

## Opcije i ograničenja

- Uključi pozadinske slike (`Pozadina (…)` tipovi) i ikonice/SVG; samo izabrana stranica ili sve stranice.
- Preuzima se 6 slika paralelno, sa trakom napretka u zaglavlju; **Zaustavi** prekida (već preuzete ostaju).
- Najveća slika 60 MB (`FLUXIO_MAX_IMG`). Preuzima se ono što je analiza pronašla (jedan `src` po slici; srcset varijante
  nisu posebno navedene).
- Podešavanja se pamte: `images/mode`, `images/bg`, `images/icons`. Podrazumevani folder: Slike (Pictures) korisnika.

## Zaštita od hotlinkovanja (403 na slikama)

Neki sajtovi (npr. WordPress sa **Solid / iThemes Security** → „Hotlink protection“, `.htaccess` pravila, Cloudflare
Hotlink Protection) vraćaju **403** za sliku ako zahtev nema `Referer` sa njihovog sajta — u pregledaču se slike vide
normalno jer pregledač uvek šalje stranicu kao Referer.

Aplikacija zato sve resurse (provera slika/CSS/JS/fontova u analizi, pregled u modulu Slike, preuzimanje) traži kao
pregledač — `fluxio_core.fluxio_get_asset(session, url, page, image)`:

- `Referer`: isti sajt → cela adresa stranice na kojoj je slika; drugi domen (CDN) → samo `https://domen/`;
  sa https stranice na http resurs → bez Referer-a (pravilo *strict-origin-when-cross-origin*).
- `Accept: image/avif,image/webp,…` za slike.
- Ako server i dalje vrati 401/403, pokuša se još jednom sa drugačijim Referer-om (bez njega / domen slike).

Ako slika i posle toga vraća 403, blokada je druge vrste (WAF/Cloudflare izazov, zabrana IP-a, geo-blok) — probajte
drugi User-Agent u traci ili analizu sa druge mreže.

## Iz koda

```python
import fluxio_images_dl as dl
rows = dl.fluxio_image_rows(pages, include_bg=True, include_icons=True)   # [(stranica, url, red)]
plan = dl.fluxio_plan(rows, "pages", r"D:\backup\slike")
res = dl.fluxio_download(plan, r"D:\backup\slike", session, threads=6)    # {'ok', 'failed', 'bytes', 'csv', …}
data, ctype = dl.fluxio_fetch(session, img_url, page_url)                 # jedna slika (page_url → Referer)
```
