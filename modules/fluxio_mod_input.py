"""
fluxIO modul: Ulaz
Lista URL-ova za analizu (ručno ili iz .txt/.csv/.xlsx) i User-Agent.
Pronalaženje sitemap-a je izdvojeno u modul Sitemap (dugme „Sitemap…“).
Izgled: ui/modules/input.ui
"""
import os

from PyQt6.QtWidgets import QFileDialog, QMessageBox

import fluxio_core as fc
from fluxio_shared import fluxio_status, fx

KEY = "input"
TITLE = "Ulaz"
AREA = "left"


def fluxio_setup(w):
    ua = fx["settings"].value("user_agent", "Chrome (desktop)", str)
    if w.cmbUserAgent.findText(ua) >= 0:
        w.cmbUserAgent.setCurrentText(ua)
    w.btnLoadFile.clicked.connect(lambda: fluxio_load_file(w))
    w.btnClearUrls.clicked.connect(w.txtUrls.clear)
    w.btnOpenSitemap.clicked.connect(fluxio_open_sitemap)
    w.txtUrls.textChanged.connect(lambda: w.lblInputCount.setText(
        str(len(fc.fluxio_normalize_input(w.txtUrls.toPlainText().splitlines())))))


def fluxio_open_sitemap():
    m = fx["modules"].get("sitemap")
    if m:
        m["mod"].fluxio_focus(m["w"])


def fluxio_add_urls(w, urls):
    existing = fc.fluxio_normalize_input(w.txtUrls.toPlainText().splitlines())
    w.txtUrls.setPlainText("\n".join(dict.fromkeys(existing + list(urls))))


def fluxio_load_file(w):
    path, _ = QFileDialog.getOpenFileName(fx["win"], "Učitaj URL-ove", "",
                                          "URL liste (*.txt *.csv *.xlsx *.xlsm);;Svi fajlovi (*)")
    if not path:
        return
    try:
        urls = fc.fluxio_read_url_file(path)
    except Exception as e:
        QMessageBox.warning(fx["win"], "Greška", f"Fajl nije moguće pročitati:\n{e}")
        return
    fluxio_add_urls(w, urls)
    fluxio_status(f"Učitano {len(urls)} URL-ova iz {os.path.basename(path)}.", "done")
