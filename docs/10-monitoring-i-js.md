# 10 — Monitoring, PageSpeed (Web Vitals) i JS render

## Monitoring odziva (fluxio_monitor.py, modules/fluxio_mod_monitor.py)

- Izvor URL-ova: sve analizirane stranice / izabrana / lista za analizu (do `monitor_urls` po licenci).
- Interval 1–60 min (najmanje `monitor_min` po licenci), prag upozorenja u ms, obaveštenja (sistemska + aktivnost).
- Istorija u SQLite (`fluxio_monitor.sqlite`); grafikon, statistika (prosek, p90, max, dostupnost), CSV izvoz.

## PageSpeed Insights (fluxio_pagespeed.py, modules/fluxio_mod_vitals.py)

> Detaljno (kontrolna tabla, izbor stranica, izveštaji, ponuda): [12 — PageSpeed](12-pagespeed.md).

- Google API `runPagespeed` (mobilni/desktop): lab (LCP, CLS, TBT, FCP, performanse) i field CrUX (LCP, CLS, INP, FID).
- API ključ (opciono, za veći broj zahteva): `psi_key`. Pragovi: `FLUXIO_VITAL_LIMITS` (Google „dobro / loše“).
- Rezultati: `fx["vitals"]` → provera `perf.vitals` u kvalitetu izrade.

## JS render (fluxio_render_js.py)

- Zahteva `pip install PyQt6-WebEngine` (~100 MB). Bez njega dugmad prikazuju poruku sa uputstvom.
- Pokreće se: Ocena i problemi → Zbirni pregled → JS konzola, ili Kvalitet izrade → Dizajn i kod → **Izmeri u pregledaču**.
- Stranice se učitavaju redom u privatnom profilu (bez kolačića na disku), timeout 30 s, 1,5 s smirivanja posle učitavanja.
- Prikuplja: poruke JS konzole, neučitane resurse, DOMContentLoaded/Load, reči i H1 posle renderovanja, i
  **izračunate stilove** (`FLUXIO_JS_DESIGN`: boje, fontovi, H1–H6, kontrast) → `p["render"]`, `p["console"]`.
- Licenca ograničava broj stranica po pokretanju (`js_pages`).
