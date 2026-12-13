"""
fluxIO modul: Struktura stranice
Levo: HTML stablo (otvara/zatvara se). Desno: hijerarhija sadržaja po H tagovima po oblastima.
Izgled: ui/modules/structure.ui
"""
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import QHeaderView, QTreeWidgetItem

from fluxio_shared import fluxio_color, fx

KEY = "structure"
TITLE = "Struktura stranice"
AREA = "right"
FLUXIO_LANDMARKS = ("header", "main", "footer", "nav", "section", "article", "aside", "body", "head")


def fluxio_setup(w):
    w.btnExpandAll.clicked.connect(lambda: (w.treeDom.expandAll(), w.treeOutline.expandAll()))
    w.btnCollapseAll.clicked.connect(lambda: (w.treeDom.collapseAll(), w.treeOutline.collapseAll()))
    w.splitStructure.setSizes([620, 520])
    w.treeDom.header().setStretchLastSection(True)


def fluxio_bold(it, col=0):
    f = it.font(col)
    f.setBold(True)
    it.setFont(col, f)


def fluxio_add_dom(parent, node, depth):
    it = QTreeWidgetItem(parent, [node["label"], node["text"]])
    tag = node["tag"]
    if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
        it.setForeground(0, QBrush(QColor(fluxio_color("accent"))))
        fluxio_bold(it)
    elif tag in FLUXIO_LANDMARKS:
        fluxio_bold(it)
        it.setForeground(0, QBrush(QColor(fluxio_color("ink"))))
    else:
        it.setForeground(0, QBrush(QColor(fluxio_color("info" if tag in ("a", "img", "picture", "video") else "text"))))
    it.setForeground(1, QBrush(QColor(fluxio_color("muted"))))
    if node["children"]:
        it.setText(0, f"{node['label']}   · {len(node['children'])}")
    for ch in node["children"]:
        fluxio_add_dom(it, ch, depth + 1)
    it.setExpanded(depth < 3)


def fluxio_add_outline(parent, node):
    is_p = node["tag"] == "P"
    label = node["label"] if node["tag"] == "AREA" else (f"¶  {node['label']}" if is_p else f"{node['tag']}  {node['label']}")
    it = QTreeWidgetItem(parent, [label, "" if is_p else str(node["paras"]), str(node["words"])])
    if node["tag"] == "AREA":
        fluxio_bold(it)
    elif is_p:
        it.setForeground(0, QBrush(QColor(fluxio_color("muted"))))
    else:
        it.setForeground(0, QBrush(QColor(fluxio_color("accent" if node["tag"] == "H1" else "ink"))))
        if node["tag"] in ("H1", "H2"):
            fluxio_bold(it)
    for ch in node["children"]:
        fluxio_add_outline(it, ch)
    it.setExpanded(not is_p)


def fluxio_render(w):
    url = fx["selected"]
    w.treeDom.clear()
    w.treeOutline.clear()
    page = fx["pages"].get(url)
    if not page or not page.get("dom"):
        msg = "Izaberite jednu stranicu u modulu URL-ovi." if url is None else "Nema HTML strukture za ovaj URL."
        QTreeWidgetItem(w.treeDom, [msg, ""])
        QTreeWidgetItem(w.treeOutline, [msg, "", ""])
        return
    w.treeDom.setUpdatesEnabled(False)
    fluxio_add_dom(w.treeDom, page["dom"], 0)
    w.treeDom.setUpdatesEnabled(True)
    for area in page["outline"]:
        fluxio_add_outline(w.treeOutline, area)
    w.treeDom.setColumnWidth(0, 460)
    hdr = w.treeOutline.header()
    hdr.setStretchLastSection(False)
    hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
    hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
