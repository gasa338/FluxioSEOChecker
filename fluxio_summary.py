"""
fluxIO systems — zbirni (kumulativni) pregledi za ceo sajt: jedinstvene slike, asseti, linkovi,
vreme odziva, problemi i JavaScript konzola. Bez GUI-ja — koristi modul Zbirni pregled, Excel i izveštaji.
"""
import statistics
from collections import Counter

import fluxio_core as fc

FLUXIO_SUM_TABS = [
    ("issues", "Problemi (zbir)"), ("images", "Sve slike"), ("assets", "Svi asseti"),
    ("speed", "Vreme odziva"), ("links", "Svi linkovi"), ("console", "JS konzola"),
]

FLUXIO_SUM_COLUMNS = {
    "issues": ["Prioritet", "Oblast", "Problem", "Stranica", "% stranica", "Preporuka", "Primer URL"],
    "images": ["Slika", "Tip", "Stranica", "Primer stranice", "ALT varijante", "ALT status", "HTTP status",
               "Veličina (KB)", "Veličina status", "Format", "Optimizovan", "Stvarne dimenzije", "Status"],
    "assets": ["Asset", "Tip", "Host", "Stranica", "Učitavanje", "HTTP status", "Veličina (KB)",
               "Ukupno preneto (KB)", "Content-Type", "Status"],
    "speed": ["URL", "Status", "TTFB (ms)", "Vreme (ms)", "Ocena odziva", "HTML (KB)", "Težina stranice (KB)",
              "Broj zahteva", "DOMContentLoaded (ms)", "Load (ms)", "JS greške", "Platforma"],
    "links": ["Href", "Tip", "Stranica", "Anchor varijante", "Nofollow", "Oblast", "Status"],
    "console": ["URL", "Nivo", "Poruka", "Izvor", "Linija"],
}

FLUXIO_SPEED_LIMITS = (600, 1500)   # TTFB / odziv: do 600 ms dobro, do 1500 ms prihvatljivo


def fluxio_sum_issues(pages, robots, vitals):
    import fluxio_report as fr
    n = max(1, len([p for p in pages if p.get("meta")]))
    rows = []
    for i in fr.fluxio_site_issues(pages, robots, vitals):
        rows.append({"Prioritet": i["sev"], "Oblast": i["cat"],
                     "Problem": i["title"], "Stranica": i["count"], "% stranica": round(100 * i["count"] / n),
                     "Preporuka": i["fix"], "Primer URL": i["urls"][0] if i["urls"] else ""})
    return rows


def fluxio_sum_images(pages):
    agg = {}
    for p in pages:
        for r in p.get("images", []):
            u = r.get("Slika", "")
            if not u or u.startswith("data:"):
                continue
            a = agg.setdefault(u, {"row": r, "pages": set(), "types": set(), "alts": Counter(), "alt_st": Counter()})
            a["pages"].add(p["url"])
            a["types"].add(r.get("Tip", ""))
            if r.get("Tip") == "IMG":
                a["alts"][r.get("ALT", "") or "(prazno)"] += 1
            a["alt_st"][r.get("ALT status", "")] += 1
    rows = []
    for u, a in agg.items():
        r = a["row"]
        alt_status = next((s for s in ("Nema alt", "Generički alt") if a["alt_st"].get(s)), a["alt_st"].most_common(1)[0][0])
        status = ("Greška: ne učitava se" if isinstance(r.get("HTTP status"), int) and r["HTTP status"] >= 400 else
                  r.get("Veličina status") if str(r.get("Veličina status", "")).startswith(("Kritično", "Upozorenje")) else
                  "Upozorenje: nema alt na nekoj stranici" if a["alt_st"].get("Nema alt") else "OK")
        rows.append({"Slika": u, "Tip": ", ".join(sorted(a["types"])), "Stranica": len(a["pages"]),
                     "Primer stranice": next(iter(a["pages"])),
                     "ALT varijante": " | ".join(f"{k} ({v})" for k, v in a["alts"].most_common(4)),
                     "ALT status": alt_status, "HTTP status": r.get("HTTP status", ""),
                     "Veličina (KB)": r.get("Veličina (KB)", ""), "Veličina status": r.get("Veličina status", ""),
                     "Format": r.get("Format", ""), "Optimizovan": r.get("Optimizovan", ""),
                     "Stvarne dimenzije": r.get("Stvarne dimenzije", ""), "Status": status})
    rows.sort(key=lambda x: -(x["Veličina (KB)"] if isinstance(x["Veličina (KB)"], (int, float)) else 0))
    return rows


