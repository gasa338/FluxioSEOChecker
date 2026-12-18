"""fluxIO dijalog: Preuzimanje slika sa sajta (backup) — sve (po stranicama ili u jedan folder) ili izabrane.
Logika: fluxio_images_dl.py · Izgled se gradi ovde."""
import datetime
import os

from PyQt6.QtCore import QStandardPaths, Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QButtonGroup, QCheckBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                             QMessageBox, QPushButton, QRadioButton, QVBoxLayout)

import fluxio_core as fc
import fluxio_images_dl as dl
from fluxio_shared import fluxio_pages, fluxio_status, fx


def fluxio_default_folder(tag):
    pics = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation) or os.path.expanduser("~")
    host = fc.fluxio_host(fx["order"][0]).replace("www.", "") if fx["order"] else "sajt"
    return os.path.join(pics, f"fluxio-{tag}-{host}-{datetime.date.today()}")


def fluxio_dlg_download_images(parent=None):
    """Sve slike: izbor rasporeda (po stranicama / jedan folder), obima i foldera."""
    if not fluxio_pages():
        QMessageBox.information(parent, "Preuzimanje slika", "Nema rezultata — prvo pokrenite analizu sajta.")
        return
    s = fx["settings"]
    d = QDialog(parent or fx["win"])
    d.setWindowTitle("Preuzimanje slika sa sajta")
    d.setMinimumWidth(560)
    lay = QVBoxLayout(d)
    lay.setContentsMargins(24, 22, 24, 20)
    lay.setSpacing(10)
    t = QLabel("Preuzimanje slika (backup)")
    t.setProperty("fxRole", "panelTitle")
    lay.addWidget(t)
    form = QFormLayout()
    form.setSpacing(8)
    r_pages = QRadioButton("Po stranicama — svaka stranica u svom folderu (001-pocetna, 002-o-nama…)")
    r_flat = QRadioButton("Sve u jedan folder — svaka slika samo jednom")
    g1 = QButtonGroup(d)
    g1.addButton(r_pages)
    g1.addButton(r_flat)
    (r_flat if s.value("images/mode", "pages", str) == "flat" else r_pages).setChecked(True)
    form.addRow("Raspored", r_pages)
    form.addRow("", r_flat)
    sel = fx["selected"]
    r_all = QRadioButton(f"Sve analizirane stranice ({len(fx['order'])})")
    r_one = QRadioButton(f"Samo izabrana stranica: {sel.split('://')[-1][:60]}" if sel else "Samo izabrana stranica (nije izabrana)")
    r_one.setEnabled(bool(sel))
    g2 = QButtonGroup(d)
    g2.addButton(r_all)
    g2.addButton(r_one)
    (r_one if sel else r_all).setChecked(True)
    form.addRow("Stranice", r_all)
    form.addRow("", r_one)
    c_bg = QCheckBox("Pozadinske slike (CSS, inline style, data-*)")
    c_bg.setChecked(s.value("images/bg", True, bool))
    c_ico = QCheckBox("Ikonice i SVG")
    c_ico.setChecked(s.value("images/icons", True, bool))
    c_open = QCheckBox("Otvori folder kada se završi")
    c_open.setChecked(True)
    form.addRow("Uključi", c_bg)
    form.addRow("", c_ico)
    folder = QLineEdit(fluxio_default_folder("slike"))
    pick = QPushButton("Izaberi…")
    pick.setProperty("fxVariant", "ghost")
    pick.setProperty("fxSize", "sm")
    row = QHBoxLayout()
    row.addWidget(folder, 1)
    row.addWidget(pick)
    form.addRow("Folder", row)
    form.addRow("", c_open)
    lay.addLayout(form)
    info = QLabel("")
    info.setProperty("fxRole", "muted")
    info.setWordWrap(True)
    lay.addWidget(info)
    btns = QHBoxLayout()
    btns.addStretch(1)
    cancel, go = QPushButton("Otkaži"), QPushButton("Preuzmi")
    cancel.setProperty("fxVariant", "ghost")
    go.setProperty("fxVariant", "accent")
    btns.addWidget(cancel)
    btns.addWidget(go)
    lay.addLayout(btns)

    def pages():
        return [fx["pages"][sel]] if (r_one.isChecked() and sel in fx["pages"]) else fluxio_pages()

    def update():
        rows = dl.fluxio_image_rows(pages(), c_bg.isChecked(), c_ico.isChecked())
        urls = {u for _, u, _ in rows}
        kb = 0.0
        seen = set()
        for _, u, r in rows:
            if u not in seen and isinstance(r.get("Veličina (KB)"), (int, float)):
                kb += r["Veličina (KB)"]
                seen.add(u)
        files = len(rows) if r_pages.isChecked() else len(urls)
        info.setText(f"{len(urls)} različitih slika sa {len({p for p, _, _ in rows})} stranica · ~{kb / 1024:.1f} MB (poznata veličina) · "
                     f"biće upisano {files} fajlova + slike.csv (spisak: fajl, URL, stranice, ALT, status).")
        go.setEnabled(bool(rows))

    for wdg in (r_pages, r_flat, r_all, r_one, c_bg, c_ico):
        wdg.toggled.connect(lambda _: update())
    pick.clicked.connect(lambda: folder.setText(QFileDialog.getExistingDirectory(d, "Folder za slike", os.path.dirname(folder.text()))
                                                or folder.text()))
    cancel.clicked.connect(d.reject)
    go.clicked.connect(d.accept)
    update()
    if d.exec() != QDialog.DialogCode.Accepted:
        return
    mode = "flat" if r_flat.isChecked() else "pages"
    s.setValue("images/mode", mode)
    s.setValue("images/bg", c_bg.isChecked())
    s.setValue("images/icons", c_ico.isChecked())
    rows = dl.fluxio_image_rows(pages(), c_bg.isChecked(), c_ico.isChecked())
    fluxio_start_download(rows, mode, folder.text().strip(), c_open.isChecked())


