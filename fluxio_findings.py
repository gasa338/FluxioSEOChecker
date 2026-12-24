"""
fluxIO systems — NALAZI: svi problemi, upozorenja i informacije sa jednog mesta (bez GUI-ja).

Spaja SEO nalaze (fluxio_report.fluxio_site_issues) i provere kvaliteta izrade (fluxio_quality) u jednu listu,
grupisanu po kategorijama, sa objašnjenjem, rešenjem, standardom i pogođenim stranicama (uz napomenu po stranici).
Koriste je: desni panel „Nalazi“ (Analiza sajta), modul „Nalazi“ u centru i analiza pojedinačne stranice.
"""
import html

import fluxio_report as fr

# redosled kategorija u panelu (SEO „Performanse“ i kvalitet „Brzina i performanse“ su jedna kategorija)
FLUXIO_F_CATS = ["Indeksiranje", "Sadržaj i meta", "Slike i mediji", "Brzina i performanse", "Tehnička podešavanja",
                 "Bezbednost", "Server i HTTPS", "Pristupačnost (WCAG 2.1)", "Kvalitet koda i standardi", "Mobilni prikaz",
                 "Dizajn i kod"]
FLUXIO_F_CAT_ALIAS = {"Performanse": "Brzina i performanse"}
FLUXIO_F_SEV = ["Kritično", "Upozorenje", "Info"]
FLUXIO_F_LEVEL = {"Kritično": "error", "Upozorenje": "warning", "Info": "info"}
FLUXIO_F_COLORS = {"Kritično": "#e0464c", "Upozorenje": "#c98400", "Info": "#3e63dd"}


def fluxio_findings(pages, site=None, vitals=None, robots=None):
    """Lista nalaza: {key, src, cat, sev, title, why, fix, std, urls, count, notes{url: napomena}, value}."""
    import fluxio_quality as fq
    out = []
    if not pages:
        return out
    for i in fr.fluxio_site_issues(pages, robots or {}, vitals or []):
        out.append({"key": "seo:" + i["id"], "src": "SEO", "cat": FLUXIO_F_CAT_ALIAS.get(i["cat"], i["cat"]), "sev": i["sev"],
                    "title": i["title"], "why": i["why"], "fix": i["fix"], "std": "Google Search Central · SEO dobra praksa",
                    "urls": list(i["urls"]), "count": i["count"], "notes": {},
                    "value": f"{i['count']} od {i.get('base', len(pages))} stranica"})
    q = fq.fluxio_quality(pages, site or {}, vitals or [], robots or {})
    down = {"Kritično": "Upozorenje", "Upozorenje": "Upozorenje", "Info": "Info"}
    for r in q["checks"]:
        if r["status"] not in ("fail", "warn") or r["id"] == "srv.load":    # opterećenje već postoji kao SEO nalaz
            continue
        notes = {}
        for ex in r["examples"]:
            url, _, note = ex.partition(" — ")
            if note:
                notes[url.strip()] = note.strip()
        urls = [u for u in r["urls"] if u.startswith("http")]
        out.append({"key": "q:" + r["id"], "src": "Kvalitet izrade", "cat": fq.FLUXIO_Q_CAT_NAME[r["cat"]],
                    "sev": r["sev"] if r["status"] == "fail" else down[r["sev"]], "title": r["title"], "why": r["why"],
                    "fix": r["fix"], "std": r["std"], "urls": urls, "count": len(urls), "notes": notes, "value": r["value"]})
    order = {s: i for i, s in enumerate(FLUXIO_F_SEV)}
    out.sort(key=lambda f: (order[f["sev"]], -f["count"]))
    return out


def fluxio_findings_by_url(findings):
    idx = {}
    for f in findings:
        for u in f["urls"]:
            idx.setdefault(u, []).append(f)
    return idx


def fluxio_cat_order(cat):
    return FLUXIO_F_CATS.index(cat) if cat in FLUXIO_F_CATS else len(FLUXIO_F_CATS)


# ---------------------------------------------------------------------------
# HTML (panel objašnjenja i analiza stranice)
# ---------------------------------------------------------------------------

