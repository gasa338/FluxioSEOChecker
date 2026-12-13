"""
fluxIO modul: Kvalitet izrade
Tehnička revizija realizacije sajta po oblastima (bezbednost, server, performanse, pristupačnost WCAG 2.1,
kvalitet koda, mobilni prikaz, tehnički SEO) sa ocenom, nalazom, preporukom i standardom za svaku proveru.
Logika: fluxio_quality.py · Izgled: ui/modules/quality.ui
"""
import html

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QLabel, QListWidgetItem, QVBoxLayout

import fluxio_core as fc
import fluxio_quality as fq
from fluxio_shared import (fluxio_color, fluxio_pages, fluxio_select_url, fluxio_show_module, fluxio_table_bind,
                           fluxio_table_refresh, fluxio_th, fx)

KEY = "quality"
TITLE = "Kvalitet izrade"
AREA = "right"


def fluxio_site_pages():
    pages = fluxio_pages()
    if fx["selected"]:
        dom = fc.fluxio_base(fx["selected"])
        pages = [p for p in pages if fc.fluxio_base(p["url"]) == dom]
    return pages


def fluxio_setup(w):
    w.q = None
    w.cards = {}
    for key, name, _ in fq.FLUXIO_Q_CATEGORIES:
        card = QFrame()
        card.setProperty("fxCard", True)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(0)
        val = QLabel("—")
        val.setProperty("fxRole", "cardTitle")
        lbl = QLabel(name)
        lbl.setProperty("fxRole", "statDesc")
        lbl.setWordWrap(True)                     # dugački nazivi oblasti se prelamaju (prozor staje i na manji ekran)
        lay.addWidget(val)
        lay.addWidget(lbl)
        card.setToolTip(f"{name} — klik prikazuje samo provere iz ove oblasti")
        card.mousePressEvent = lambda e, n=name: w.txtFilter.setText("" if w.txtFilter.text() == n else n)
        w.layCats.addWidget(card, 1)
        w.cards[key] = val
    fluxio_table_bind(w.table, fq.FLUXIO_Q_COLUMNS, lambda: fluxio_rows(w), w.txtFilter, w.chkIssues, w.btnCsv,
                      w.lblCount, w.chkWrap, "kvalitet")
    widths = {"Rezultat": 170, "Oblast": 170, "Provera": 300, "Težina": 90, "Nalaz": 340, "Stranica": 70, "Uspeh %": 70}
    for c, col in enumerate(fq.FLUXIO_Q_COLUMNS):
        if col in widths:
            w.table.setColumnWidth(c, widths[col])
    w.table.setProperty("fxWidthsSet", len(fq.FLUXIO_Q_COLUMNS))
    w.table.currentCellChanged.connect(lambda r, *_: fluxio_show_check(w, r))
    w.lstQUrls.itemDoubleClicked.connect(lambda it: fluxio_open_url_item(it))
    w.btnQReport.clicked.connect(fluxio_open_report)
    w.splitQuality.setStretchFactor(0, 1)
    w.splitQuality.setStretchFactor(1, 0)
    w.splitQuality.setSizes([820, 360])


def fluxio_rows(w):
    pages = fluxio_site_pages()
    if not pages:
        w.q = None
        return []
    w.q = fq.fluxio_quality(pages, fx["site"], fx["vitals"], fx["robots"])
    w.by_id = {r["id"]: r for r in w.q["checks"]}
    return fq.fluxio_quality_rows(w.q)


def fluxio_render(w):
    fluxio_table_refresh(w.table)
    q = w.q
    if not q:
        w.lblQScore.setText("Ocena kvaliteta izrade: — (pokrenite analizu)")
        for v in w.cards.values():
            v.setText("—")
        return
    from fluxio_report import fluxio_grade
    grade, label = fluxio_grade(q["overall"])
    note = "" if q["has_data"] else "  ·  projekat je analiziran starijom verzijom — pokrenite analizu ponovo"
    w.lblQScore.setText(f"Ocena kvaliteta izrade: {q['overall']}/100 · {grade} {label}{note}")
    for key, val in w.cards.items():
        sc = q["cats"].get(key)
        color = fluxio_color("muted") if sc is None else fluxio_color("success" if sc >= 80 else "warning" if sc >= 55 else "error")
        val.setText(f"<span style='color:{color}'>{'—' if sc is None else sc}</span>"
                    f"<span style='color:{fluxio_color('muted')};font-size:11px'>{'' if sc is None else ' /100'}</span>")


def fluxio_show_check(w, row):
    it = w.table.item(row, 0) if row >= 0 else None
    if not it or not w.q:
        return
    headers = [w.table.horizontalHeaderItem(c).text() for c in range(w.table.columnCount())]
    title = w.table.item(row, headers.index("Provera")).text()
    r = next((x for x in w.q["checks"] if x["title"] == title), None)
    if not r:
        return
    e = html.escape
    level = fq.FLUXIO_Q_STATUS_LEVEL[r["status"]]
    color = fluxio_color(level) if level else fluxio_color("muted")
    w.lblQTitle.setText(r["title"])
    w.lblQInfo.setText(fluxio_th(
        f"<p><b style='color:{color}'>{e(fq.FLUXIO_Q_STATUS[r['status']])}</b> · {e(r['sev'])} · "
        f"{e(fq.FLUXIO_Q_CAT_NAME[r['cat']])}</p>"
        f"<p><b>Nalaz:</b> {e(r['value'])}</p>"
        f"<p><b>Zašto je bitno:</b> {e(r['why'])}</p>"
        f"<p><b>Preporuka:</b> {e(r['fix'])}</p>"
        f"<p style='color:#677080'>Standard: {e(r['std'])}</p>"))
    w.lstQUrls.clear()
    for x in r["examples"]:
        w.lstQUrls.addItem(QListWidgetItem(x))
    shown = {x.split(" — ")[0] for x in r["examples"]}
    for u in r["urls"][:2000]:
        if u not in shown:
            w.lstQUrls.addItem(QListWidgetItem(u))
    if not w.lstQUrls.count():
        w.lstQUrls.addItem(QListWidgetItem("Nema pogođenih stranica." if r["status"] == "pass" else "—"))


def fluxio_open_url_item(it):
    url = it.text().split(" — ")[0].strip()
    if url in fx["pages"]:
        fluxio_select_url(url)


def fluxio_open_report():
    from modules.fluxio_mod_report import fluxio_open_type
    fluxio_show_module("report")
    fluxio_open_type(fx["modules"]["report"]["w"], "quality")