def fluxio_download_selected(items, parent=None):
    """Pojedinačno: izabrane slike [(stranica, url_slike, red)] → u izabrani folder (bez podfoldera)."""
    if not items:
        QMessageBox.information(parent, "Preuzimanje slika", "Izaberite jednu ili više slika u tabeli (Ctrl/Shift + klik).")
        return
    root = QFileDialog.getExistingDirectory(parent or fx["win"], f"Folder za {len(items)} izabranih slika",
                                            os.path.dirname(fluxio_default_folder("slike")))
    if root:
        fluxio_start_download(items, "flat", root, True)


def fluxio_start_download(rows, mode, root, open_folder):
    import fluxio_crawl_ctrl as ctrl
    if not root:
        return
    if fx.get("worker") and fx["worker"].isRunning():
        QMessageBox.information(fx["win"], "Preuzimanje slika", "Sačekajte da se završi trenutna analiza.")
        return
    plan = dl.fluxio_plan(rows, mode, root)
    ua = fc.FLUXIO_USER_AGENTS.get(fx["modules"]["input"]["w"].cmbUserAgent.currentText())
    sb = fx["savebar"]
    sb.progressBar.setMaximum(max(1, len(plan)))
    sb.progressBar.setValue(0)

    def job(worker):
        return dl.fluxio_download(plan, root, fc.fluxio_session(ua), 6, worker.fluxio_progress.emit, lambda: worker.stop)

    def progress(i, n, url):
        sb.progressBar.setMaximum(n)
        sb.progressBar.setValue(i)
        fluxio_status(f"Preuzimam slike {i} / {n} — {url[:90]}", "busy")

    def done(res):
        ctrl.fluxio_busy(False)
        if res.get("error"):
            QMessageBox.warning(fx["win"], "Preuzimanje slika", res["error"])
            return
        mb = res["bytes"] / 1024 / 1024
        fluxio_status(f"Slike preuzete: {res['ok']} od {res['total']} ({mb:.1f} MB)"
                      + (f", grešaka {res['failed']}" if res["failed"] else "") + (" — zaustavljeno" if res["stopped"] else "")
                      + f" — {res['root']}", "done")
        if open_folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(res["root"]))

    ctrl.fluxio_run(job, done, on_progress=progress)
