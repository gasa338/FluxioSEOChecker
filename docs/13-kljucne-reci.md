# 13 — Ključne reči i sadržaj (Pro)

Fajlovi: `fluxio_keywords.py` (logika, bez GUI-ja), `modules/fluxio_mod_keywords.py` (jezičak „Ključne reči“ na strani
Analiza sajta), označavanje u `modules/fluxio_mod_structure.py`, odeljak izveštaja `fluxio_kw_report_html`.

## Šta radi

- **Ključne reči sajta** (`global`) — prate se na svim stranicama.
- **Pravila po stranicama** (`pages`) — stranica → reči koje MORAJU da se pojave. Stranica: putanja (`/prstenje/`,
  tačno poređenje bez obzira na završnu kosu crtu), ceo URL (tačno) ili šablon (`*/prstenje/*`, `re:…`, „sadrži“ —
  `fluxio_project.fluxio_match`).
- Polja po stranici (`fluxio_kw_page_fields`): URL (putanja), Title, Meta description, H1, H2–H6, tekst (sav vidljiv
  tekst — `p["content"]`), ALT slika. Stariji projekti bez `content` koriste naslove i paragrafe.
- Status stranice: `OK: sve tražene reči` · `Upozorenje: nije u Title/H1 — …` · `Nedostaje: …`; gustina = pogoci u
  tekstu / reči u tekstu.

## Oblici reči (srpski)

`fluxio_kw_norm`: mala slova, č/ć→c, š→s, ž→z, đ→dj, **ćirilica → latinica**. `fluxio_kw_stem`: skida jedan najduži
nastavak (`FLUXIO_SUFFIXES`, osnova ≥ 3 slova). Poklapanje tokena (`FluxioKeyword.token_match`):

| Rezultat | Uslov |
|---|---|
| tačan oblik (2) | normalizovan token = normalizovana reč (npr. `mindjuse` = `minđuše`, `Накит` = `nakit`) |
| drugi oblik (1) | iste osnove; ili sibilarizacija na kraju osnove (c↔k, z↔g, s↔h); ili token počinje osnovom reči (osnova ≥ 4, do 6 slova razlike); ili reč počinje osnovom tokena (≤ 2 slova razlike) |

Fraze se traže kao uzastopni tokeni (svaki se poklapa po gornjim pravilima); duže fraze imaju prednost, pogoci se ne
preklapaju. Isključeno „Oblici reči“ = samo tačan oblik.

Primeri (test): prsten → prstena, prstenje, prstenovi · ogrlica → ogrlice, ogrlici, ogrlicama · zlatni prsten → zlatnog
prstena · minđuše → mindjuse · sat → satovi (ali ne satnica, sastanak).

## Prikaz

- Tabele „Stranice“ i „Ključne reči“ (oblici na sajtu sa brojem pojavljivanja). Dupli klik na stranicu = izbor u celoj aplikaciji.
- Sadržaj stranice (`fluxio_kw_mark`): svaka reč svojom bojom (`FLUXIO_KW_COLORS`); **podebljano** = tačan oblik,
  podvučeno = drugi oblik; ★ = obavezna reč; opcije „Samo blokovi sa rečima“, „Header i footer“.
- Struktura stranice: elementi (DOM i hijerarhija H/paragrafa) čiji tekst sadrži reč dobijaju boju reči i opis.
- Panel „Analiza“ na vrhu: broj reči i stranica bez traženih reči.

## Čuvanje

- Projekat: `project["keywords"] = {"global": [...], "pages": [{"page", "words": [...]}], "variants": bool}` (u `.fxseo`).
- Šablon `.fxkw` (JSON): `{"app", "type": "keywords", "version", "name", "site", "global", "pages", "variants"}` —
  Sačuvaj/Učitaj šablon (učitavanje: zameni ili dodaj uz postojeće).

## Licenca

`FLUXIO_TIERS[…]["keywords"]` — besplatna: `False` (jezičak prikazuje zaključanu karticu sa „Nadogradi“, Struktura ne
boji, panel ne prikazuje red, izveštaj preskače odeljak — `fluxio_report.FLUXIO_FEATURES["keywords"]` postavlja modul
Izveštaji), probna/Pro/Agency/Developer: `True`.

## Izveštaj

Sekcija `keywords` („Ključne reči i sadržaj (Pro)“, podrazumevano uključena u prilagođenom izveštaju): tabela po reči
(stranice, u Title, u H1, pojavljivanja, oblici) i tabela stranica sa pravilima (tražene, nedostaju, nisu u Title/H1).

## Sav tekst stranice (`fluxio_core.fluxio_content_blocks`)

Analiza beleži `p["content"] = [{tag, area, text}]`: svi tekstualni čvorovi (bez script/style/noscript/svg/iframe)
grupisani po najbližem blok-elementu (`FLUXIO_BLOCK_TAGS`: p, div, li, td, h1–h6, button…), redom kao u HTML-u,
oblast Header/Sadržaj/Footer (`fluxio_area`). Ograničenja: 2.500 blokova, 3.000 znakova po bloku.