def fluxio_sum_assets(pages):
    agg = {}
    for p in pages:
        for r in p.get("assets", []):
            key = (r.get("Asset"), r.get("Tip"))
            a = agg.setdefault(key, {"row": r, "pages": set(), "loads": Counter()})
            a["pages"].add(p["url"])
            a["loads"][r.get("Učitavanje", "")] += 1
    rows = []
    for (u, tip), a in agg.items():
        r = a["row"]
        kb = r.get("Veličina (KB)", "")
        rows.append({"Asset": u, "Tip": tip, "Host": r.get("Host", ""), "Stranica": len(a["pages"]),
                     "Učitavanje": a["loads"].most_common(1)[0][0], "HTTP status": r.get("HTTP status", ""),
                     "Veličina (KB)": kb,
                     "Ukupno preneto (KB)": round(kb * len(a["pages"]), 1) if isinstance(kb, (int, float)) else "",
                     "Content-Type": r.get("Content-Type", ""), "Status": r.get("Status", "")})
    rows.sort(key=lambda x: -(x["Ukupno preneto (KB)"] if isinstance(x["Ukupno preneto (KB)"], (int, float)) else 0))
    return rows


def fluxio_speed_label(ms):
    if not isinstance(ms, (int, float)):
        return ""
    good, ok = FLUXIO_SPEED_LIMITS
    return "Dobro" if ms <= good else "Upozorenje: sporije" if ms <= ok else "Loše: sporo"


def fluxio_sum_speed(pages):
    rows = []
    for p in pages:
        if not p.get("meta"):
            continue
        m = p["meta"][0]
        rd = p.get("render") or {}
        rows.append({"URL": m["URL"], "Status": m.get("Status", ""), "TTFB (ms)": m.get("TTFB (ms)", ""),
                     "Vreme (ms)": m.get("Vreme (ms)", ""), "Ocena odziva": fluxio_speed_label(m.get("TTFB (ms)", m.get("Vreme (ms)"))),
                     "HTML (KB)": m.get("HTML (KB)", ""), "Težina stranice (KB)": m.get("Težina stranice (KB)", ""),
                     "Broj zahteva": m.get("Broj zahteva", ""), "DOMContentLoaded (ms)": rd.get("dcl", ""),
                     "Load (ms)": rd.get("load", ""),
                     "JS greške": sum(1 for c in p.get("console", []) if c.get("Nivo") == "Greška") if p.get("render") else "",
                     "Platforma": m.get("Platforma", "")})
    rows.sort(key=lambda x: -(x["Vreme (ms)"] if isinstance(x["Vreme (ms)"], (int, float)) else 0))
    return rows


def fluxio_speed_stats(pages):
    vals = sorted(p["meta"][0]["Vreme (ms)"] for p in pages if p.get("meta") and isinstance(p["meta"][0].get("Vreme (ms)"), int))
    ttfb = sorted(p["meta"][0]["TTFB (ms)"] for p in pages if p.get("meta") and isinstance(p["meta"][0].get("TTFB (ms)"), int))
    if not vals:
        return {}

    def pct(arr, q):
        return arr[min(len(arr) - 1, int(round(q * (len(arr) - 1))))] if arr else 0
    return {"n": len(vals), "min": vals[0], "avg": round(statistics.mean(vals)), "median": round(statistics.median(vals)),
            "p90": pct(vals, 0.9), "max": vals[-1], "ttfb_avg": round(statistics.mean(ttfb)) if ttfb else 0,
            "ttfb_p90": pct(ttfb, 0.9), "slow": sum(1 for v in vals if v > FLUXIO_SPEED_LIMITS[1])}


def fluxio_sum_links(pages):
    agg = {}
    for p in pages:
        for r in p.get("links", []):
            href = r.get("Href") or "(bez href)"
            a = agg.setdefault(href, {"row": r, "pages": set(), "anchors": Counter(), "nofollow": 0, "areas": Counter(), "bad": 0})
            a["pages"].add(p["url"])
            a["anchors"][r.get("Anchor tekst", "") or "(prazno)"] += 1
            a["nofollow"] += r.get("Nofollow") == "Da"
            a["areas"][r.get("Oblast", "")] += 1
            a["bad"] += str(r.get("Status", "")).startswith("Upozorenje")
    rows = []
    for href, a in agg.items():
        rows.append({"Href": href, "Tip": a["row"].get("Tip", ""), "Stranica": len(a["pages"]),
                     "Anchor varijante": " | ".join(f"{k} ({v})" for k, v in a["anchors"].most_common(4)),
                     "Nofollow": f"Da ({a['nofollow']})" if a["nofollow"] else "Ne",
                     "Oblast": ", ".join(k for k, _ in a["areas"].most_common()),
                     "Status": f"Upozorenje: {a['bad']} problematičnih anchora" if a["bad"] else "OK"})
    rows.sort(key=lambda x: -x["Stranica"])
    return rows


def fluxio_sum_console(pages):
    return [c for p in pages for c in p.get("console", [])]


def fluxio_summary(key, pages, robots=None, vitals=None):
    if key == "issues":
        return fluxio_sum_issues(pages, robots or {}, vitals or [])
    return {"images": fluxio_sum_images, "assets": fluxio_sum_assets, "speed": fluxio_sum_speed,
            "links": fluxio_sum_links, "console": fluxio_sum_console}[key](pages)