def fluxio_finding_html(f, muted="#677080"):
    e = html.escape
    col = FLUXIO_F_COLORS[f["sev"]]
    return (f"<p><b style='color:{col}'>{e(f['sev'])}</b> · {e(f['cat'])} · <span style='color:{muted}'>{e(f['src'])}</span></p>"
            f"<p><b>{e(f['title'])}</b><br><span style='color:{muted}'>Nalaz: {e(f['value'])}</span></p>"
            f"<p><b>Zašto je bitno</b><br>{e(f['why'])}</p>"
            f"<p><b>Kako se rešava</b><br>{e(f['fix'])}</p>"
            f"<p style='color:{muted}'>Standard: {e(f['std'])}</p>")


def fluxio_page_html(page, findings_for_page, muted="#677080"):
    """Analiza jedne stranice: ključni parametri + SVI nalazi za tu stranicu, po kategorijama, sa rešenjem."""
    e = html.escape
    m = page["meta"][0] if page.get("meta") else {}
    q = page.get("quality") or {}
    d = page.get("design") or {}
    facts = [("Status", m.get("Status", "")), ("Indeksabilnost", m.get("Indeksabilnost", "")), ("TTFB", f"{m.get('TTFB (ms)', '')} ms"),
             ("Učitavanje HTML-a", f"{m.get('Vreme (ms)', '')} ms"), ("Težina", f"{m.get('Težina stranice (KB)', '')} KB · {m.get('Broj zahteva', '')} zahteva"),
             ("Title", f"{m.get('Title', '')} ({m.get('Title dužina', '')})"), ("Description", f"{m.get('Description dužina', '')} znakova"),
             ("H1", m.get("H1 broj", "")), ("Reči", m.get("Broj reči", "")), ("Canonical", m.get("Canonical status", "")),
             ("DOM", q.get("dom_nodes", "")), ("Tekst / HTML", f"{d.get('text_ratio', '')}%" if d else ""),
             ("Framework", ", ".join(f["name"] for f in d.get("frameworks", [])) or ("Custom" if d else ""))]
    h = [f"<h3 style='margin:0 0 4px 0'>{e(page['url'])}</h3>",
         "<table cellspacing='0' cellpadding='3'>"]
    for i in range(0, len(facts), 3):
        h.append("<tr>" + "".join(f"<td style='color:{muted}'>{e(k)}</td><td style='padding-right:18px'><b>{e(str(v))}</b></td>"
                                  for k, v in facts[i:i + 3]) + "</tr>")
    h.append("</table>")
    if not findings_for_page:
        h.append("<p><b style='color:#12a06c'>Nema nalaza za ovu stranicu.</b></p>")
        return "".join(h)
    crit = sum(1 for f in findings_for_page if f["sev"] == "Kritično")
    warn = sum(1 for f in findings_for_page if f["sev"] == "Upozorenje")
    h.append(f"<p><b>{len(findings_for_page)} nalaza</b> na ovoj stranici: <b style='color:#e0464c'>{crit} kritičnih</b>, "
             f"<b style='color:#c98400'>{warn} upozorenja</b>, {len(findings_for_page) - crit - warn} informacija.</p>")
    by_cat = {}
    for f in findings_for_page:
        by_cat.setdefault(f["cat"], []).append(f)
    for cat in sorted(by_cat, key=fluxio_cat_order):
        h.append(f"<p style='margin:10px 0 2px 0'><b>{e(cat)}</b></p><table width='100%' cellspacing='0' cellpadding='4'>")
        for f in by_cat[cat]:
            note = f["notes"].get(page["url"], "")
            h.append(f"<tr><td width='90' style='color:{FLUXIO_F_COLORS[f['sev']]}'><b>{e(f['sev'])}</b></td>"
                     f"<td><b>{e(f['title'])}</b>{(' — ' + e(note)) if note else ''}"
                     f"<br><span style='color:{muted}'>Rešenje: {e(f['fix'])}</span></td></tr>")
        h.append("</table>")
    return "".join(h)
