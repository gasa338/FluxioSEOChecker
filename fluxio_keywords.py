"""
fluxIO systems — KLJUČNE REČI I SADRŽAJ. Bez GUI-ja.

Korisnik unosi:
  * ključne reči sajta (npr. nakit, zlatni prsten, ogrlica) — prate se na svim stranicama,
  * pravila po stranicama: stranica (putanja /prstenje/, ceo URL ili šablon */prstenje/*, re:…) → reči koje MORAJU
    da se pojave na toj stranici.
Podešavanje se čuva u projektu (project["keywords"]) i kao šablon .fxkw (za ponovnu upotrebu).

Pronalaženje je tolerantno na oblike reči (srpski): mala/velika slova, č/ć/š/ž/đ (i bez kvačica), ćirilica ↔ latinica,
jednina/množina i padeži (prsten → prstena, prstenje, prstenovi; ogrlica → ogrlice; zlato → zlatni, zlatnog), kao i
fraze (zlatni prsten → zlatnog prstena). Tačan oblik i drugi oblici se razlikuju u prikazu.

Polja po stranici: URL, Title, Meta description, H1, H2–H6, tekst (sav vidljiv tekst — p["content"]), ALT slika.
"""
import json
import re
from collections import Counter
from urllib.parse import unquote, urlparse

FLUXIO_KW_VERSION = 1
FLUXIO_KW_COLORS = ["#ffe58a", "#b9ecc9", "#c4dcff", "#ffc9d6", "#e0d1ff", "#ffd8b0", "#bdeeee", "#eadb9e", "#d7e8b4", "#f3c8f0"]
FLUXIO_KW_FIELDS = [("url", "URL"), ("title", "Title"), ("desc", "Opis"), ("h1", "H1"), ("h2", "H2–H6"), ("text", "Tekst"),
                    ("alt", "ALT")]

FLUXIO_TRANSLIT = str.maketrans({
    "č": "c", "ć": "c", "š": "s", "ž": "z", "đ": "dj",
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "ђ": "dj", "е": "e", "ж": "z", "з": "z", "и": "i", "ј": "j",
    "к": "k", "л": "l", "љ": "lj", "м": "m", "н": "n", "њ": "nj", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
    "ћ": "c", "у": "u", "ф": "f", "х": "h", "ц": "c", "ч": "c", "џ": "dz", "ш": "s",
})
# Nastavci (posle normalizacije), duži prvi
FLUXIO_SUFFIXES = sorted({
    "ovima", "evima", "ijama", "ovama", "skoga", "skome", "skima", "nima", "nome", "noga",
    "ama", "ima", "ovi", "evi", "ova", "eva", "ove", "eve", "oga", "emu", "omu", "ome", "ega", "ski", "ska", "sko",
    "ske", "skih", "skim", "skog", "skom", "om", "em", "og", "oj", "ih", "im", "ju", "ja", "je", "ji",
    "a", "e", "i", "o", "u",
}, key=len, reverse=True)
FLUXIO_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def fluxio_kw_norm(word):
    return word.lower().translate(FLUXIO_TRANSLIT)


def fluxio_kw_stem(norm):
    """Osnova reči: skida jedan najduži nastavak (osnova ostaje bar 3 slova)."""
    for suf in FLUXIO_SUFFIXES:
        if norm.endswith(suf) and len(norm) - len(suf) >= 3:
            return norm[:-len(suf)]
    return norm


def fluxio_kw_soft(stem):
    """Sibilarizacija/palatalizacija na kraju osnove (ruci → ruk, knjizi → knjig, svemir/svemirsk…)."""
    for a, b in (("c", "k"), ("z", "g"), ("s", "h"), ("lj", "l"), ("nj", "n")):
        if stem.endswith(a) and len(stem) > 3:
            return stem[:-len(a)] + b
    return stem


class FluxioKeyword:
    """Jedna ključna reč ili fraza."""

    def __init__(self, text, idx=0):
        self.text = " ".join(text.split())
        self.idx = idx
        self.norms = [fluxio_kw_norm(t) for t in FLUXIO_TOKEN_RE.findall(self.text)]
        self.stems = [fluxio_kw_stem(n) for n in self.norms]
        self.color = FLUXIO_KW_COLORS[idx % len(FLUXIO_KW_COLORS)]

    def token_match(self, i, norm, stem, variants=True):
        """0 = ne, 2 = tačan oblik, 1 = drugi oblik iste reči."""
        kn, ks = self.norms[i], self.stems[i]
        if norm == kn:
            return 2
        if not variants:
            return 0
        if stem == ks or fluxio_kw_soft(stem) == ks or stem == fluxio_kw_soft(ks):
            return 1
        if len(ks) >= 4 and norm.startswith(ks) and len(norm) - len(ks) <= 6:
            return 1
        if len(stem) >= 4 and ks.startswith(stem) and len(ks) - len(stem) <= 2:
            return 1
        return 0


