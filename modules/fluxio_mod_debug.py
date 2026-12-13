"""
fluxIO modul: Debug konzola
Prikaz loga aplikacije (sve niti), nivo detalja, sistemske informacije, čuvanje i folder logova.
Izgled: ui/modules/debug.ui
"""
import logging
import os
import platform
import sys

from PyQt6.QtCore import PYQT_VERSION_STR, QT_VERSION_STR, QStandardPaths, QUrl
from PyQt6.QtGui import QDesktopServices, QGuiApplication
from PyQt6.QtWidgets import QFileDialog

from fluxio_config import FLUXIO_VERSION
from fluxio_shared import fx

KEY = "debug"
TITLE = "Debug konzola"
AREA = "bottom"
HIDDEN = True


def fluxio_log_dir():
    path = os.path.join(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation), "logs")
    os.makedirs(path, exist_ok=True)
    return path


def fluxio_setup(w):
    w.cmbLevel.setCurrentText(fx["settings"].value("log_level", "INFO", str))
    w.cmbLevel.currentTextChanged.connect(fluxio_set_level)
    fluxio_set_level(w.cmbLevel.currentText())
    fx["log_bridge"].fluxio_line.connect(lambda lvl, line: w.txtLog.appendPlainText(line))
    w.btnSysInfo.clicked.connect(lambda: w.txtLog.appendPlainText(fluxio_sysinfo()))
    w.btnLogCopy.clicked.connect(lambda: QGuiApplication.clipboard().setText(w.txtLog.toPlainText()))
    w.btnLogSave.clicked.connect(lambda: fluxio_save_log(w))
    w.btnLogFolder.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(fluxio_log_dir())))
    w.btnLogClear.clicked.connect(w.txtLog.clear)


def fluxio_set_level(name):
    fx["settings"].setValue("log_level", name)
    logging.getLogger("fluxio").setLevel(getattr(logging, name, logging.INFO))


def fluxio_sysinfo():
    def ver(mod):
        try:
            return __import__(mod).__version__
        except Exception:
            return "—"
    from fluxio_license import fluxio_license_state
    lic = fluxio_license_state(fx["settings"])
    return "\n".join([
        "──── Sistemske informacije ────",
        f"fluxIO Technical SEO Checker {FLUXIO_VERSION}",
        f"OS: {platform.platform()}  ·  Python {sys.version.split()[0]} ({platform.architecture()[0]})",
        f"Qt {QT_VERSION_STR}  ·  PyQt {PYQT_VERSION_STR}",
        f"requests {ver('requests')}  ·  bs4 {ver('bs4')}  ·  lxml {ver('lxml')}  ·  openpyxl {ver('openpyxl')}  ·  Pillow {ver('PIL')}",
        f"Licenca: {lic['label']}",
        f"Podešavanja: {fx['settings'].fileName()}",
        f"Logovi: {fluxio_log_dir()}",
        f"Učitano stranica: {len(fx['order'])}",
        "───────────────────────────────",
    ])


def fluxio_save_log(w):
    path, _ = QFileDialog.getSaveFileName(fx["win"], "Sačuvaj log", "fluxio-debug.log", "Log (*.log *.txt)")
    if path:
        with open(path, "w", encoding="utf-8") as f:
            f.write(fluxio_sysinfo() + "\n" + w.txtLog.toPlainText())


def fluxio_tail(lines=100):
    m = fx["modules"].get(KEY)
    if not m:
        return ""
    return "\n".join(m["w"].txtLog.toPlainText().splitlines()[-lines:])
