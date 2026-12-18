"""
fluxIO modul: Slike
Sve slike stranice — <img>, <picture>, pozadine (inline style, data-*, <style>, CSS fajlovi), video poster…
Klik na red prikazuje sliku desno; „Puna veličina“ otvara prozor sa originalom.
Izgled: ui/modules/images.ui
"""
import base64
import html
import io

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication, QPixmap
from PyQt6.QtWidgets import QDialog, QLabel, QScrollArea, QVBoxLayout

import fluxio_core as fc
from fluxio_shared import FluxioWorker, fluxio_open_url, fluxio_table_headers, fluxio_table_render, fluxio_table_setup, fluxio_th, fx

KEY = "images"
TITLE = "Slike"
AREA = "right"
FLUXIO_IMG_CACHE = {}   # url → bytes (poslednjih ~60 slika)


def fluxio_setup(w):
    fluxio_table_setup(w, KEY)
    w.splitImages.setSizes([900, 340])
    w.current = ""
    w.pixmap = None
    w.workers = []
    w.table.currentCellChanged.connect(lambda r, *_: fluxio_on_row(w, r))
    w.btnImgOpen.clicked.connect(lambda: fluxio_open_full(w))
    w.btnImgBrowser.clicked.connect(lambda: w.current and fluxio_open_url(w.current))
    w.btnImgCopy.clicked.connect(lambda: QGuiApplication.clipboard().setText(w.current))
    # preuzimanje slika: sve (po stranicama / jedan folder), izabrani redovi, jedna slika
    from PyQt6.QtGui import QAction
    from PyQt6.QtWidgets import QPushButton
    lay = w.btnCsv.parentWidget().layout()
    for text, slot, tip, variant in (
            ("Preuzmi izabrane", lambda: fluxio_download_selected(w), "Preuzmi slike iz izabranih redova (Ctrl/Shift + klik)", "ghost"),
            ("Preuzmi sve slike…", lambda: fluxio_download_all(), "Backup svih slika sa sajta — po stranicama ili u jedan folder", "accent")):
        btn = QPushButton(text)
        btn.setProperty("fxVariant", variant)
        btn.setProperty("fxSize", "sm")
        btn.setToolTip(tip)
        btn.clicked.connect(slot)
        lay.insertWidget(lay.indexOf(w.btnCsv), btn)
    w.btnImgSave = QPushButton("Sačuvaj sliku…")
    w.btnImgSave.setProperty("fxVariant", "ghost")
    w.btnImgSave.setProperty("fxSize", "sm")
    w.btnImgSave.clicked.connect(lambda: fluxio_save_one(w))
    pl = w.btnImgCopy.parentWidget().layout()
    for i in range(pl.count()):
        it = pl.itemAt(i)
        if it.widget() is w.btnImgCopy or (it.layout() and it.layout().indexOf(w.btnImgCopy) >= 0):
            (it.layout() or pl).addWidget(w.btnImgSave)
            break
    else:
        pl.addWidget(w.btnImgSave)
    act = QAction("Preuzmi sve slike sa sajta…", fx["win"])
    act.triggered.connect(fluxio_download_all)
    fx["win"].menuFile.insertAction(fx["win"].actExportExcel, act)
    for b in (w.btnImgOpen, w.btnImgBrowser, w.btnImgCopy, w.btnImgSave):
        b.setEnabled(False)


def fluxio_download_all():
    from dialogs.fluxio_dlg_images import fluxio_dlg_download_images
    fluxio_dlg_download_images(fx["win"])


def fluxio_download_selected(w):
    from dialogs.fluxio_dlg_images import fluxio_download_selected as dl_selected
    rows = sorted({i.row() for i in w.table.selectedIndexes()})
    items = []
    for r in rows:
        v = fluxio_row_values(w, r)
        u = v.get("Slika", "")
        if u.startswith(("http://", "https://", "data:image")):
            items.append((v.get("URL", ""), u, v))
    dl_selected(items, fx["win"])


def fluxio_save_one(w):
    """Jedna slika (izabrani red) → Sačuvaj kao…"""
    import os
    from PyQt6.QtWidgets import QFileDialog, QMessageBox
    import fluxio_images_dl as dl
    if not w.current:
        return
    name = dl.fluxio_file_name(w.current)
    path, _ = QFileDialog.getSaveFileName(fx["win"], "Sačuvaj sliku", name, "Slike (*.*)")
    if not path:
        return
    try:
        data = FLUXIO_IMG_CACHE.get(w.current)
        ctype = ""
        if data is None:
            data, ctype = dl.fluxio_fetch(fc.fluxio_session(), w.current, getattr(w, "page", ""))
        if not os.path.splitext(path)[1]:
            path += dl.FLUXIO_IMG_EXT.get(ctype, ".jpg")
        with open(path, "wb") as f:
            f.write(data)
    except Exception as e:
        QMessageBox.warning(fx["win"], "Sačuvaj sliku", f"Slika nije sačuvana: {e}")
        return
    from fluxio_shared import fluxio_status
    fluxio_status(f"Slika sačuvana: {path}", "done")