def fluxio_kw_list(lines):
    """Tekst (red po red, ili zarezima) → lista reči/fraza bez duplikata."""
    if isinstance(lines, str):
        lines = re.split(r"[\n,;]+", lines)
    out, seen = [], set()
    for x in lines:
        x = " ".join(str(x).split())
        if x and not x.startswith("#") and x.lower() not in seen:
            seen.add(x.lower())
            out.append(x)
    return out


def fluxio_kw_tokens(text):
    """[(start, end, norm, stem)] tokena originalnog teksta."""
    out = []
    for m in FLUXIO_TOKEN_RE.finditer(text or ""):
        n = fluxio_kw_norm(m.group(0))
        out.append((m.start(), m.end(), n, fluxio_kw_stem(n)))
    return out


def fluxio_kw_find(text, keywords, variants=True, tokens=None):
    """Pogoci u tekstu: [(start, end, kw, exact)] — bez preklapanja (duže fraze imaju prednost)."""
    toks = tokens if tokens is not None else fluxio_kw_tokens(text)
    hits = []
    kws = sorted(keywords, key=lambda k: -len(k.norms))
    used = set()
    for kw in kws:
        n = len(kw.norms)
        if not n:
            continue
        for i in range(len(toks) - n + 1):
            if any((i + j) in used for j in range(n)):
                continue
            scores = []
            for j in range(n):
                s = kw.token_match(j, toks[i + j][2], toks[i + j][3], variants)
                if not s:
                    break
                scores.append(s)
            else:
                hits.append((toks[i][0], toks[i + n - 1][1], kw, all(s == 2 for s in scores)))
                used.update(i + j for j in range(n))
    hits.sort(key=lambda h: h[0])
    return hits


# ---------------------------------------------------------------------------
# Stranica
# ---------------------------------------------------------------------------

def fluxio_kw_page_fields(page):
    """Tekstovi stranice po poljima (radi i za starije projekte bez p['content'])."""
    m = (page.get("meta") or [{}])[0]
    path = unquote(urlparse(page.get("url", "")).path)
    heads = page.get("headings") or []
    content = page.get("content")
    if content:
        text = [b["text"] for b in content]
    else:
        text = [h.get("Tekst", "") for h in heads] + [p.get("Tekst", "") for p in page.get("paragraphs") or []]
    return {
        "url": [re.sub(r"[-_/.]+", " ", path)],
        "title": [m.get("Title") or ""],
        "desc": [m.get("Meta description") or ""],
        "h1": [h.get("Tekst", "") for h in heads if h.get("Tag") == "H1"],
        "h2": [h.get("Tekst", "") for h in heads if h.get("Tag") in ("H2", "H3", "H4", "H5", "H6")],
        "text": text,
        "alt": [r.get("ALT", "") for r in page.get("images") or [] if r.get("ALT")],
    }


def fluxio_kw_page(page, keywords, variants=True):
    """{kw.text: {"fields": {polje: broj}, "exact": n, "variant": n, "forms": Counter}} + ukupno reči."""
    fields = fluxio_kw_page_fields(page)
    res = {kw.text: {"fields": {f: 0 for f, _ in FLUXIO_KW_FIELDS}, "exact": 0, "variant": 0, "forms": Counter()}
           for kw in keywords}
    words = 0
    for f, texts in fields.items():
        for t in texts:
            toks = fluxio_kw_tokens(t)
            if f == "text":
                words += len(toks)
            for s, e, kw, exact in fluxio_kw_find(t, keywords, variants, toks):
                r = res[kw.text]
                r["fields"][f] += 1
                if f == "text":
                    r["exact" if exact else "variant"] += 1
                    r["forms"][t[s:e].lower()] += 1
    return res, words


# ---------------------------------------------------------------------------
# Pravila po stranicama i ceo sajt
# ---------------------------------------------------------------------------

def fluxio_kw_rule_match(rule_page, url):
    """Stranica pravila: /putanja/ (tačno), ceo URL (tačno), ili šablon (* / re: / „sadrži“)."""
    rp = (rule_page or "").strip()
    if not rp:
        return False
    if rp.startswith("/") and "*" not in rp:
        a = urlparse(url).path.rstrip("/") or "/"
        b = rp.split("?")[0].rstrip("/") or "/"
        return unquote(a).lower() == unquote(b).lower()
    if rp.startswith(("http://", "https://")) and "*" not in rp:
        return url.rstrip("/").lower() == rp.rstrip("/").lower()
    from fluxio_project import fluxio_match
    return fluxio_match(rp, url)


