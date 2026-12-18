"""
fluxIO modul: Nalazi (centar strane „Analiza sajta“)
  1. Svi nalazi — svi problemi, upozorenja i informacije u jednoj listi (SEO + kvalitet izrade), sortabilno.
  2. Klik na nalaz → sve pogođene stranice sa SVIM parametrima (meta pregled), a ispod analiza izabrane stranice:
     ključni parametri i SVI nalazi za tu stranicu (ne samo izabrani), po kategorijama, sa rešenjem.
Podaci: fluxio_findings.py · Okvir: ui/modules/findings.ui (sadržaj se gradi ovde)
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSplitter, QStackedWidget,
                             QTableWidget, QTextBrowser, QVBoxLayout, QWidget)

import fluxio_core as fc
from fluxio_findings import fluxio_findings, fluxio_findings_by_url, fluxio_page_html
from fluxio_shared import (fluxio_color, fluxio_open_url, fluxio_pages, fluxio_select_url, fluxio_table_bind, fluxio_table_refresh,
                           fluxio_table_values, fluxio_th, fx)

KEY = "findings"
TITLE = "Svi nalazi"
AREA = "right"
DETAILS = False            # analiza stranice je ispod tabele (umesto „Detalji reda“)
FLUXIO_F_COLUMNS = ["Prioritet", "Oblast", "Nalaz", "Stranica", "Izvor", "Šta je pronađeno", "Rešenje"]


# ---------------------------------------------------------------------------
# Zajednički podaci (keš) — koristi i desni panel
# ---------------------------------------------------------------------------

def fluxio_site_pages():
    pages = fluxio_pages()
    if fx["selected"]:
        dom = fc.fluxio_base(fx["selected"])
        pages = [p for p in pages if fc.fluxio_base(p["url"]) == dom]
    return pages


def fluxio_get_findings():
    pages = fluxio_site_pages()
    key = (len(fx["order"]), len(fx["site"]), len(fx["vitals"]), fc.fluxio_base(fx["selected"]) if fx["selected"] else "",
           id(fx.get("project")), sum(1 for p in pages if p.get("render")))
    c = fx.get("findings_cache")
    if not c or c["key"] != key:
        f = fluxio_findings(pages, fx["site"], fx["vitals"], fx["robots"])
        c = {"key": key, "list": f, "by_key": {x["key"]: x for x in f}, "by_url": fluxio_findings_by_url(f)}
        fx["findings_cache"] = c
    return c


def fluxio_open_finding(fkey):
    """Otvori nalaz u centru (poziva i desni panel)."""
    from fluxio_shared import fluxio_show_module
    fluxio_show_module("findings")
    w = fx["modules"]["findings"]["w"]
    fluxio_show_problem(w, fkey)


# ---------------------------------------------------------------------------
# Izgled
# ---------------------------------------------------------------------------

def fluxio_bar(parent_layout):
    bar = QFrame()
    bar.setProperty("fxRole", "modbar")
    h = QHBoxLayout(bar)
    h.setContentsMargins(12, 8, 12, 8)
    h.setSpacing(8)
    parent_layout.addWidget(bar)
    return h


def fluxio_setup(w):
    w.stack = QStackedWidget()
    w.layRoot.addWidget(w.stack)

    # --- 1) Svi nalazi
    p1 = QWidget()
    v1 = QVBoxLayout(p1)
    v1.setContentsMargins(0, 0, 0, 0)
    v1.setSpacing(0)
    h = fluxio_bar(v1)
    w.lblCount = QLabel("0")
    w.lblCount.setProperty("fxRole", "pill")
    hint = QLabel("Klik na nalaz → pogođene stranice i analiza svake stranice")
    hint.setProperty("fxRole", "muted")
    w.chkWrap = QCheckBox("Prelomi tekst")
    w.txtFilter = QLineEdit()
    w.txtFilter.setPlaceholderText("Pretraga…")
    w.txtFilter.setClearButtonEnabled(True)
    w.txtFilter.setMinimumWidth(140)
    w.btnCsv = QPushButton("CSV")
    w.btnCsv.setProperty("fxVariant", "ghost")
    w.btnCsv.setProperty("fxSize", "sm")
    for x, s in ((w.lblCount, 0), (hint, 1), (w.chkWrap, 0), (w.txtFilter, 0), (w.btnCsv, 0)):
        h.addWidget(x, s)
    w.table = QTableWidget()
    w.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    w.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    w.table.setShowGrid(False)
    w.table.setWordWrap(False)
    v1.addWidget(w.table, 1)
    fluxio_table_bind(w.table, FLUXIO_F_COLUMNS, lambda: fluxio_rows(w), w.txtFilter, None, w.btnCsv, w.lblCount,
                      w.chkWrap, "nalazi")
    for c, width in enumerate((100, 170, 330, 70, 110, 260)):
        w.table.setColumnWidth(c, width)
    w.table.setProperty("fxWidthsSet", len(FLUXIO_F_COLUMNS))
    w.table.cellClicked.connect(lambda r, c: fluxio_open_row(w, r))
    w.table.cellActivated.connect(lambda r, c: fluxio_open_row(w, r))
    w.stack.addWidget(p1)

    # --- 2) Nalaz: pogođene stranice + analiza stranice
    p2 = QWidget()
    v2 = QVBoxLayout(p2)
    v2.setContentsMargins(0, 0, 0, 0)
    v2.setSpacing(0)
    h2 = fluxio_bar(v2)
    back = QPushButton("←  Svi nalazi")
    back.setProperty("fxVariant", "ghost")
    back.setProperty("fxSize", "sm")
    back.clicked.connect(lambda: w.stack.setCurrentIndex(0))
    w.lblProblem = QLabel("")
    w.lblProblem.setTextFormat(Qt.TextFormat.RichText)
    w.lblProblem.setWordWrap(True)
    w.lblPCount = QLabel("0")
    w.lblPCount.setProperty("fxRole", "pill")
    w.txtPFilter = QLineEdit()
    w.txtPFilter.setPlaceholderText("Filtriraj stranice…")
    w.txtPFilter.setClearButtonEnabled(True)
    w.txtPFilter.setMaximumWidth(220)
    w.btnPCsv = QPushButton("CSV")
    w.btnPCsv.setProperty("fxVariant", "ghost")
    w.btnPCsv.setProperty("fxSize", "sm")
    for x, s in ((back, 0), (w.lblPCount, 0), (w.lblProblem, 1), (w.txtPFilter, 0), (w.btnPCsv, 0)):
        h2.addWidget(x, s)
    split = QSplitter(Qt.Orientation.Vertical)
    split.setChildrenCollapsible(False)
    w.ptable = QTableWidget()
    w.ptable.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    w.ptable.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    w.ptable.setShowGrid(False)
    split.addWidget(w.ptable)
    insp = QWidget()
    iv = QVBoxLayout(insp)
    iv.setContentsMargins(0, 0, 0, 0)
    iv.setSpacing(0)
    ih = fluxio_bar(iv)
    t = QLabel("Analiza stranice — svi nalazi za izabranu stranicu")
    t.setProperty("fxRole", "cardTitle")
    w.btnPOpen = QPushButton("Otvori u pregledaču")
    w.btnPShow = QPushButton("Prikaži stranicu u svim modulima")
    for b in (w.btnPOpen, w.btnPShow):
        b.setProperty("fxVariant", "ghost")
        b.setProperty("fxSize", "sm")
    ih.addWidget(t, 1)
    ih.addWidget(w.btnPOpen)
    ih.addWidget(w.btnPShow)
    w.txtInspect = QTextBrowser()
    w.txtInspect.setObjectName("txtInspect")
    w.txtInspect.setOpenExternalLinks(True)
    iv.addWidget(w.txtInspect, 1)
    split.addWidget(insp)
    split.setSizes([330, 300])
    v2.addWidget(split, 1)
    w.stack.addWidget(p2)
    w.current = None
    w.page_url = None
    fluxio_table_bind(w.ptable, fluxio_pcolumns, lambda: fluxio_prows(w), w.txtPFilter, None, w.btnPCsv, w.lblPCount, None, "nalaz-stranice")
    w.ptable.currentCellChanged.connect(lambda r, *_: fluxio_inspect(w, r))
    w.btnPOpen.clicked.connect(lambda: fluxio_open_url(w.page_url) if w.page_url else None)
    w.btnPShow.clicked.connect(lambda: fluxio_select_url(w.page_url) if w.page_url in fx["pages"] else None)


def fluxio_pcolumns():
    return ["URL", "Napomena"] + [c for c in fc.FLUXIO_COLUMNS["meta"] if c != "URL"]


# ---------------------------------------------------------------------------
# Podaci
# ---------------------------------------------------------------------------

def fluxio_rows(w):
    if not fluxio_pages():
        return []
    rows = []
    for f in fluxio_get_findings()["list"]:
        rows.append({"Prioritet": f["sev"], "Oblast": f["cat"], "Nalaz": f["title"], "Stranica": f["count"], "Izvor": f["src"],
                     "Šta je pronađeno": f["value"], "Rešenje": f["fix"], "_key": f["key"]})
    w.rows_keys = [r["_key"] for r in rows]
    return rows


def fluxio_render(w):
    fluxio_table_refresh(w.table)
    if w.stack.currentIndex() == 1 and w.current:
        fluxio_show_problem(w, w.current, keep_page=True)


def fluxio_open_row(w, row):
    vals = fluxio_table_values(w.table, row)
    f = next((x for x in fluxio_get_findings()["list"] if x["title"] == vals.get("Nalaz") and x["src"] == vals.get("Izvor")), None)
    if f:
        fluxio_show_problem(w, f["key"])


def fluxio_show_problem(w, fkey, keep_page=False):
    c = fluxio_get_findings()
    f = c["by_key"].get(fkey)
    if not f:
        w.stack.setCurrentIndex(0)
        return
    w.current = fkey
    col = {"Kritično": "error", "Upozorenje": "warning", "Info": "info"}[f["sev"]]
    w.lblProblem.setText(fluxio_th(f"<b style='color:{fluxio_color(col)}'>{f['sev']}</b> · {f['cat']} · <b>{f['title']}</b>"
                                   f"<span style='color:#677080'> — {f['value']}</span>"))
    w.stack.setCurrentIndex(1)
    fluxio_table_refresh(w.ptable)
    if not keep_page or w.ptable.rowCount() == 0:
        if w.ptable.rowCount():
            w.ptable.setCurrentCell(0, 0)
            fluxio_inspect(w, 0)
        else:
            w.txtInspect.setHtml(fluxio_th("<p style='color:#677080'>Nalaz se odnosi na ceo sajt (server / domen), a ne na pojedinačne stranice."
                                           f"</p><p><b>Rešenje:</b> {f['fix']}</p>"))


def fluxio_prows(w):
    c = fluxio_get_findings()
    f = c["by_key"].get(w.current) if w.current else None
    if not f:
        return []
    rows = []
    for u in f["urls"]:
        p = fx["pages"].get(u)
        meta = dict(p["meta"][0]) if p and p.get("meta") else {"URL": u}
        meta["Napomena"] = f["notes"].get(u, "")
        rows.append(meta)
    return rows


def fluxio_inspect(w, row):
    if row < 0:
        return
    url = fluxio_table_values(w.ptable, row).get("URL", "")
    w.page_url = url
    page = fx["pages"].get(url)
    if not page:
        w.txtInspect.setHtml(fluxio_th(f"<p><b>{url}</b></p><p style='color:#677080'>Ovo je domen/server, a ne analizirana stranica.</p>"))
        return
    css = "body{font-family:'Segoe UI';font-size:9.5pt} td{vertical-align:top}"
    w.txtInspect.document().setDefaultStyleSheet(css)
    w.txtInspect.setHtml(fluxio_th(fluxio_page_html(page, fluxio_get_findings()["by_url"].get(url, []))))