def fluxio_render(w):
    fluxio_table_render(w, KEY)


def fluxio_row_values(w, row):
    headers = fluxio_table_headers(w.table)
    return {h: (w.table.item(row, c).text() if w.table.item(row, c) else "") for c, h in enumerate(headers)}


def fluxio_on_row(w, row):
    if row < 0:
        return
    v = {k: html.escape(x) for k, x in fluxio_row_values(w, row).items()}
    url = html.unescape(v.get("Slika", ""))
    w.current = url if url.startswith(("http", "data:")) else ""
    w.page = html.unescape(v.get("URL", ""))
    info = [f"<b>{v.get('Tip', '')}</b>",
            f"Format: {v.get('Format', '—')} · {v.get('Veličina (KB)', '—')} KB · {v.get('Stvarne dimenzije', '') or '—'}",
            f"ALT: {v.get('ALT', '') or '—'}  <i>({v.get('ALT status', '')})</i>",
            f"Izvor: {v.get('Izvor', '') or '—'}", f"Stranica: {v.get('URL', '')}"]
    if v.get("Napomena"):
        info.append(f"<span style='color:#c98400'>{v['Napomena']}</span>")
    w.lblPreviewInfo.setText(fluxio_th("<br>".join(info)))
    for b in (w.btnImgOpen, w.btnImgBrowser, w.btnImgCopy, w.btnImgSave):
        b.setEnabled(bool(w.current))
    if not w.current:
        w.lblPreview.setPixmap(QPixmap())
        w.lblPreview.setText("Slika nema ispravan URL.")
        return
    if w.current in FLUXIO_IMG_CACHE:
        fluxio_show(w, w.current, FLUXIO_IMG_CACHE[w.current])
        return
    w.lblPreview.setPixmap(QPixmap())
    w.lblPreview.setText("Učitavam sliku…")
    url, page = w.current, getattr(w, "page", "")

    def job(worker):
        if url.startswith("data:"):
            return url, base64.b64decode(url.split(",", 1)[1]) if ";base64" in url[:60] else url.split(",", 1)[1].encode()
        r = fc.fluxio_get_asset(fc.fluxio_session(), url, page, True, timeout=25)
        r.raise_for_status()
        return url, r.content

    worker = FluxioWorker(job)
    worker.fluxio_done.connect(lambda res: fluxio_loaded(w, res))
    worker.finished.connect(lambda: w.workers.remove(worker) if worker in w.workers else None)
    w.workers.append(worker)
    worker.start()


def fluxio_loaded(w, result):
    if isinstance(result, dict):
        if w.current:
            w.lblPreview.setText(f"Slika nije učitana:\n{result.get('error', '')[:200]}")
        return
    url, data = result
    if len(FLUXIO_IMG_CACHE) > 60:
        FLUXIO_IMG_CACHE.pop(next(iter(FLUXIO_IMG_CACHE)))
    FLUXIO_IMG_CACHE[url] = data
    if url == w.current:
        fluxio_show(w, url, data)


def fluxio_pixmap(data):
    pm = QPixmap()
    if pm.loadFromData(data):
        return pm
    if fc.FLUXIO_HAS_PIL:  # npr. AVIF/TIFF koje Qt ne čita → Pillow konverzija
        try:
            from PIL import Image
            buf = io.BytesIO()
            Image.open(io.BytesIO(data)).convert("RGBA").save(buf, "PNG")
            if pm.loadFromData(buf.getvalue()):
                return pm
        except Exception:
            pass
    return None


def fluxio_show(w, url, data):
    pm = fluxio_pixmap(data)
    w.pixmap = pm
    if not pm:
        w.lblPreview.setPixmap(QPixmap())
        w.lblPreview.setText("Format nije moguće prikazati — otvorite u pregledaču.")
        return
    box = w.lblPreview.size()
    w.lblPreview.setPixmap(pm.scaled(max(200, box.width() - 8), max(160, box.height() - 8),
                                     Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
    w.lblPreview.setToolTip(f"{pm.width()}×{pm.height()} px · {round(len(data) / 1024, 1)} KB")


def fluxio_open_full(w):
    if not w.pixmap:
        return
    dlg = QDialog(fx["win"])
    dlg.setWindowTitle(f"{w.current.rsplit('/', 1)[-1][:80]} — {w.pixmap.width()}×{w.pixmap.height()} px")
    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(0, 0, 0, 0)
    area = QScrollArea()
    area.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl = QLabel()
    lbl.setPixmap(w.pixmap)
    area.setWidget(lbl)
    lay.addWidget(area)
    screen = QGuiApplication.primaryScreen().availableGeometry()
    dlg.resize(min(w.pixmap.width() + 40, screen.width() - 80), min(w.pixmap.height() + 40, screen.height() - 120))
    dlg.exec()