def fluxio_kw_config(project):
    cfg = (project or {}).get("keywords") or {}
    return {"global": fluxio_kw_list(cfg.get("global") or []),
            "pages": [r for r in cfg.get("pages") or [] if (r.get("page") or "").strip()],
            "variants": cfg.get("variants", True)}


def fluxio_kw_has(project):
    c = fluxio_kw_config(project)
    return bool(c["global"] or any(fluxio_kw_list(r.get("words") or []) for r in c["pages"]))


def fluxio_kw_analyze(pages, cfg):
    """Analiza celog sajta. pages = lista p; cfg = fluxio_kw_config(project).
    Vraća {"keywords": [FluxioKeyword], "pages": [red po stranici], "summary": [red po reči], "rules": [...]}."""
    variants = cfg.get("variants", True)
    all_words = list(cfg["global"])
    for r in cfg["pages"]:
        for w in fluxio_kw_list(r.get("words") or []):
            if w.lower() not in {x.lower() for x in all_words}:
                all_words.append(w)
    kws = [FluxioKeyword(t, i) for i, t in enumerate(all_words)]
    by_text = {k.text.lower(): k for k in kws}
    page_rows, per_kw = [], {k.text: {"pages": 0, "title": 0, "h1": 0, "total": 0, "forms": Counter(), "urls": []} for k in kws}
    rule_hits = {i: [] for i in range(len(cfg["pages"]))}
    for p in pages:
        m = (p.get("meta") or [{}])[0]
        if not (m.get("Status") == 200 and m.get("Platforma")):
            continue
        res, words = fluxio_kw_page(p, kws, variants)
        required = []
        for i, r in enumerate(cfg["pages"]):
            if fluxio_kw_rule_match(r.get("page"), p["url"]):
                rule_hits[i].append(p["url"])
                for w in fluxio_kw_list(r.get("words") or []):
                    if w.lower() not in [x.lower() for x in required]:
                        required.append(w)
        found = [k.text for k in kws if sum(res[k.text]["fields"].values())]
        missing = [w for w in required if not sum(res[by_text[w.lower()].text]["fields"].values())]
        weak = [w for w in required if w not in missing and not (res[by_text[w.lower()].text]["fields"]["title"]
                                                                 or res[by_text[w.lower()].text]["fields"]["h1"])]
        total_hits = sum(res[k]["exact"] + res[k]["variant"] for k in res)
        if required:
            status = ("Nedostaje: " + ", ".join(missing)) if missing else \
                     ("Upozorenje: nije u Title/H1 — " + ", ".join(weak)) if weak else "OK: sve tražene reči"
        else:
            status = "Info: nema pravila za stranicu" if not found else "OK"
        page_rows.append({"url": p["url"], "res": res, "words": words, "required": required, "missing": missing,
                          "weak": weak, "found": found, "status": status,
                          "density": round(100 * total_hits / words, 2) if words else 0})
        for k in kws:
            r = res[k.text]
            hits = sum(r["fields"].values())
            if hits:
                s = per_kw[k.text]
                s["pages"] += 1
                s["title"] += bool(r["fields"]["title"])
                s["h1"] += bool(r["fields"]["h1"])
                s["total"] += r["exact"] + r["variant"]
                s["forms"].update(r["forms"])
                s["urls"].append(p["url"])
    rules = [{"page": r["page"], "words": fluxio_kw_list(r.get("words") or []), "matched": rule_hits[i]}
             for i, r in enumerate(cfg["pages"])]
    summary = [{"kw": k, **per_kw[k.text]} for k in kws]
    return {"keywords": kws, "pages": page_rows, "summary": summary, "rules": rules, "n": len(page_rows)}


# ---------------------------------------------------------------------------
# Označavanje (HTML)
# ---------------------------------------------------------------------------

def fluxio_kw_mark(text, keywords, variants=True):
    """HTML teksta sa označenim rečima: tačan oblik = podebljano na boji reči, drugi oblik = podvučeno na boji."""
    import html
    hits = fluxio_kw_find(text, keywords, variants)
    if not hits:
        return html.escape(text)
    out, pos = [], 0
    for s, e, kw, exact in hits:
        out.append(html.escape(text[pos:s]))
        frag = html.escape(text[s:e])
        style = f"background-color:{kw.color};color:#12151a;" + ("font-weight:bold;" if exact else "text-decoration:underline;")
        out.append(f"<span style='{style}'>{frag}</span>")
        pos = e
    out.append(html.escape(text[pos:]))
    return "".join(out)


