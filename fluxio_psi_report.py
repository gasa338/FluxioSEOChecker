"""
fluxIO systems — Google PageSpeed (Lighthouse) u dokumentima za klijenta. Bez GUI-ja.

  fluxio_psi_summary(vitals, domain)      — zbir testova jednog sajta: proseci po uređaju, Core Web Vitals,
                                            preporuke spojene preko svih stranica (ušteda, broj stranica), neispunjene provere
  fluxio_psi_html(summary, mode, …)       — HTML odeljak:  "overview"  (generalni pregled sajta),
                                                          "technical" (tehnička specifikacija / izveštaj izrade),
                                                          "offer"     (ponuda — „šta smo primetili“, jezikom vlasnika sajta)
  fluxio_psi_offer_items(summary)         — preporuke → stavke ponude (paket, stavka, sati, osnov)
"""
from urllib.parse import urlparse

from fluxio_report import fluxio_e, fluxio_th

FLUXIO_PSI_DEVICES = ("Mobilni", "Desktop")
FLUXIO_PSI_SCORE_COLS = (("Performanse", "Performanse"), ("Pristupačnost", "Pristupačnost"),
                         ("Najbolje prakse", "Najbolje prakse"), ("SEO (Lighthouse)", "SEO"))
FLUXIO_PSI_CAT_NAMES = {"accessibility": "Pristupačnost", "best-practices": "Najbolje prakse", "seo": "SEO (Lighthouse)"}

# Preporuka (ključne reči u ID-u Lighthouse provere) → stavka ponude
# (ključevi, prioritet, paket, stavka, sati osnova, sati po stranici, max stranica, objašnjenje za vlasnika sajta)
FLUXIO_PSI_TASKS = [
    (("render-blocking",), "Mora", "Optimizacija brzine", "Uklanjanje resursa koji blokiraju prikaz (defer/async, kritični CSS)",
     3, 0.2, 10, "stranica čeka CSS i JavaScript fajlove pre nego što išta prikaže"),
    (("image-delivery", "uses-optimized-images", "modern-image-formats", "uses-responsive-images", "offscreen-images",
      "efficient-animated-content"), "Treba", "Optimizacija brzine",
     "Optimizacija slika za brzinu (kompresija, WebP/AVIF, prave dimenzije, lazy loading)", 2, 0.25, 20,
     "slike su veće nego što je potrebno za prikaz"),
    (("unused-javascript", "legacy-javascript", "unminified-javascript", "duplicated-javascript", "mainthread-work",
      "bootup-time", "third-part"), "Treba", "Optimizacija brzine",
     "Smanjenje i odlaganje JavaScript-a (nekorišćen kod, minifikacija, skripte trećih strana)", 3, 0.2, 10,
     "telefon troši previše vremena na izvršavanje JavaScript-a, pa stranica kasno reaguje na dodir"),
    (("unused-css", "unminified-css"), "Treba", "Optimizacija brzine", "Čišćenje i minifikacija CSS-a", 2, 0.1, 10,
     "učitava se mnogo stilova koji se na stranici ne koriste"),
    (("cache-insight", "uses-long-cache-ttl"), "Treba", "Optimizacija brzine",
     "Podešavanje keširanja statičkih fajlova (Cache-Control, CDN)", 1.5, 0, 0,
     "posetilac pri svakoj poseti ponovo preuzima iste fajlove"),
    (("document-latency", "server-response-time", "redirects", "uses-text-compression"), "Mora", "Optimizacija brzine",
     "Ubrzanje odgovora servera (keširanje stranica, kompresija, bez suvišnih preusmerenja)", 3, 0, 0,
     "server sporo šalje prvu verziju stranice"),
    (("font-display", "font-"), "Može", "Optimizacija brzine", "Optimizacija učitavanja fontova (font-display, preload)", 1, 0, 0,
     "tekst se kasno pojavljuje dok se fontovi učitavaju"),
    (("lcp-discovery", "lcp-breakdown", "prioritize-lcp", "lcp-lazy", "preload-lcp"), "Treba", "Optimizacija brzine",
     "Ubrzanje glavnog elementa stranice (LCP: preload, prioritet, bez lazy loading-a iznad pregiba)", 1.5, 0.1, 10,
     "najveći element na ekranu (naslovna slika/naslov) se kasno prikazuje"),
    (("layout-shift", "cls-culprits", "unsized-images", "non-composited"), "Treba", "Optimizacija brzine",
     "Stabilnost prikaza (CLS): dimenzije slika i rezervisan prostor za reklame/ugradnje", 1.5, 0.1, 10,
     "sadržaj „skače“ dok se stranica učitava"),
    (("dom-size",), "Može", "Optimizacija brzine", "Smanjenje složenosti stranice (DOM)", 2, 0, 0,
     "stranica ima previše HTML elemenata, što usporava prikaz na slabijim telefonima"),
]
# PageSpeed stavka pokriva isti posao kao stavke iz osnovne analize (fluxio_offer.FLUXIO_OFFER_RULES) → te se ne dupliraju
FLUXIO_PSI_COVERS = {
    "render-blocking": ("render_blocking",),
    "image-delivery": ("img_format", "img_critical", "img_heavy"),
    "unused-javascript": ("asset_heavy",),
    "document-latency": ("slow_server", "no_compression"),
    "layout-shift": ("img_dimensions",),
}
FLUXIO_PSI_FAIL_TASKS = {
    "accessibility": ("Treba", "Pristupačnost", "Ispravke pristupačnosti po Google Lighthouse-u (kontrast, alt, labele, ARIA)", 0.5),
    "best-practices": ("Treba", "Tehnička sanacija", "Ispravke „najboljih praksi“ po Lighthouse-u (konzola, zastarele biblioteke, bezbednost)", 0.5),
    "seo": ("Treba", "On-page optimizacija", "Ispravke tehničkog SEO-a po Lighthouse-u", 0.5),
}


