"""
fluxIO modul: Sitemap
Iz domena pronalazi sve mape sajta (robots.txt → sitemap.xml / sitemap_index.xml / wp-sitemap.xml…),
prikazuje ih kao stablo, a URL-ove kao listu iz koje birate šta ide na analizu (modul Ulaz).
Izgled: ui/modules/sitemap.ui
"""
from urllib.parse import urlparse

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QListWidgetItem, QMessageBox, QTreeWidgetItem

import fluxio_core as fc
from fluxio_crawl_ctrl import fluxio_busy, fluxio_run
from fluxio_shared import fluxio_show_module, fluxio_status, fx

KEY = "sitemap"
TITLE = "Sitemap"
AREA = "right"


def fluxio_setup(w):
    w.txtDomain.setText(fx["settings"].value("domain", "", str))
    w.nodes = []
    w.urls = []
    w.btnSitemap.clicked.connect(lambda: fluxio_find(w))
    w.txtDomain.returnPressed.connect(lambda: fluxio_find(w))
    w.treeMaps.currentItemChanged.connect(lambda cur, _: fluxio_show_urls(w))
    w.txtSitemapFilter.textChanged.connect(lambda _: fluxio_show_urls(w))
    w.btnSmAddAll.clicked.connect(lambda: fluxio_send(w, fluxio_visible(w), replace=False))
    w.btnSmAddSel.clicked.connect(lambda: fluxio_send(w, [i.text() for i in w.lstSitemapUrls.selectedItems()], replace=False))
    w.btnSmReplace.clicked.connect(lambda: fluxio_send(w, fluxio_visible(w), replace=True))
    w.lstSitemapUrls.setTextElideMode(Qt.TextElideMode.ElideNone)
    w.treeMaps.setColumnWidth(0, 330)
    w.treeMaps.setColumnWidth(1, 70)
    w.splitSitemap.setSizes([480, 700])


def fluxio_focus(w):
    """Iz modula Ulaz / menija: prikaži modul i postavi kursor u polje za domen."""
    fluxio_show_module(KEY)
    w.txtDomain.setFocus()
    w.txtDomain.selectAll()


def fluxio_find(w):
    site = w.txtDomain.text().strip()
    if not site:
        w.txtDomain.setFocus()
        return
    fx["settings"].setValue("domain", site)
    ua = fc.FLUXIO_USER_AGENTS.get(fx["modules"]["input"]["w"].cmbUserAgent.currentText())

    def job(worker):
        nodes = []
        maps, urls = fc.fluxio_sitemap_discover(fc.fluxio_session(ua), site, worker.fluxio_log.emit, lambda: worker.stop, nodes)
        return {"maps": maps, "urls": urls, "nodes": nodes}

    def done(result):
        fluxio_busy(False)
        if result.get("error"):
            QMessageBox.warning(fx["win"], "Sitemap", result["error"])
            return
        w.nodes, w.urls = result["nodes"], result["urls"]
        fluxio_fill_tree(w)
        if not w.nodes:
            w.lblSitemapInfo.setText("Sitemap nije pronađen (robots.txt, sitemap.xml, sitemap_index.xml, wp-sitemap.xml…).")
            fluxio_status("Sitemap nije pronađen.", "done")
            return
        w.lblSitemapInfo.setText(f"Pronađeno {len(w.nodes)} mapa · {len(w.urls)} URL-ova. Izaberite mapu levo da filtrirate.")
        fluxio_status(f"Sitemap: {len(w.urls)} URL-ova u {len(w.nodes)} mapa.", "done")

    w.treeMaps.clear()
    w.lstSitemapUrls.clear()
    w.lblSitemapInfo.setText("Tražim sitemap…")
    fluxio_run(job, done)


def fluxio_fill_tree(w):
    t = w.treeMaps
    t.clear()
    root = QTreeWidgetItem(t, [f"Sve mape ({urlparse(w.txtDomain.text() if '://' in w.txtDomain.text() else 'https://' + w.txtDomain.text()).netloc})",
                               "", str(len(w.urls))])
    root.setData(0, Qt.ItemDataRole.UserRole, None)
    f = root.font(0)
    f.setBold(True)
    root.setFont(0, f)
    items = {}
    for n in w.nodes:
        parent = items.get(n["parent"], root)
        label = urlparse(n["url"]).path.rsplit("/", 1)[-1] or n["url"]
        count = len(n["locs"]) if n["kind"] == "urlset" else ""
        it = QTreeWidgetItem(parent, [label, "indeks" if n["kind"] == "index" else "URL-ovi", str(count)])
        it.setToolTip(0, n["url"])
        it.setData(0, Qt.ItemDataRole.UserRole, n["url"])
        items[n["url"]] = it
    for it in items.values():  # zbir za indekse
        if it.text(1) == "indeks":
            it.setText(2, str(fluxio_count(it)))
    t.expandAll()
    t.setCurrentItem(root)
    w.lblSitemapCount.setText(str(len(w.urls)))


def fluxio_count(item):
    total = int(item.text(2)) if item.text(2).isdigit() and item.text(1) != "indeks" else 0
    for c in range(item.childCount()):
        total += fluxio_count(item.child(c))
    return total


def fluxio_branch_urls(w, item):
    if item is None or item.data(0, Qt.ItemDataRole.UserRole) is None:
        return w.urls
    out, stack = [], [item]
    node_by_url = {n["url"]: n for n in w.nodes}
    while stack:
        it = stack.pop()
        n = node_by_url.get(it.data(0, Qt.ItemDataRole.UserRole))
        if n:
            out += n["locs"]
        stack += [it.child(c) for c in range(it.childCount())]
    return list(dict.fromkeys(out))


def fluxio_visible(w):
    return [w.lstSitemapUrls.item(i).text() for i in range(w.lstSitemapUrls.count())]


def fluxio_show_urls(w):
    urls = fluxio_branch_urls(w, w.treeMaps.currentItem())
    q = w.txtSitemapFilter.text().strip().lower()
    if q:
        urls = [u for u in urls if q in u.lower()]
    lst = w.lstSitemapUrls
    lst.setUpdatesEnabled(False)
    lst.clear()
    lst.addItems(urls[:50000])
    lst.setUpdatesEnabled(True)
    w.lblSmShown.setText(str(len(urls)))


def fluxio_send(w, urls, replace=False):
    if not urls:
        QMessageBox.information(fx["win"], "Sitemap", "Nema URL-ova za dodavanje.")
        return
    from modules.fluxio_mod_input import fluxio_add_urls
    inp = fx["modules"]["input"]["w"]
    if replace:
        inp.txtUrls.clear()
    fluxio_add_urls(inp, urls)
    fluxio_status(f"{'Lista zamenjena' if replace else 'Dodato'}: {len(urls)} URL-ova u modul Ulaz. Pokrenite analizu (F5).", "done")