# ---------------------------------------------------------------------------
# Izveštaj
# ---------------------------------------------------------------------------

def fluxio_kw_report_html(pages, project, pdf=False, max_rows=None):
    """Odeljak „Ključne reči i sadržaj“ za izveštaj ('' ako nema podešenih reči)."""
    import html
    if not fluxio_kw_has(project):
        return ""
    res = fluxio_kw_analyze(pages, fluxio_kw_config(project))
    if not res["n"]:
        return ""
    e = html.escape
    n = res["n"]
    lim = max_rows or (25 if pdf else 40)
    h = ["<h2>Ključne reči i sadržaj</h2>",
         f"<p>Provereno je da li se ključne reči pojavljuju na {n} stranica — u naslovu (Title), opisu, H naslovima, tekstu, "
         "ALT opisima slika i adresi stranice, uključujući i druge oblike reči (jednina/množina, padeži).</p>"]
    h.append("<table class='data' cellspacing='0' cellpadding='5' width='100%'><tr>"
             + "".join(f"<th bgcolor='#12151a'><font color='#ffffff'>{c}</font></th>"
                       for c in ("Ključna reč", "Stranica", "U Title", "U H1", "Pojavljivanja", "Oblici")) + "</tr>")
    for s in res["summary"]:
        col = "#e0464c" if not s["pages"] else "#1d222b"
        forms = ", ".join(f for f, _ in s["forms"].most_common(4))
        h.append(f"<tr><td><b style='color:{col}'>{e(s['kw'].text)}</b></td><td>{s['pages']} / {n}</td><td>{s['title']}</td>"
                 f"<td>{s['h1']}</td><td>{s['total']}</td><td class='muted'>{e(forms)}</td></tr>")
    h.append("</table>")
    req = [p for p in res["pages"] if p["required"]]
    if req:
        bad = [p for p in req if p["missing"] or p["weak"]]
        h.append(f"<h3>Stranice sa zadatim rečima</h3><p>Pravila pokrivaju {len(req)} stranica; "
                 f"{sum(1 for p in req if p['missing'])} nemaju sve tražene reči, a na "
                 f"{sum(1 for p in req if p['weak'] and not p['missing'])} reči postoje u tekstu, ali ne i u naslovu (Title) ili H1.</p>")
        rows = sorted(req, key=lambda p: (not p["missing"], not p["weak"]))[:lim]
        h.append("<table class='data' cellspacing='0' cellpadding='5' width='100%'><tr>"
                 + "".join(f"<th bgcolor='#12151a'><font color='#ffffff'>{c}</font></th>"
                           for c in ("Stranica", "Tražene reči", "Nedostaju", "Nisu u Title/H1")) + "</tr>")
        for p in rows:
            h.append(f"<tr><td class='url'>{e(p['url'])}</td><td>{e(', '.join(p['required']))}</td>"
                     f"<td><b style='color:#e0464c'>{e(', '.join(p['missing']))}</b></td>"
                     f"<td style='color:#c98400'>{e(', '.join(p['weak']))}</td></tr>")
        h.append("</table>")
        if not bad:
            h.append("<p>Sve stranice sa pravilima sadrže tražene reči u naslovu ili H1.</p>")
    unmatched = [r for r in res["rules"] if not r["matched"]]
    if unmatched:
        h.append("<p class='muted'>Pravila za koja nije pronađena analizirana stranica: "
                 + ", ".join(e(r["page"]) for r in unmatched[:10]) + ".</p>")
    return "".join(h)


# ---------------------------------------------------------------------------
# Šablon (.fxkw)
# ---------------------------------------------------------------------------

def fluxio_kw_template_save(path, cfg, name="", site=""):
    data = {"app": "fluxio-seo-checker", "type": "keywords", "version": FLUXIO_KW_VERSION, "name": name, "site": site,
            "global": cfg.get("global") or [], "pages": cfg.get("pages") or [], "variants": cfg.get("variants", True)}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def fluxio_kw_template_load(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("type") != "keywords":
        raise ValueError("Fajl nije šablon ključnih reči (.fxkw).")
    return {"global": fluxio_kw_list(data.get("global") or []),
            "pages": [{"page": str(r.get("page", "")), "words": fluxio_kw_list(r.get("words") or [])}
                      for r in data.get("pages") or [] if r.get("page")],
            "variants": bool(data.get("variants", True))}
