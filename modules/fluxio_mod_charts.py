"""
fluxIO modul: Vizualizacije
Grafikoni (statusi, problemi, slike, asseti, linkovi, brzina) i URL struktura sajta kao stablo.
Grafikoni su isti kao u izveštaju. Izgled: ui/modules/charts.ui
"""
import os
from urllib.parse import urlparse

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QFileDialog, QLabel, QTreeWidgetItem

import fluxio_core as fc
import fluxio_report as fr
from fluxio_charts import fluxio_chart_score
from fluxio_shared import fluxio_dot, fluxio_page_level, fluxio_pages, fluxio_select_url, fluxio_status, fx

KEY = "charts"
TITLE = "Vizualizacije"
AREA = "right"
DETAILS = False   # „Detalji reda“ se automatski sklanja dok je ovaj modul aktivan


def fluxio_setup(w):
    w.images = {}
    w.btnChartsRefresh.clicked.connect(lambda: fluxio_render(w))
    w.btnChartsSave.clicked.connect(lambda: fluxio_save_png(w))
    w.treeUrls.setColumnWidth(0, 380)
    w.treeUrls.setColumnWidth(1, 300)
    w.treeUrls.setColumnWidth(2, 70)
    w.treeUrls.itemDoubleClicked.connect(lambda it, _: it.data(1, Qt.ItemDataRole.UserRole) and fluxio_select_url(it.data(1, Qt.ItemDataRole.UserRole)))


def fluxio_site_pages():
    pages = fluxio_pages()
    if fx["selected"]:
        dom = fc.fluxio_base(fx["selected"])
        pages = [p for p in pages if fc.fluxio_base(p["url"]) == dom]
    return pages


def fluxio_render(w):
    pages = fluxio_site_pages()
    lay = w.layCharts
    while lay.count():
        it = lay.takeAt(0)
        if it.widget():
            it.widget().deleteLater()
    w.images = {}
    if not pages:
        lay.addWidget(QLabel("Pokrenite analizu da biste videli grafikone."), 0, 0)
        w.treeUrls.clear()
        return
    stats = fr.fluxio_site_stats(pages, fx["robots"], fx["vitals"])
    issues = fr.fluxio_site_issues(pages, fx["robots"], fx["vitals"])
    score, _ = fr.fluxio_scores(issues, stats["pages"])
    grade, label = fr.fluxio_grade(score)
    w.images["score"] = fluxio_chart_score(score, grade, label, 560, 230)
    w.images.update(fr.fluxio_chart_images(pages, stats, issues, 560))
    for i, (key, img) in enumerate(w.images.items()):
        lbl = QLabel()
        lbl.setPixmap(QPixmap.fromImage(img))
        lbl.setProperty("fxRole", "chart")
        lbl.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(lbl, i // 2, i % 2)
    lay.setRowStretch(len(w.images) // 2 + 1, 1)
    fluxio_url_tree(w, pages)


def fluxio_url_tree(w, pages):
    t = w.treeUrls
    t.clear()
    hosts = {}
    for p in pages:
        u = urlparse(p["url"])
        root = hosts.get(u.netloc)
        if root is None:
            root = QTreeWidgetItem(t, [u.netloc, "", "", ""])
            f = root.font(0)
            f.setBold(True)
            root.setFont(0, f)
            hosts[u.netloc] = root
        node = root
        parts = [x for x in u.path.split("/") if x] or [""]
        for i, part in enumerate(parts):
            label = "/" + part if part else "/"
            child = next((node.child(c) for c in range(node.childCount()) if node.child(c).text(0) == label), None)
            if child is None:
                child = QTreeWidgetItem(node, [label, "", "", ""])
            node = child
        m = p["meta"][0] if p.get("meta") else {}
        node.setText(1, m.get("Title", "") or p["url"])
        node.setText(2, str(m.get("Status", "")))
        node.setText(3, m.get("Problemi", ""))
        node.setIcon(0, fluxio_dot(fluxio_page_level(p)))
        node.setData(1, Qt.ItemDataRole.UserRole, p["url"])
        node.setToolTip(0, p["url"])
    for i in range(t.topLevelItemCount()):
        fluxio_count(t.topLevelItem(i))
    t.expandToDepth(1)


def fluxio_count(item):
    n = 1 if item.data(1, Qt.ItemDataRole.UserRole) else 0
    for c in range(item.childCount()):
        n += fluxio_count(item.child(c))
    if item.childCount():
        item.setText(0, item.text(0).split("   (")[0] + f"   ({n})")
    return n


def fluxio_save_png(w):
    if not w.images:
        fluxio_render(w)
    if not w.images:
        return
    folder = QFileDialog.getExistingDirectory(fx["win"], "Folder za grafikone")
    if not folder:
        return
    for key, img in w.images.items():
        img.save(os.path.join(folder, f"fluxio-{key}.png"))
    fluxio_status(f"Sačuvano {len(w.images)} grafikona u {folder}", "done")
