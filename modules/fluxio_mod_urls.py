"""
fluxIO modul: URL-ovi
Lista analiziranih stranica sa statusnom tačkom. Izbor stranice filtrira sve ostale module.
Izgled: ui/modules/urls.ui
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QListWidgetItem

from fluxio_shared import fluxio_dot, fluxio_page_level, fluxio_pages, fluxio_refresh, fx

KEY = "urls"
TITLE = "URL-ovi"
AREA = "left"


def fluxio_setup(w):
    w.lstUrls.setTextElideMode(Qt.TextElideMode.ElideNone)
    w.lstUrls.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    w.lstUrls.setHorizontalScrollMode(w.lstUrls.ScrollMode.ScrollPerPixel)
    fluxio_reset(w)
    w.lstUrls.currentItemChanged.connect(lambda cur, _: fluxio_on_select(w, cur))
    w.txtUrlFilter.textChanged.connect(lambda t: fluxio_apply_filter(w, t))


def fluxio_reset(w):
    w.lstUrls.blockSignals(True)
    w.lstUrls.clear()
    item = QListWidgetItem("Sve stranice (0)")
    item.setData(Qt.ItemDataRole.UserRole, None)
    f = item.font()
    f.setBold(True)
    item.setFont(f)
    w.lstUrls.addItem(item)
    w.lstUrls.setCurrentRow(0)
    w.lstUrls.blockSignals(False)
    w.lblUrlCount.setText("0")


def fluxio_page_item(page):
    url = page["url"]
    m = page["meta"][0] if page.get("meta") else {}
    item = QListWidgetItem(fluxio_dot(fluxio_page_level(page)), url.split("://", 1)[-1])
    item.setData(Qt.ItemDataRole.UserRole, url)
    item.setToolTip(f"{url}\n{m.get('Status', '')} · {m.get('Problemi', '') or 'bez problema'}")
    return item


def fluxio_add_page(w, page):
    item = fluxio_page_item(page)
    w.lstUrls.addItem(item)
    text = w.txtUrlFilter.text().strip().lower()
    item.setHidden(bool(text) and text not in page["url"].lower())
    n = len(fx["order"])
    w.lstUrls.item(0).setText(f"Sve stranice ({n})")
    w.lblUrlCount.setText(str(n))


def fluxio_rebuild(w):
    """Ponovo gradi listu (posle analize ili otvaranja projekta) — npr. zbog duplikata/inlinkova."""
    selected = fx["selected"]
    fluxio_reset(w)
    w.lstUrls.blockSignals(True)
    for p in fluxio_pages():
        fluxio_add_page(w, p)
    w.lstUrls.blockSignals(False)
    fluxio_set_current(w, selected)
    fluxio_apply_filter(w, w.txtUrlFilter.text())


def fluxio_set_current(w, url):
    w.lstUrls.blockSignals(True)
    for i in range(w.lstUrls.count()):
        if w.lstUrls.item(i).data(Qt.ItemDataRole.UserRole) == url:
            w.lstUrls.setCurrentRow(i)
            break
    w.lstUrls.blockSignals(False)


def fluxio_apply_filter(w, text):
    text = text.strip().lower()
    for i in range(1, w.lstUrls.count()):
        it = w.lstUrls.item(i)
        it.setHidden(bool(text) and text not in str(it.data(Qt.ItemDataRole.UserRole)).lower())


def fluxio_on_select(w, item):
    fx["selected"] = item.data(Qt.ItemDataRole.UserRole) if item else None
    fluxio_refresh()
