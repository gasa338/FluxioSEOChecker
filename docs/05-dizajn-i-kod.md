# 05 — Dizajn i kod (fluxio_design.py)

Analiza tehničke realizacije, po stranici i zbirno: modul **Kvalitet izrade → Dizajn i kod**, sekcija u Tehničkom
izveštaju, list „Dizajn i kod“ u Excelu i oblast „Dizajn i kod“ u oceni kvaliteta.

## Kako se meri

1. `fluxio_design_html(soup, raw, final)` — pre brisanja `<script>/<style>`: klase (ukupno, jedinstvene, po elementu,
   BEM), id, `style="…"`, prepoznavanje tehnologija.
2. `fluxio_design_css(d, css_items, soup, text, …)` — posle preuzimanja CSS-a: statistika CSS-a (keširana po fajlu),
   procena neiskorišćenog CSS-a, tekst vs. HTML.
3. Opciono **JS render** (Chromium): `FLUXIO_JS_DESIGN` (deo `FLUXIO_JS_METRICS`) daje izračunate stilove →
   `p["render"]["design"]`.

## Tehnologije

| Lista | Šta | Kako se prepoznaje |
|---|---|---|
| `FLUXIO_CSS_FW` | Bootstrap, Tailwind, Foundation, Bulma, Materialize, MUI, UIkit, Semantic, Pure, Tachyons, Chakra, Ant, Skeleton | URL fajla, verzija iz zaglavlja CSS-a, karakteristične klase (min. broj različitih) |
| `FLUXIO_BUILDERS` | Elementor, Divi, WPBakery, Gutenberg, Beaver, Oxygen, Bricks, Avada, Breakdance, Webflow, Wix, Squarespace, Shopify | prefiksi klasa i URL-ovi |
| `FLUXIO_JS_FW` | React, Next.js, Vue, Nuxt, Angular, Svelte, Alpine, jQuery, Gatsby, Astro, HTMX, GSAP, slajderi | markeri u HTML-u |
| `FLUXIO_ICONS`, `FLUXIO_FONT_SVC`, `FLUXIO_TRACKERS` | ikonice, servisi fontova, analitika/pikseli/CMP | regex u HTML-u |

Ako se prepoznaju dva framework-a sa istim zapisom klasa (npr. Bootstrap 6 i Tailwind: `md:py-5`), zadržava se jači,
osim ako je slabiji potvrđen URL-om fajla. Bez prepoznatog framework-a: „Custom (bez framework-a)“.

**Dodavanje framework-a**: novi red u `FLUXIO_CSS_FW` — `(naziv, regex URL-a, regex verzije, [regex klasa], min. pogodaka)`.
Klase birajte tako da ih **drugi framework nema** (zajedničke klase poput `mt-4` izazivaju lažne pogotke).

## Boje, tipografija, kod

- Boje (`color`, `background`, `border`, `fill`…) se normalizuju na `#rrggbb` / `rgba()`; `var(--…)` se ne čita kao boja.
- Veličine fonta u px (1rem = 1em = 16px; `clamp()` → najveća); `var()` bez rezervne vrednosti = nepoznato.
- H1–H6: tačna pravila (`h1 {…}`) imaju prednost nad „reset“ pravilima (`h1,h2,h3 {font-size:100%}`).
- **Bez rendera** vrednosti su *deklarisane u CSS-u* (uključuju i ono što framework definiše a stranica ne koristi).
  **Sa renderom** su *stvarne*: boje/pozadine/fontovi vidljivog teksta, H1–H6, osnovni font, sitan tekst, **kontrast**.

## Kontrast (WCAG 1.4.3)

U pregledaču: za do 500 tekstualnih elemenata boja teksta vs. prva neprovidna pozadina predaka (pozadinska slika =
preskače se); odnos `(L1+0,05)/(L2+0,05)`; prag 4,5:1 (3:1 za ≥ 24px ili ≥ 18,66px bold). Logika je proverena u Edge/Chromium.

## Provere (oblast „Dizajn i kod“ u fluxio_quality.py)

`dsg.contrast`, `dsg.body` (≥ 16px), `dsg.small` (< 12px), `dsg.hierarchy` (H1 > H2 > H3), `dsg.fonts` (≤ 3 familije),
`dsg.palette`, `dsg.scale`, `dsg.textratio` (tekst ≥ 10% HTML-a), `dsg.unused` (neiskorišćen CSS), `dsg.important`,
`dsg.stack` (više framework-a/builder-a), `dsg.tracking` (analitika bez kolačić-banera, Universal Analytics).
