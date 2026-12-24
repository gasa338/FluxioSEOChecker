# 02 — Interfejs

## Raspored prozora (fluxio_shell.py)

```
┌──────────────┬──────────────────────────────────────────────────────────────────────┐
│ LOGO         │ ZAGLAVLJE: ☰ meniji · pretraga (Ctrl+K) · status + napredak + Zaustavi  │
│              │            · Dokumentacija · Zajednica · obaveštenja · tema · nalog      │
│ GLAVNI MENI  ├──────────────────────────────────────────────────────────────────────┤
│ Kontrolna    │ [Sajt …] [Pronađi stranice] [User-Agent] [Niti] [▶ Pokreni] [Zaustavi] │  ← fluxio_startbar
│  tabla       │ [URL-ovi za analizu]  [Obrađene stranice]              (URL liste ▾) │
│ PROJEKAT     ├───────────────────────────────────────────────┬──────────────────────┤
│ kategorije…  │ jezičci modula (Analiza: prvi „Svi nalazi“)   │ NALAZI po kategorijama │
│ Novi projekat│ ─────────────────────────────────              │ + objašnjenje         │
│ Podešavanja  │ Detalji reda / analiza stranice                │ (samo Analiza sajta)  │
│ Podrška/Nalog│                                                │                       │
│ Nadogradnja  │                                                │                       │
└──────────────┴───────────────────────────────────────────────┴──────────────────────┘
```

- **Glavni meni** je stalni deo prozora (ne pomera se, ne zatvara se); `«` ga skuplja na ikonice (`ui/sidebar_collapsed`).
- **Kategorije** (`FLUXIO_WORKSPACES` u `fluxio_shell.py`): `(ključ, naziv, ikonica, [moduli kao jezičci], modul koji se otvara)`.
  `FLUXIO_START_WS` = strane sa trakom „Pokreni analizu“; `FLUXIO_PANEL_WS` = strane sa panelom nalaza desno.
- **☰** sadrži sve klasične menije (Fajl, Prikaz, Izveštaji, Vizualizacije, Licenca, Pomoć). Traka menija je sakrivena,
  ali su akcije dodate prozoru, pa **sve prečice rade** (F5, Ctrl+S, Ctrl+Shift+Q…).
- **Pretraga** (`Ctrl+K`): akcije iz menija, kategorije i moduli; ako ništa ne odgovara, a upisan je domen → analiza sajta.
- **Zaglavlje**: gore je samo status, traka napretka i „Zaustavi“; pokretanje i broj niti su u traci na strani analize.
- **Obaveštenja**: svaka radnja završena sa `fluxio_status(tekst, "done")` upisuje se u aktivnost (`activity/items`),
  monitoring upozorenja takođe; zvonce pokazuje nepročitane.

## Strana „Analiza sajta“

