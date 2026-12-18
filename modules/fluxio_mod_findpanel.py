"""
fluxIO modul: Panel nalaza (desna strana „Analiza sajta“, vidljiv uz svaki jezičak)
Svi problemi, upozorenja i informacije, podeljeni po kategorijama (sa brojem), filteri po prioritetu i pretraga.
Klik na nalaz → objašnjenje i rešenje ispod + u centru pogođene stranice i analiza stranice (modul „Svi nalazi“).
Okvir: ui/modules/findpanel.ui (sadržaj se gradi ovde)
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QPushButton, QSplitter, QTextBrowser, QTreeWidget, QTreeWidgetItem,
                             QVBoxLayout, QWidget)

from fluxio_findings import FLUXIO_F_SEV, fluxio_cat_order, fluxio_finding_html
from fluxio_shared import fluxio_dot, fluxio_pages, fluxio_th, fx

KEY = "findpanel"
TITLE = "Nalazi po kategorijama"
AREA = "right"
DETAILS = False
FLUXIO_SEV_DOT = {"Kritično": "error", "Upozorenje": "warning", "Info": "info"}


def fluxio_setup(w):
    w.setMinimumWidth(230)
    top = QWidget()
    top.setObjectName("fxFindHead")
    tv = QVBoxLayout(top)
    tv.setContentsMargins(12, 10, 12, 8)
    tv.setSpacing(6)
    th = QHBoxLayout()
    title = QLabel("Nalazi")
    title.setProperty("fxRole", "cardTitle")
    w.lblTotal = QLabel("0")
    w.lblTotal.setProperty("fxRole", "pill")
    th.addWidget(title)
    th.addWidget(w.lblTotal)
    th.addStretch(1)
    tv.addLayout(th)
    chips = QHBoxLayout()
    chips.setSpacing(4)
    w.sev_btn = {}
    for sev in FLUXIO_F_SEV:
        b = QPushButton(sev)
        b.setProperty("fxVariant", "chip")
        b.setCheckable(True)
        b.setChecked(True)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.toggled.connect(lambda _: fluxio_fill(w))
        chips.addWidget(b)
        w.sev_btn[sev] = b
    chips.addStretch(1)
    tv.addLayout(chips)
    w.txtSearch = QLineEdit()
    w.txtSearch.setPlaceholderText("Pretraži nalaze…")
    w.txtSearch.setClearButtonEnabled(True)
    w.txtSearch.textChanged.connect(lambda _: fluxio_fill(w))
    tv.addWidget(w.txtSearch)
    w.layRoot.addWidget(top)
    split = QSplitter(Qt.Orientation.Vertical)
    split.setChildrenCollapsible(False)
    w.tree = QTreeWidget()
    w.tree.setObjectName("treeFindings")
    w.tree.setHeaderLabels(["Nalaz", "Str."])
    w.tree.setRootIsDecorated(True)
    w.tree.setUniformRowHeights(True)
    w.tree.header().setStretchLastSection(False)
    w.tree.header().setSectionResizeMode(0, w.tree.header().ResizeMode.Stretch)
    w.tree.header().resizeSection(1, 44)
    w.tree.itemClicked.connect(lambda it, _: fluxio_pick(w, it))
    w.tree.itemActivated.connect(lambda it, _: fluxio_pick(w, it))
    split.addWidget(w.tree)
    w.txtWhy = QTextBrowser()
    w.txtWhy.setObjectName("txtFindingWhy")
    split.addWidget(w.txtWhy)
    split.setSizes([420, 260])
    w.layRoot.addWidget(split, 1)
    w.txtWhy.setHtml(fluxio_th("<p style='color:#677080'>Izaberite nalaz — ovde je objašnjenje i kako se rešava, "
                               "a u centru sve pogođene stranice.</p>"))
    w.data = []


def fluxio_render(w):
    if not fluxio_pages():
        data, key = [], None
    else:
        from modules.fluxio_mod_findings import fluxio_get_findings
        c = fluxio_get_findings()
        data, key = c["list"], c["key"]
    if key is not None and key == getattr(w, "data_key", None):
        return                                   # isti podaci — ne diraj stablo (zadržava izbor i skrol)
    w.data, w.data_key = data, key
    short = {"Kritično": "Kritično", "Upozorenje": "Upoz.", "Info": "Info"}
    for sev, b in w.sev_btn.items():
        b.setText(f"{short[sev]} {sum(1 for f in w.data if f['sev'] == sev)}")
        b.setToolTip(f"Prikaži / sakrij: {sev}")
    w.lblTotal.setText(str(len(w.data)))
    fluxio_fill(w)


def fluxio_fill(w):
    sevs = {s for s, b in w.sev_btn.items() if b.isChecked()}
    q = w.txtSearch.text().strip().lower()
    expanded = {w.tree.topLevelItem(i).text(0).split("  (")[0] for i in range(w.tree.topLevelItemCount())
                if w.tree.topLevelItem(i).isExpanded()}
    first = not any(w.tree.topLevelItem(i).childCount() for i in range(w.tree.topLevelItemCount()))
    cur = w.tree.currentItem()
    cur_key = cur.data(0, Qt.ItemDataRole.UserRole) if cur else None
    w.tree.clear()
    if not w.data:
        it = QTreeWidgetItem(["Pokrenite analizu", ""])
        it.setFlags(Qt.ItemFlag.ItemIsEnabled)
        w.tree.addTopLevelItem(it)
        return
    cats = {}
    for f in w.data:
        if f["sev"] in sevs and (not q or q in (f["title"] + " " + f["cat"] + " " + f["why"]).lower()):
            cats.setdefault(f["cat"], []).append(f)
    for cat in sorted(cats, key=fluxio_cat_order):
        items = cats[cat]
        worst = min(items, key=lambda f: FLUXIO_F_SEV.index(f["sev"]))["sev"]
        top = QTreeWidgetItem([f"{cat}  ({len(items)})", ""])
        top.setIcon(0, fluxio_dot(FLUXIO_SEV_DOT[worst]))
        f0 = top.font(0)
        f0.setBold(True)
        top.setFont(0, f0)
        w.tree.addTopLevelItem(top)
        for f in items:
            ch = QTreeWidgetItem([f["title"], str(f["count"] or "—")])
            ch.setIcon(0, fluxio_dot(FLUXIO_SEV_DOT[f["sev"]]))
            ch.setToolTip(0, f"{f['sev']} · {f['value']}\n{f['why']}")
            ch.setData(0, Qt.ItemDataRole.UserRole, f["key"])
            ch.setTextAlignment(1, Qt.AlignmentFlag.AlignRight)
            top.addChild(ch)
            if f["key"] == cur_key:
                w.tree.setCurrentItem(ch)
        top.setExpanded(first or q != "" or cat in expanded)


def fluxio_pick(w, item):
    key = item.data(0, Qt.ItemDataRole.UserRole)
    if not key:
        item.setExpanded(not item.isExpanded())
        return
    f = next((x for x in w.data if x["key"] == key), None)
    if not f:
        return
    w.txtWhy.document().setDefaultStyleSheet("body{font-family:'Segoe UI';font-size:9.5pt} p{margin:0 0 8px 0}")
    w.txtWhy.setHtml(fluxio_th(fluxio_finding_html(f)))
    from modules.fluxio_mod_findings import fluxio_open_finding
    fluxio_open_finding(key)
