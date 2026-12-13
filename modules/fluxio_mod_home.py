"""
fluxIO modul: Kontrolna tabla (Početna)
Pregled cele aplikacije i firme: ključni brojevi (SEO ocena, kvalitet izrade, stranice, projekti), grafikon brzine,
aktivnost, brza analiza i prečice ka izveštajima, nedavni projekti, firma i usluge.
Tekstovi o firmi: fluxio_config.FLUXIO_COMPANY_INFO · Okvir: ui/modules/home.ui (sadržaj se gradi ovde)
"""
import html
import os
import time

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                             QPushButton, QSizePolicy, QVBoxLayout, QWidget)

import fluxio_core as fc
from fluxio_config import FLUXIO_COMPANY_INFO, FLUXIO_SUPPORT_EMAIL, FLUXIO_TIERS, FLUXIO_WEBSITE
from fluxio_icons import fluxio_badge_pixmap, fluxio_icon
from fluxio_shared import (fluxio_activity_list, fluxio_color, fluxio_license, fluxio_open_url, fluxio_pages, fluxio_recent,
                           fluxio_recent_remove, fluxio_show_module, fluxio_status, fx)
from fluxio_widgets import FluxioArea, FluxioBars, fluxio_card

KEY = "home"
TITLE = "Kontrolna tabla"
AREA = "right"
DETAILS = False   # „Detalji reda“ se automatski sklanja dok je ovaj modul aktivan

# (ključ, naslov, ikonica, boja stubića)
FLUXIO_KPIS = [("seo", "SEO OCENA", "gauge", "accent"), ("quality", "KVALITET IZRADE", "shield", "accent2"),
               ("pages", "ANALIZIRANO STRANICA", "globe", "success"), ("projects", "PROJEKTI", "folder", "warning")]
FLUXIO_CHART_MODES = [("speed", "Odziv"), ("weight", "Težina"), ("requests", "Zahtevi")]


def fluxio_lbl(text="", role=None, wrap=False):
    l = QLabel(text)
    if role:
        l.setProperty("fxRole", role)
    l.setWordWrap(wrap)
    return l


def fluxio_btn(text, variant=None, slot=None, size="sm"):
    b = QPushButton(text)
    if variant:
        b.setProperty("fxVariant", variant)
    if size:
        b.setProperty("fxSize", size)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if slot:
        b.clicked.connect(slot)
    return b


# ---------------------------------------------------------------------------
# Izgled
# ---------------------------------------------------------------------------

