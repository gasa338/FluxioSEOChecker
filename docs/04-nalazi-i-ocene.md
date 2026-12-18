# 04 — Nalazi i ocene

Postoje dve ocene i jedna spojena lista nalaza.

## 1. SEO ocena (fluxio_report.py)

- **44 provere** u `FLUXIO_CHECKS`: `id → (težina, oblast, naslov, zašto, rešenje)`. Oblasti: Indeksiranje, Sadržaj i meta,
  Slike i mediji, Performanse, Tehnička podešavanja.
- `fluxio_site_issues(pages, robots, vitals, project)` vraća probleme: `{id, sev, cat, title, urls, count, why, fix, base}`.
- **Bodovanje** (`fluxio_scores`): svaka oblast počinje od 100; problem oduzima
  `težina × (0,4 + 0,6 × udeo pogođenih stranica)` (Kritično 12, Upozorenje 5, Info 1,5). Ukupno = prosek 5 oblasti.
- Projekat može da isključi proveru ili promeni težinu (Podešavanja projekta → Provere) i da označi namerne stranice
  (npr. noindex) koje se ne računaju.
- ID-jevi provera su **stabilni** — koriste ih podešavanja projekta i pravila ponude (`FLUXIO_OFFER_RULES`).

## 2. Kvalitet izrade (fluxio_quality.py)

- **75 provera** u `FLUXIO_Q_CHECKS`: `id → (oblast, težina, naslov, standard, zašto, rešenje, funkcija)`.

| Oblast | Ključ | Udeo u ukupnoj oceni | Provera |
|---|---|---|---|
| Bezbednost | `security` | 18 | 13 |
| Server i HTTPS | `server` | 14 | 11 |
| Brzina i performanse | `performance` | 18 | 14 |
| Pristupačnost (WCAG 2.1) | `a11y` | 16 | 12 |
| Kvalitet koda i standardi | `code` | 12 | 9 |
| Mobilni prikaz | `mobile` | 10 | 4 |
| Dizajn i kod | `design` | 10 | 12 |
| Tehnički SEO | `seo` | 12 | (SEO ocena iznad) |

- Svaka funkcija vraća `fluxio_r(status, nalaz, urls, score, examples)`: status `pass / warn / fail / na`, `score` 0–1.
  Provera po stranici (`fluxio_per_page`) boduje udeo: `1 − (fail + ½·warn) / n`; provera servera (`fluxio_site_check`) po domenu.
- **Oblast** = ponderisani prosek provera (Kritično 10, Upozorenje 5, Info 2); `na` se ne računa.
- **Ukupno** = ponderisani prosek oblasti (udeli iz tabele). Ocene A ≥ 90, B ≥ 75, C ≥ 60, D ≥ 40, E < 40.
- Svaka provera ima **standard** (WCAG, Lighthouse, OWASP, RFC, W3C…) — prikazuje se u modulu, izveštaju i Excelu.

### Nova provera kvaliteta

```python
def q_moja(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("warn", "napomena") if q.get("nesto") else None)

FLUXIO_Q_CHECKS["code.moja"] = ("code", "Upozorenje", "Naslov provere", "Standard",
                                "Zašto je bitno.", "Kako se rešava.", q_moja)
```

## 3. Spojeni nalazi (fluxio_findings.py)

`fluxio_findings(pages, site, vitals, robots)` spaja SEO probleme i neispunjene/delimične provere kvaliteta u jednu listu:
`{key, src, cat, sev, title, why, fix, std, urls, count, notes{url: napomena}, value}`.

- Kategorije su u `FLUXIO_F_CATS` (SEO „Performanse“ i kvalitet „Brzina i performanse“ su jedna).
- Provera kvaliteta sa statusom „delimično“ spušta težinu za jedan nivo (Kritično → Upozorenje).
- `fluxio_findings_by_url()` = indeks po stranici → **analiza stranice** prikazuje sve nalaze te stranice.
- Koriste ga: panel nalaza (desno), „Svi nalazi“ (centar), keš `fx["findings_cache"]`.

Napomena: pojedine teme prijavljuju oba izvora (npr. resursi koji blokiraju prikaz) — to su dve različite provere
(SEO po stranici i Lighthouse prag), pa se obe prikazuju.