def fluxio_psi_color(score):
    """Lighthouse boje: 90–100 zeleno, 50–89 narandžasto, 0–49 crveno."""
    if not isinstance(score, (int, float)):
        return "#677080"
    return "#12a06c" if score >= 90 else "#c98400" if score >= 50 else "#e0464c"


def fluxio_psi_base(url):
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}" if p.netloc else ""


def fluxio_avg(vals):
    vals = [v for v in vals if isinstance(v, (int, float))]
    return round(sum(vals) / len(vals)) if vals else None


def fluxio_median(vals):
    vals = sorted(v for v in vals if isinstance(v, (int, float)))
    return vals[len(vals) // 2] if vals else None


def fluxio_psi_summary(vitals, domain=None):
    """Zbir PageSpeed testova za domen (None = svi). Vraća None ako nema nijednog uspešnog testa."""
    rows = [v for v in vitals or [] if v.get("Status") == "OK" and (not domain or fluxio_psi_base(v["URL"]) == domain.rstrip("/"))]
    errors = [v for v in vitals or [] if v.get("Status", "OK") != "OK" and (not domain or fluxio_psi_base(v["URL"]) == domain.rstrip("/"))]
    if not rows:
        return None
    dev = {}
    for d in FLUXIO_PSI_DEVICES:
        rs = [r for r in rows if r.get("Strategija") == d]
        if not rs:
            continue
        metr = lambda k: [(r.get("_metrics") or {}).get(k) for r in rs]
        field = next((r for r in rs if (r.get("_field") or {}).get("LCP") is not None), None)
        dev[d] = {"n": len(rs), "rows": rs,
                  "scores": {col: fluxio_avg([r.get(col) for r in rs]) for col, _ in FLUXIO_PSI_SCORE_COLS},
                  "cwv_pass": sum(1 for r in rs if r.get("CWV ocena") == "Prolazi"),
                  "cwv_fail": sum(1 for r in rs if r.get("CWV ocena") == "Ne prolazi"),
                  "cwv_none": sum(1 for r in rs if r.get("CWV ocena") in (None, "", "Nema podataka")),
                  "lab": {k: fluxio_median(metr(k)) for k in ("LCP", "CLS", "TBT", "FCP", "SI")},
                  "field": (field or {}).get("_field") or {}, "field_src": (field or {}).get("Field izvor", ""),
                  "worst": sorted(rs, key=lambda r: r.get("Performanse") if isinstance(r.get("Performanse"), int) else 101)[:5]}
    opps = {}
    for r in rows:
        for o in r.get("_opps") or []:
            if not (o.get("ms") or o.get("kb") or (o.get("score") is not None and o["score"] < 0.5)):
                continue
            g = opps.setdefault(o["id"], {"id": o["id"], "title": o["title"], "desc": o.get("desc", ""), "pages": set(),
                                          "ms": 0, "max_ms": 0, "kb": 0, "devices": set(), "urls": []})
            g["pages"].add(r["URL"])
            g["devices"].add(r.get("Strategija", ""))
            g["ms"] += o.get("ms") or 0
            g["max_ms"] = max(g["max_ms"], o.get("ms") or 0)
            g["kb"] += o.get("kb") or 0
            for u in o.get("urls") or []:
                if u not in g["urls"] and len(g["urls"]) < 6:
                    g["urls"].append(u)
    opp_list = sorted(opps.values(), key=lambda g: (-g["max_ms"], -len(g["pages"]), -g["kb"]))
    fails = {}
    for r in rows:
        for cat, lst in (r.get("_fails") or {}).items():
            for f in lst:
                g = fails.setdefault(cat, {}).setdefault(f["id"], {"title": f["title"], "pages": set()})
                g["pages"].add(r["URL"])
    tested = sorted(r.get("_tested", "") for r in rows if r.get("_tested"))
    return {"rows": rows, "errors": errors, "devices": dev, "opps": opp_list, "fails": fails,
            "pages": sorted({r["URL"] for r in rows}), "lh": next((r.get("_lh") for r in rows if r.get("_lh")), ""),
            "tested": (tested[0][:10], tested[-1][:10]) if tested else ("", "")}


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

def fluxio_score_cell(v):
    return f"<td align='center'><b style='color:{fluxio_psi_color(v)}'>{'' if v is None else fluxio_e(v)}</b></td>"


def fluxio_fmt_ms(ms):
    if not ms:
        return ""
    return f"{ms / 1000:.1f} s" if ms >= 1000 else f"{int(ms)} ms"


def fluxio_fmt_saving(g):
    parts = []
    if g.get("max_ms"):
        parts.append(f"do {fluxio_fmt_ms(g['max_ms'])}")
    if g.get("kb"):
        parts.append(f"{g['kb'] / 1024:.1f} MB" if g["kb"] >= 1024 else f"{int(g['kb'])} KB")
    return " · ".join(parts) or "—"


def fluxio_vital_text(name, value):
    from fluxio_pagespeed import fluxio_vital
    return fluxio_vital(name, value) if value is not None else "—"


def fluxio_vital_cell(name, value):
    from fluxio_pagespeed import fluxio_vital_level
    lvl = fluxio_vital_level(name, value)
    col = {"good": "#12a06c", "ni": "#c98400", "poor": "#e0464c"}.get(lvl, "#677080")
    txt = fluxio_vital_text(name, value).split(" · ")[-1]
    return f"<td><span style='color:{col}'><b>{fluxio_e(txt)}</b></span></td>"


def fluxio_psi_scores_table(s):
    h = ["<table class='data' cellspacing='0' cellpadding='6' width='100%'>"
         + fluxio_th(["Uređaj", "Performanse", "Pristupačnost", "Najbolje prakse", "SEO", "Core Web Vitals (stvarni korisnici)"],
                     {"Uređaj": 90})]
    for d, info in s["devices"].items():
        cw = ("Prolazi" if info["cwv_pass"] and not info["cwv_fail"] else "Ne prolazi" if info["cwv_fail"]
              else "Nema podataka (premalo poseta)")
        col = "#12a06c" if cw == "Prolazi" else "#e0464c" if cw == "Ne prolazi" else "#677080"
        detail = f" ({info['cwv_pass']} od {info['n']} str.)" if info["cwv_pass"] or info["cwv_fail"] else ""
        h.append(f"<tr><td><b>{d}</b><br><span class='muted' style='font-size:8pt'>{info['n']} str.</span></td>"
                 + "".join(fluxio_score_cell(info["scores"][col]) for col, _ in FLUXIO_PSI_SCORE_COLS)
                 + f"<td><b style='color:{col}'>{cw}</b>{detail}</td></tr>")
    h.append("</table>")
    return "".join(h)


def fluxio_psi_intro(s):
    m = s["devices"].get("Mobilni") or next(iter(s["devices"].values()))
    perf = m["scores"]["Performanse"]
    dev = "mobilnim telefonima" if "Mobilni" in s["devices"] else "računarima"
    verdict = ("odlična" if perf is not None and perf >= 90 else "zadovoljavajuća, ali ima prostora za napredak"
               if perf is not None and perf >= 50 else "slaba — posetioci čekaju predugo")
    return (f"Google PageSpeed Insights (Lighthouse) je testirao <b>{len(s['pages'])} {'stranicu' if len(s['pages']) == 1 else 'stranica'}</b>. "
            f"Prosečna ocena brzine na {dev} je <b style='color:{fluxio_psi_color(perf)}'>{perf if perf is not None else '—'}/100</b> — {verdict}. "
            f"Google koristi ove metrike (Core Web Vitals) kao jedan od signala za rangiranje, a posetioci češće odustaju od sporih stranica.")


def fluxio_psi_html(s, mode="overview", pdf=False, max_rows=None):
    """HTML odeljak o PageSpeed rezultatima. s = fluxio_psi_summary(...). Prazan string ako nema podataka."""
    if not s:
        return ""
    lim = lambda default: max_rows or default
    h = []
    a = h.append
    if mode == "offer":
        m = s["devices"].get("Mobilni") or next(iter(s["devices"].values()))
        perf = m["scores"]["Performanse"]
        a(f"<h3>Brzina po Google PageSpeed-u <span class='muted' style='font-size:9pt'>· mobilni {perf if perf is not None else '—'}/100</span></h3>")
        a(f"<p class='muted'>{fluxio_psi_intro(s)}</p><ul>")
        lcp = m["lab"].get("LCP")
        if lcp:
            a(f"<li><b>Glavni sadržaj se prikazuje za {lcp / 1000:.1f} s</b> (Google preporučuje do 2,5 s).</li>")
        for g in s["opps"][:4]:
            task = fluxio_psi_task(g["id"])
            why = task[7] if task else g["title"]
            a(f"<li><b>{fluxio_e(g['title'])}</b> — {fluxio_e(why)}"
              + (f" (moguća ušteda {fluxio_fmt_saving(g)})" if g['max_ms'] or g['kb'] else "") + ".</li>")
        a("</ul>")
        return "".join(h)

    a("<h2>Brzina i kvalitet po Google PageSpeed-u (Lighthouse)</h2>")
    a(f"<p>{fluxio_psi_intro(s)}</p>")
    a(fluxio_psi_scores_table(s))

    # Ključne metrike
    a("<h3>Ključne metrike (laboratorijski test, medijana)</h3><table class='data' cellspacing='0' cellpadding='6' width='100%'>"
      + fluxio_th(["Uređaj", "LCP — glavni sadržaj", "CLS — stabilnost", "TBT — blokiranje", "FCP — prvi prikaz", "Speed Index"]))
    for d, info in s["devices"].items():
        lab = info["lab"]
        a(f"<tr><td><b>{d}</b></td>" + fluxio_vital_cell("LCP", lab["LCP"]) + fluxio_vital_cell("CLS", lab["CLS"])
          + fluxio_vital_cell("TBT", lab["TBT"]) + fluxio_vital_cell("FCP", lab["FCP"]) + fluxio_vital_cell("SI", lab["SI"]) + "</tr>")
    a("</table>")
    if mode == "technical":
        fields = [(d, info) for d, info in s["devices"].items() if info["field"].get("LCP") is not None]
        if fields:
            a("<h3>Stvarni korisnici (Chrome UX Report, 75. percentil, poslednjih 28 dana)</h3>"
              "<table class='data' cellspacing='0' cellpadding='6' width='100%'>"
              + fluxio_th(["Uređaj", "LCP", "CLS", "INP", "Izvor"]))
            for d, info in fields:
                f = info["field"]
                a(f"<tr><td><b>{d}</b></td>" + fluxio_vital_cell("LCP", f.get("LCP")) + fluxio_vital_cell("CLS", f.get("CLS"))
                  + fluxio_vital_cell("INP", f.get("INP")) + f"<td class='muted'>{fluxio_e(info['field_src'])}</td></tr>")
            a("</table>")
        else:
            a("<p class='muted'>Za ovaj sajt Google nema podatke stvarnih korisnika (Chrome UX Report) — sajt ima premalo poseta "
              "iz Chrome-a; ocena se zasniva na laboratorijskom testu.</p>")
        a("<p class='muted' style='font-size:8pt'>Pragovi (Google): LCP dobro ≤ 2,5 s, loše &gt; 4 s · CLS dobro ≤ 0,1, loše &gt; 0,25 · "
          "INP dobro ≤ 200 ms, loše &gt; 500 ms · TBT dobro ≤ 200 ms · FCP dobro ≤ 1,8 s.</p>")

    # Preporuke
    if s["opps"]:
        n = lim(8 if mode == "overview" else 25)
        a("<h3>Najveće mogućnosti za ubrzanje</h3><p class='muted'>Procena uštede je Google-ova (Lighthouse) — koliko bi brže "
          "stranica mogla da se prikaže kada se preporuka sprovede.</p><table class='data' cellspacing='0' cellpadding='6' width='100%'>"
          + fluxio_th(["Preporuka", "Stranica", "Moguća ušteda"], {"Stranica": 70, "Moguća ušteda": 140}))
        for g in s["opps"][:n]:
            extra = ""
            if mode == "technical":
                if g["desc"]:
                    extra += f"<br><span class='muted' style='font-size:8pt'>{fluxio_e(g['desc'][:260])}</span>"
                if g["urls"]:
                    extra += "<br>" + "<br>".join(f"<span class='url'>{fluxio_e(u)}</span>" for u in g["urls"][:3 if pdf else 4])
            a(f"<tr><td><b>{fluxio_e(g['title'])}</b>{extra}</td><td align='center'>{len(g['pages'])}</td>"
              f"<td>{fluxio_e(fluxio_fmt_saving(g))}</td></tr>")
        a("</table>")

    # Po stranicama
    rows = sorted(s["rows"], key=lambda r: (r.get("Performanse") if isinstance(r.get("Performanse"), int) else 101))
    n = lim(10 if mode == "overview" else 60)
    a("<h3>Rezultati po stranicama</h3><table class='data' cellspacing='0' cellpadding='5' width='100%'>"
      + fluxio_th(["Stranica", "Uređaj", "Perf.", "Prist.", "Prakse", "SEO", "LCP", "CLS", "TBT"],
                  {"Uređaj": 60, "Perf.": 40, "Prist.": 40, "Prakse": 44, "SEO": 36}))
    for r in rows[:n]:
        m = r.get("_metrics") or {}
        a(f"<tr><td class='url'>{fluxio_e(r['URL'])}</td><td>{fluxio_e(r.get('Strategija'))}</td>"
          + "".join(fluxio_score_cell(r.get(col)) for col, _ in FLUXIO_PSI_SCORE_COLS)
          + fluxio_vital_cell("LCP", m.get("LCP")) + fluxio_vital_cell("CLS", m.get("CLS")) + fluxio_vital_cell("TBT", m.get("TBT")) + "</tr>")
    a("</table>")
    if len(rows) > n:
        a(f"<p class='muted'>Prikazano {n} od {len(rows)} testova (najslabiji prvo).</p>")

    if mode == "technical" and s["fails"]:
        a("<h3>Neispunjene Lighthouse provere</h3>")
        for cat, items in s["fails"].items():
            lst = sorted(items.values(), key=lambda g: -len(g["pages"]))
            a(f"<p><b>{FLUXIO_PSI_CAT_NAMES.get(cat, cat)}</b> ({len(lst)})</p><ul>"
              + "".join(f"<li>{fluxio_e(g['title'])} <span class='muted'>— {len(g['pages'])} str.</span></li>" for g in lst[:lim(15)])
              + "</ul>")
    if mode == "technical":
        first, last = s["tested"]
        when = first if first == last else f"{first} – {last}"
        a(f"<p class='muted' style='font-size:8pt'>Metodologija: Google PageSpeed Insights API v5, Lighthouse {fluxio_e(s['lh'])}; "
          f"mobilni test emulira telefon srednje klase na sporijoj 4G mreži, desktop test računar na brzoj vezi. "
          f"Datum testa: {fluxio_e(when)}. Rezultati laboratorijskog testa mogu varirati ±5–10 poena između merenja.</p>")
    if s["errors"]:
        a(f"<p class='muted'>Test nije uspeo za {len(s['errors'])} stranica/uređaja (Google nije mogao da učita stranicu ili je "
          "dostignuto ograničenje testova).</p>")
    return "".join(h)


# ---------------------------------------------------------------------------
# Ponuda
# ---------------------------------------------------------------------------

def fluxio_psi_task(audit_id):
    for t in FLUXIO_PSI_TASKS:
        if any(k in audit_id for k in t[0]):
            return t
    return None


def fluxio_psi_offer_items(s):
    """Preporuke i neispunjene provere → stavke ponude (isti oblik kao fluxio_offer.fluxio_offer_items)."""
    from fluxio_offer import fluxio_round_half
    if not s:
        return []
    items, by_task = [], {}
    for g in s["opps"]:
        t = fluxio_psi_task(g["id"])
        if not t:
            continue
        b = by_task.setdefault(t[3], {"t": t, "pages": set(), "titles": [], "max_ms": 0})
        b["pages"] |= g["pages"]
        b["max_ms"] = max(b["max_ms"], g["max_ms"])
        if g["title"] not in b["titles"]:
            b["titles"].append(g["title"])
    for task, b in by_task.items():
        _, prio, pkg, stavka, base, per, cap, _why = b["t"]
        if prio == "Mora" and b["max_ms"] < 300:
            prio = "Treba"                                     # mala ušteda → nije neophodno
        n = len(b["pages"])
        items.append({"ukljuceno": prio != "Može", "prioritet": prio, "paket": pkg, "stavka": stavka,
                      "sati": fluxio_round_half(base + per * min(n, cap or 0)),
                      "osnov": f"PageSpeed: {', '.join(b['titles'][:2])} ({n} str.)", "izvor": "pagespeed",
                      "covers": list(FLUXIO_PSI_COVERS.get(b["t"][0][0], ()))})
    for cat, fails in s["fails"].items():
        if cat not in FLUXIO_PSI_FAIL_TASKS or not fails:
            continue
        prio, pkg, stavka, per = FLUXIO_PSI_FAIL_TASKS[cat]
        items.append({"ukljuceno": False, "prioritet": "Može" if cat == "best-practices" else prio, "paket": pkg, "stavka": stavka,
                      "sati": fluxio_round_half(1 + per * min(len(fails), 10)),
                      "osnov": f"Lighthouse {FLUXIO_PSI_CAT_NAMES[cat]}: {len(fails)} neispunjenih provera", "izvor": "pagespeed"})
    return items