| Deo | Fajl | Opis |
|---|---|---|
| Traka za početak | `fluxio_startbar.py` | Sajt + Enter/▶ = ceo sajt (sitemap → analiza); lista prazna/drugi domen → nova analiza |
| URL-ovi za analizu | `fluxio_startbar.py` | urednik nad `Ulaz.txtUrls`: prevlačenje, ↑↓, dupli klik/F2, Delete, Fajl…, Sitemap… |
| Prozor napretka | `dialogs/fluxio_dlg_progress.py` | otvara se pri analizi; napredak, stanje servera, preporuka, Stranice/Server/Log; klik na status u zaglavlju ga ponovo otvara — vidi [03-analiza](03-analiza.md#prozor-napretka-dialogsfluxio_dlg_progresspy) |
| Obrađene stranice | `modules/fluxio_mod_urls.py` | klik = filtrira sve module na tu stranicu |
| Svi nalazi | `modules/fluxio_mod_findings.py` | lista → klik → pogođene stranice (svi parametri) → analiza stranice ispod |
| Panel nalaza | `modules/fluxio_mod_findpanel.py` | kategorije, filteri Kritično/Upozorenja/Info, pretraga, objašnjenje i rešenje |

## Tabele (fluxio_shared.py)

Sve tabele: sortiranje klikom (rastuće → opadajuće → bez), desni klik na zaglavlje = izbor kolona (pamti se po tabeli u
`tables/<naziv>/hidden`), prevlačenje kolona, CSV izvoz vidljivih kolona, „Detalji reda“ za izabrani red.
Za novu tabelu: `fluxio_table_bind(table, kolone, rows_fn, filter, samo_problemi, btn_csv, lbl_count, chk_wrap, "naziv")`,
ćelije su `FluxioItem` (pametno sortiranje brojeva, datuma i teksta).

## Teme (fluxio_theme.py, ui/fluxio_style.qss)

- `ui/fluxio_style.qss` je **šablon**: `@accent`, `@surface`, `@line`… se zamenjuju vrednostima iz `FLUXIO_THEMES`
  (`light` / `dark`). Režim: `ui/theme` = `system` / `light` / `dark`.
- Promena boja: samo u `FLUXIO_THEMES`. Akcenat je `accent` → `accent2` (gradijent dugmadi i aktivne stavke menija).
- Boje u HTML tekstu labela prolaze kroz `fluxio_th()`; izveštaji/PDF ostaju svetli namerno (dokument za klijenta).

## Dodavanje novog modula

1. `ui/modules/novi.ui` (QWidget; može i samo prazan `layRoot`, pa se sadržaj gradi u kodu).
2. `modules/fluxio_mod_novi.py`: `KEY = "novi"`, `TITLE`, `AREA = "right"`, `fluxio_setup(w)`, `fluxio_render(w)`.
3. Dodati ga u `modules/__init__.py` (`FLUXIO_MODULES`) i u kategoriju u `FLUXIO_WORKSPACES`.
4. Ako modul nema tabelu: `DETAILS = False`.

## Dodavanje stavke glavnog menija

Novi red u `FLUXIO_WORKSPACES`; ikonica je naziv iz `FLUXIO_ICON_PATHS` (`fluxio_icons.py`, SVG putanje 24×24).

## Početak analize (dialogs/fluxio_dlg_start.py, fluxio_startbar.py)

```
[ Sajt ] [▶ Nova analiza…] [↻ Ponovi analizu] [Zaustavi]                       [Stranice (N) ▴]
┌ Analiza (pregled) ──────┐ ┌ Stranice (skenirane; klik = stranica, „Sve stranice“ = ceo sajt) ┐   ← panel (Skupi ▴)
└─────────────────────────┘ └──────────────────────────────────────────────────────────────────┘
═══════════════ granica (prevlačenje; ui/split2_top) ═══════════════
jezičci strane …
```

- **▶ Nova analiza…**, Enter u polju „Sajt“, F5, meni i „Analiziraj“ na kontrolnoj tabli otvaraju prozor
  **Nova analiza sajta** (`fluxio_open_wizard` / `fluxio_dlg_start`): sajt → **Pronađi stranice** (sitemap, u pozadini)
  → stablo mapa sa kvačicama po grani (lista = URL-ovi označenih grana + ručno dodati) → lista (dodaj, Fajl…, filter,
  prevlačenje, Delete) → User-Agent, niti, pauza, najviše stranica, robots.txt, bez ?parametara → procena →
  **▶ Pokreni analizu**. Drugi sajt od projekta → novi projekat; isti sajt → projekat (pravila, ključne reči) ostaje.
- **↻ Ponovi analizu**: ista lista (Ulaz.txtUrls) bez prozora.
- Panel: levo **Analiza** (`fluxio_startbar_summary`: sajt, stranice, greške, preusmerenja, stanje servera, ključne reči,
  vreme), desno modul **URL-ovi** (skenirane stranice). Skupljanje: „Skupi ▴“ / „Stranice ▴“ (`ui/url_panel`).
- User-Agent i niti su u prozoru (kontrole `inp.cmbUserAgent`, `savebar.spinThreads` postoje, ali su sakrivene).