def fluxio_setup(w):
    import fluxio_crawl_ctrl as ctrl
    lay = w.layHome
    w.cache_key = None
    w.chart_mode = fx["settings"].value("home/chart", "speed", str)

    # --- naslov + glavne akcije
    head = QHBoxLayout()
    tl = QVBoxLayout()
    tl.setSpacing(2)
    w.lblDashTitle = fluxio_lbl("Pregled", "dashTitle")
    w.lblDashSub = fluxio_lbl("", "dashSub", wrap=True)
    w.lblDashSub.setTextFormat(Qt.TextFormat.RichText)
    tl.addWidget(w.lblDashTitle)
    tl.addWidget(w.lblDashSub)
    head.addLayout(tl, 1)
    w.btnHomeOpen = fluxio_btn("Otvori projekat", "ghost", lambda: ctrl.fluxio_open_project())
    w.btnHomeNew = fluxio_btn("Nova analiza", "accent", ctrl.fluxio_new_project)
    w.btnHomeReport = fluxio_btn("Tehnički izveštaj", "ghost", lambda: fluxio_report("quality"))
    for b in (w.btnHomeReport, w.btnHomeOpen, w.btnHomeNew):
        head.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
    lay.addLayout(head)

    # --- KPI kartice
    kpis = QHBoxLayout()
    kpis.setSpacing(16)
    w.kpi = {}
    for key, title, icon, color in FLUXIO_KPIS:
        card = fluxio_card()
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 16, 18, 14)
        cl.setSpacing(2)
        top = QHBoxLayout()
        left = QVBoxLayout()
        left.setSpacing(2)
        left.addWidget(fluxio_lbl(title, "kpiLabel"))
        val = fluxio_lbl("—", "kpiValue")
        left.addWidget(val)
        top.addLayout(left, 1)
        badge = QLabel()
        badge.setFixedSize(40, 40)
        side = QVBoxLayout()
        side.setSpacing(4)
        side.addWidget(badge, 0, Qt.AlignmentFlag.AlignRight)
        delta = fluxio_lbl("", "kpiDelta")
        side.addWidget(delta, 0, Qt.AlignmentFlag.AlignRight)
        top.addLayout(side)
        cl.addLayout(top)
        sub = fluxio_lbl("", "kpiSub")
        cl.addWidget(sub)
        cl.addSpacing(8)
        bars = FluxioBars(color, 62)
        cl.addWidget(bars)
        kpis.addWidget(card, 1)
        w.kpi[key] = {"val": val, "sub": sub, "delta": delta, "bars": bars, "badge": badge, "icon": icon, "color": color}
        target = {"seo": "overview", "quality": "quality", "pages": "meta", "projects": None}[key]
        card.mousePressEvent = (lambda e, t=target: fluxio_show_module(t)) if target else (lambda e: ctrl.fluxio_open_project())
    w.rows = {"kpi": fluxio_row(kpis)}

    # --- grafikon + aktivnost
    row = QHBoxLayout()
    row.setSpacing(16)
    chart = fluxio_card()
    ch = QVBoxLayout(chart)
    ch.setContentsMargins(22, 18, 22, 14)
    hl = QHBoxLayout()
    tv = QVBoxLayout()
    tv.setSpacing(2)
    w.lblChartTitle = fluxio_lbl("Brzina sajta po stranicama", "cardTitle")
    w.lblChartSub = fluxio_lbl("", "kpiSub")
    tv.addWidget(w.lblChartTitle)
    tv.addWidget(w.lblChartSub)
    hl.addLayout(tv, 1)
    w.chips = {}
    for key, label in FLUXIO_CHART_MODES:
        b = fluxio_btn(label, "chip", lambda _, k=key: fluxio_chart_mode(w, k), size=None)
        b.setCheckable(True)
        hl.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
        w.chips[key] = b
    ch.addLayout(hl)
    w.chart = FluxioArea()
    ch.addWidget(w.chart, 1)
    row.addWidget(chart, 2)

    act = fluxio_card()
    al = QVBoxLayout(act)
    al.setContentsMargins(20, 18, 20, 16)
    al.setSpacing(10)
    ah = QHBoxLayout()
    ah.addWidget(fluxio_lbl("Aktivnost", "cardTitle"), 1)
    al.addLayout(ah)
    w.actHost = QVBoxLayout()
    w.actHost.setSpacing(12)
    al.addLayout(w.actHost)
    al.addStretch(1)
    al.addWidget(fluxio_btn("PRIKAŽI LOG", "ghost", lambda: fluxio_show_module("debug")))
    act.setMinimumWidth(300)
    row.addWidget(act, 1)
    w.rows["chart"] = fluxio_row(row)

    # --- brza analiza (CTA) + nedavni projekti
    row2 = QHBoxLayout()
    row2.setSpacing(16)
    cta = fluxio_card("fxCta", kind="cta")
    cl = QHBoxLayout(cta)
    cl.setContentsMargins(22, 18, 22, 18)
    cl.setSpacing(16)
    w.ctaIcon = QLabel()
    w.ctaIcon.setObjectName("fxCtaIcon")
    w.ctaIcon.setFixedSize(46, 46)
    w.ctaIcon.setAlignment(Qt.AlignmentFlag.AlignCenter)
    cl.addWidget(w.ctaIcon, 0, Qt.AlignmentFlag.AlignTop)
    cv = QVBoxLayout()
    cv.setSpacing(6)
    w.lblCtaTitle = fluxio_lbl("Brza analiza sajta", "cardTitle")
    cv.addWidget(w.lblCtaTitle)
    w.lblQuickNote = fluxio_lbl("", "kpiSub", wrap=True)
    cv.addWidget(w.lblQuickNote)
    inp = QHBoxLayout()
    w.txtQuickDomain = QLineEdit()
    w.txtQuickDomain.setPlaceholderText("primer.rs")
    w.btnQuickGo = fluxio_btn("Analiziraj", "accent", lambda: fluxio_quick(w), size=None)
    w.txtQuickDomain.returnPressed.connect(lambda: fluxio_quick(w))
    inp.addWidget(w.txtQuickDomain, 1)
    inp.addWidget(w.btnQuickGo)
    cv.addLayout(inp)
    chips = QHBoxLayout()
    chips.setSpacing(6)
    chips.addWidget(fluxio_lbl("Izveštaji:", "kpiSub"))
    for label, kind in (("SEO", "full"), ("Kvalitet izrade", "quality"), ("Prilagođeni", "custom"), ("Ponuda", "offer")):
        chips.addWidget(fluxio_btn(label, "chip", lambda _, k=kind: fluxio_report(k), size=None))
    chips.addStretch(1)
    cv.addLayout(chips)
    cv.addStretch(1)
    cl.addLayout(cv, 1)
    row2.addWidget(cta, 2)

    rec = fluxio_card()
    rl = QVBoxLayout(rec)
    rl.setContentsMargins(20, 18, 20, 16)
    rl.setSpacing(8)
    rl.addWidget(fluxio_lbl("Nedavni projekti", "cardTitle"))
    w.lstRecent = QListWidget()
    w.lstRecent.setObjectName("lstRecent")
    w.lstRecent.setMinimumHeight(130)
    w.lstRecent.itemDoubleClicked.connect(lambda it: fluxio_open_recent(it))
    rl.addWidget(w.lstRecent, 1)
    rb = QHBoxLayout()
    w.btnRecentOpen = fluxio_btn("Otvori", "ghost", lambda: fluxio_open_recent(w.lstRecent.currentItem()))
    w.btnRecentRemove = fluxio_btn("Ukloni sa liste", "ghost", lambda: fluxio_remove_recent(w))
    w.btnProjectSettings = fluxio_btn("Podešavanja projekta", "ghost", lambda: fx["win"].actProjectSettings.trigger())
    for b in (w.btnRecentOpen, w.btnRecentRemove, w.btnProjectSettings):
        rb.addWidget(b)
    rb.addStretch(1)
    rl.addLayout(rb)
    row2.addWidget(rec, 1)
    w.rows["start"] = fluxio_row(row2)

    # --- firma i usluge
    info = FLUXIO_COMPANY_INFO
    comp = fluxio_card()
    gl = QHBoxLayout(comp)
    gl.setContentsMargins(22, 18, 22, 18)
    gl.setSpacing(24)
    lv = QVBoxLayout()
    lv.setSpacing(6)
    lv.addWidget(fluxio_lbl(f"{info['name'].upper()} · {info['tagline'].upper()}", "kpiLabel"))
    lv.addWidget(fluxio_lbl(info["headline"], "cardTitle", wrap=True))
    lv.addWidget(fluxio_lbl(info["description"], "kpiSub", wrap=True))
    foot = fluxio_lbl(f"{info['city']} · <a href='{FLUXIO_WEBSITE}'>{FLUXIO_WEBSITE.split('//')[-1]}</a> · "
                      f"<a href='mailto:{FLUXIO_SUPPORT_EMAIL}'>{FLUXIO_SUPPORT_EMAIL}</a> · {info['phone']}", "kpiSub", wrap=True)
    foot.setOpenExternalLinks(True)
    lv.addWidget(foot)
    w.btnHomeContact = fluxio_btn("Pošalji upit", "ghost",
                                  lambda: fluxio_open_url(f"mailto:{FLUXIO_SUPPORT_EMAIL}?subject=Upit%20za%20sajt"))
    lv.addWidget(w.btnHomeContact, 0, Qt.AlignmentFlag.AlignLeft)
    lv.addStretch(1)
    gl.addLayout(lv, 2)
    grid = QGridLayout()
    grid.setSpacing(10)
    for i, (title, desc) in enumerate(info["services"]):
        s = QFrame()
        s.setProperty("fxRole", "service")
        sl = QVBoxLayout(s)
        sl.setContentsMargins(14, 10, 14, 10)
        sl.setSpacing(2)
        sl.addWidget(fluxio_lbl(f"{i + 1:02d}  {title}", "serviceTitle"))
        d = fluxio_lbl(desc, "kpiSub", wrap=True)
        sl.addWidget(d)
        s.setToolTip(desc)
        grid.addWidget(s, i // 3, i % 3)
    gl.addLayout(grid, 3)
    w.rows["company"] = comp
    for r in w.rows.values():
        lay.addWidget(r)
    lay.addStretch(1)
    w.order = None
    fluxio_icons(w)
    fx.setdefault("theme_hooks", []).append(lambda: (fluxio_icons(w), setattr(w, "cache_key", None)))


def fluxio_row(layout):
    box = QWidget()
    layout.setContentsMargins(0, 0, 0, 0)
    box.setLayout(layout)
    return box


def fluxio_order(w, has_data):
    """Bez analize: predstavljanje firme i „Započnite“ na vrhu. Posle analize: rezultati na vrhu."""
    order = ["kpi", "chart", "start", "company"] if has_data else ["company", "start", "kpi", "chart"]
    if order == w.order:
        return
    w.order = order
    for i, key in enumerate(order):
        w.layHome.removeWidget(w.rows[key])
        w.layHome.insertWidget(1 + i, w.rows[key])


def fluxio_icons(w):
    for k in w.kpi.values():
        k["badge"].setPixmap(fluxio_badge_pixmap(k["icon"], k["color"]))
    w.ctaIcon.setPixmap(fluxio_icon("zap", "#ffffff", size=22).pixmap(QSize(22, 22)))


# ---------------------------------------------------------------------------
# Podaci
# ---------------------------------------------------------------------------

def fluxio_render(w):
    import fluxio_quality as fq
    import fluxio_report as fr
    pages = fluxio_pages()
    lic = fluxio_license()
    lim = lic["limits"]
    fmt = lambda v: "neograničeno" if v is None else f"{v:,}".replace(",", ".")
    w.lblQuickNote.setText(f"Unesite domen — program pronalazi sitemap i analizira do {fmt(lim['urls'])} URL-ova "
                           f"({FLUXIO_TIERS[lic['tier']]['label']}). Zatim jednim klikom pravite izveštaj za klijenta.")
    recent = fluxio_recent()
    fluxio_recent_list(w, recent)
    fluxio_activity(w)

    key = (len(fx["order"]), len(fx["site"]), len(fx["vitals"]), fx.get("project_path"))
    if key != w.cache_key:
        w.cache_key = key
        w.data = None
        if pages:
            stats = fr.fluxio_site_stats(pages, fx["robots"], fx["vitals"])
            issues = fr.fluxio_site_issues(pages, fx["robots"], fx["vitals"])
            seo, cats = fr.fluxio_scores(issues, stats["pages"])
            q = fq.fluxio_quality(pages, fx["site"], fx["vitals"], fx["robots"])
            w.data = {"stats": stats, "issues": issues, "seo": seo, "cats": cats, "q": q}
    d = w.data
    k = w.kpi
    fluxio_order(w, bool(d))
    w.lblDashTitle.setText("Pregled" if d else f"Dobro došli u {FLUXIO_COMPANY_INFO['name']}")
    w.lblCtaTitle.setText("Brza analiza sajta" if d else "Započnite: analiza sajta u 3 koraka")
    if not d:
        w.lblQuickNote.setText("1. Upišite domen i kliknite „Analiziraj“  →  2. Program pronalazi stranice i analizira ih  →  "
                               "3. Levo u meniju birate rezultate (Analiza sajta, Ocena, Kvalitet izrade…) ili pravite izveštaj. "
                               f"Do {fmt(lim['urls'])} URL-ova ({FLUXIO_TIERS[lic['tier']]['label']}).")
    muted = fluxio_color("muted")
    if d:
        st, q = d["stats"], d["q"]
        host = ", ".join(fc.fluxio_host(x) for x in fr.fluxio_domains(pages)[:2])
        crit = sum(1 for i in d["issues"] if i["sev"] == "Kritično")
        good = fluxio_color("success")
        w.lblDashSub.setText(f"Sajt <b>{html.escape(host)}</b>: SEO ocena <b style='color:{good}'>{d['seo']}/100</b>, "
                             f"kvalitet izrade <b style='color:{good}'>{q['overall']}/100</b>. "
                             f"{crit} kritičnih SEO problema · {sum(1 for c in q['checks'] if c['status'] == 'fail')} neispunjenih provera izrade.")
        g, lab = fr.fluxio_grade(d["seo"])
        k["seo"]["val"].setText(f"{d['seo']}<span style='font-size:15px;color:{muted}'> /100</span>")
        k["seo"]["delta"].setText(f"{g} · {lab}")
        k["seo"]["sub"].setText(f"{crit} kritičnih · {sum(1 for i in d['issues'] if i['sev'] == 'Upozorenje')} upozorenja")
        k["seo"]["bars"].set_values([d["cats"][c] for c in fr.FLUXIO_CATEGORIES], maximum=100,
                                    tips=[f"{c}: {d['cats'][c]}" for c in fr.FLUXIO_CATEGORIES])
        g, lab = fr.fluxio_grade(q["overall"])
        cats = [(n, q["cats"].get(c)) for c, n, _ in fq.FLUXIO_Q_CATEGORIES if q["cats"].get(c) is not None]
        k["quality"]["val"].setText(f"{q['overall']}<span style='font-size:15px;color:{muted}'> /100</span>")
        k["quality"]["delta"].setText(f"{g} · {lab}")
        done = [c for c in q["checks"] if c["status"] != "na"]
        k["quality"]["sub"].setText(f"{sum(1 for c in done if c['status'] == 'pass')} od {len(done)} provera ispunjeno")
        k["quality"]["bars"].set_values([v for _, v in cats], maximum=100, tips=[f"{n}: {v}" for n, v in cats])
        k["pages"]["val"].setText(f"{st['pages']:,}".replace(",", "."))
        k["pages"]["delta"].setText(f"{st['avg_ms']} ms")
        k["pages"]["sub"].setText(f"{st['indexable']} indeksabilnih · {st['errors']} sa greškom")
        bins = [(300, "< 0,3 s"), (600, "< 0,6 s"), (1000, "< 1 s"), (1500, "< 1,5 s"), (2500, "< 2,5 s"), (10 ** 9, "> 2,5 s")]
        times = [p["meta"][0].get("Vreme (ms)") for p in pages if p.get("meta") and isinstance(p["meta"][0].get("Vreme (ms)"), int)]
        counts = [sum(1 for t in times if (bins[i - 1][0] if i else -1) < t <= b) for i, (b, _) in enumerate(bins)]
        k["pages"]["bars"].set_values(counts, tips=[f"{lab}: {c} stranica" for (_, lab), c in zip(bins, counts)])
    else:
        info = FLUXIO_COMPANY_INFO
        w.lblDashSub.setText(f"{html.escape(info['headline'])} Pokrenite prvu analizu — upišite domen u „Brza analiza“ "
                             f"ili ga ukucajte u pretragu na vrhu.")
        for key2 in ("seo", "quality", "pages"):
            k[key2]["val"].setText("—")
            k[key2]["delta"].setText("")
            k[key2]["bars"].set_values([])
        k["seo"]["sub"].setText("posle analize — indeksiranje, meta, slike…")
        k["quality"]["sub"].setText("bezbednost, brzina, WCAG, kod, mobilni")
        k["pages"]["sub"].setText("broj stranica i vreme odziva")
    scores = [r.get("score") for r in recent[:10] if r.get("score") is not None][::-1]
    k["projects"]["val"].setText(str(len(recent)))
    k["projects"]["delta"].setText(f"limit {fmt(lim['projects'])}")
    k["projects"]["sub"].setText(f"poslednji: {recent[0].get('name', '')[:28]}" if recent else "sačuvani projekti (.fxseo)")
    k["projects"]["bars"].set_values(scores, maximum=100, tips=[f"{r.get('name', '')}: {r.get('score')}" for r in recent[:10] if r.get("score") is not None][::-1])
    fluxio_chart_mode(w, w.chart_mode, save=False)


def fluxio_chart_mode(w, mode, save=True):
    w.chart_mode = mode
    for k, b in w.chips.items():
        b.setChecked(k == mode)
    if save:
        fx["settings"].setValue("home/chart", mode)
    metas = [p["meta"][0] for p in fluxio_pages() if p.get("meta") and isinstance(p["meta"][0].get("Status"), int)]
    if len(metas) > 80:                                     # ravnomeran uzorak za čitljivu krivu
        step = len(metas) / 80
        metas = [metas[int(i * step)] for i in range(80)]
    labels = [fc.fluxio_path(m["URL"]).split("?")[0][:18] or "/" for m in metas]
    if mode == "weight":
        main = [m.get("Težina stranice (KB)") or 0 for m in metas]
        second = [m.get("HTML (KB)") or 0 for m in metas]
        w.lblChartTitle.setText("Težina stranica")
        w.lblChartSub.setText("Puna linija: ukupno sa resursima (KB) · isprekidana: sam HTML (KB)")
        fmt = "Najteža: {:.0f} KB"
    elif mode == "requests":
        main = [m.get("Broj zahteva") or 0 for m in metas]
        second = None
        w.lblChartTitle.setText("Broj zahteva po stranici")
        w.lblChartSub.setText("CSS, JS, slike, fontovi… — manje je brže (preporuka < 80)")
        fmt = "Najviše: {:.0f} zahteva"
    else:
        main = [m.get("Vreme (ms)") or 0 for m in metas]
        second = [m.get("TTFB (ms)") or 0 for m in metas]
        w.lblChartTitle.setText("Brzina sajta po stranicama")
        w.lblChartSub.setText("Puna linija: vreme učitavanja HTML-a (ms) · isprekidana: odziv servera TTFB (ms)")
        fmt = "Najsporija: {:.0f} ms"
    w.chart.set_series(main, second, labels, fmt)


def fluxio_activity(w):
    from fluxio_shell import fluxio_ago
    while w.actHost.count():
        wid = w.actHost.takeAt(0).widget()
        if wid is not None:                 # sakrij odmah — deleteLater briše tek u sledećem ciklusu
            wid.hide()
            wid.deleteLater()
    items = fluxio_activity_list()[:5]
    kinds = {"done": ("check", "success"), "warn": ("alert", "warning"), "error": ("alert", "error"), "info": ("sparkles", "accent")}
    if not items:
        w.actHost.addWidget(fluxio_lbl("Još nema aktivnosti. Ovde se beleže završene analize, sačuvani projekti, "
                                       "izveštaji i upozorenja monitoringa.", "kpiSub", wrap=True))
        return
    for a in items:
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(10)
        icon, color = kinds.get(a.get("kind"), kinds["info"])
        b = QLabel()
        b.setPixmap(fluxio_badge_pixmap(icon, color, 34, 10))
        b.setFixedSize(34, 34)
        rl.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
        tv = QVBoxLayout()
        tv.setSpacing(0)
        th = QHBoxLayout()
        th.addWidget(fluxio_lbl(a["title"], "actTitle"), 1)
        th.addWidget(fluxio_lbl(fluxio_ago(a["t"]), "actTime"), 0, Qt.AlignmentFlag.AlignTop)
        tv.addLayout(th)
        if a.get("text"):
            t = fluxio_lbl(a["text"], "kpiSub", wrap=True)
            t.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            tv.addWidget(t)
        rl.addLayout(tv, 1)
        w.actHost.addWidget(row)


def fluxio_recent_list(w, recent):
    lst = w.lstRecent
    lst.clear()
    for r in recent:
        exists = os.path.exists(r.get("path", ""))
        score = f"  ·  ocena {r['score']}" if r.get("score") is not None else ""
        it = QListWidgetItem(f"{r.get('name') or os.path.basename(r['path'])}\n{r.get('site', '')}  ·  {r.get('date', '')}{score}"
                             + ("" if exists else "  ·  fajl ne postoji"))
        it.setData(Qt.ItemDataRole.UserRole, r["path"])
        it.setToolTip(r["path"])
        if not exists:
            it.setForeground(Qt.GlobalColor.gray)
        lst.addItem(it)
    if not lst.count():
        lst.addItem(QListWidgetItem("Još nema sačuvanih projekata — počnite brzom analizom ili novim projektom."))


def fluxio_report(kind):
    from modules.fluxio_mod_report import fluxio_open_type
    fluxio_show_module("report")
    fluxio_open_type(fx["modules"]["report"]["w"], kind)


def fluxio_open_recent(item):
    if not item or not item.data(Qt.ItemDataRole.UserRole):
        return
    path = item.data(Qt.ItemDataRole.UserRole)
    if not os.path.exists(path):
        QMessageBox.information(fx["win"], "Projekat", f"Fajl ne postoji:\n{path}")
        return
    import fluxio_crawl_ctrl as ctrl
    ctrl.fluxio_open_project(path)


def fluxio_remove_recent(w):
    it = w.lstRecent.currentItem()
    if it and it.data(Qt.ItemDataRole.UserRole):
        fluxio_recent_remove(it.data(Qt.ItemDataRole.UserRole))
        fluxio_render(w)


def fluxio_quick(w):
    """Brza analiza: domen → sitemap → svi URL-ovi u listu → pokreni analizu."""
    import fluxio_crawl_ctrl as ctrl
    from modules.fluxio_mod_input import fluxio_add_urls
    site = w.txtQuickDomain.text().strip()
    if not site:
        w.txtQuickDomain.setFocus()
        return
    base = site if site.startswith("http") else "https://" + site
    if fx["order"] and QMessageBox.question(fx["win"], "Brza analiza", "Obrisati trenutne rezultate i analizirati novi sajt?") != QMessageBox.StandardButton.Yes:
        return
    from fluxio_project import fluxio_project_new
    ctrl.fluxio_clear_results()
    fx["project_path"] = ""
    ctrl.fluxio_set_project(fluxio_project_new(name=fc.fluxio_host(base), site=fc.fluxio_base(base)))
    ctrl.fluxio_title()
    inp = fx["modules"]["input"]["w"]
    inp.txtUrls.clear()
    ua = fc.FLUXIO_USER_AGENTS.get(inp.cmbUserAgent.currentText())

    def job(worker):
        return {"urls": fc.fluxio_sitemap_discover(fc.fluxio_session(ua), base, worker.fluxio_log.emit, lambda: worker.stop)[1]}

    def done(result):
        ctrl.fluxio_busy(False)
        urls = result.get("urls") or [fc.fluxio_base(base) + "/"]
        fluxio_add_urls(inp, urls)
        fluxio_status(f"Brza analiza: {len(urls)} URL-ova{' iz sitemap-a' if result.get('urls') else ' (sitemap nije pronađen — analiziram početnu)'}.")
        ctrl.fluxio_start()

    ctrl.fluxio_run(job, done)
