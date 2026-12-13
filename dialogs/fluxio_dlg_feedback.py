"""fluxIO dijalog: Povratna informacija — šalje na FLUXIO_FEEDBACK_URL (POST JSON) ili otvara e-mail. Izgled: ui/dialogs/feedback.ui"""
from urllib.parse import quote

import requests
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QMessageBox

from fluxio_config import FLUXIO_FEEDBACK_URL, FLUXIO_SUPPORT_EMAIL, FLUXIO_VERSION
from fluxio_shared import FluxioWorker, fluxio_load_ui, fx


def fluxio_dlg_feedback(parent=None):
    d = fluxio_load_ui("dialogs", "feedback.ui")
    d.setParent(parent or fx["win"], d.windowFlags())
    d.txtEmail.setText(fx["settings"].value("feedback/email", "", str))
    d.workers = []

    def send():
        msg = d.txtMessage.toPlainText().strip()
        if not msg:
            d.txtMessage.setFocus()
            return
        fx["settings"].setValue("feedback/email", d.txtEmail.text().strip())
        extra = ""
        if d.chkDebug.isChecked():
            from modules.fluxio_mod_debug import fluxio_sysinfo, fluxio_tail
            extra = "\n\n" + fluxio_sysinfo() + "\n" + fluxio_tail(100)
        subject = f"[SEO Checker {FLUXIO_VERSION}] {d.cmbType.currentText()}: {d.txtSubject.text().strip()}"
        if FLUXIO_FEEDBACK_URL:
            payload = {"type": d.cmbType.currentText(), "email": d.txtEmail.text().strip(), "subject": subject,
                       "message": msg, "debug": extra, "version": FLUXIO_VERSION}

            def job(_):
                r = requests.post(FLUXIO_FEEDBACK_URL, json=payload, timeout=20)
                r.raise_for_status()
                return {}

            def done(res):
                if res.get("error"):
                    QMessageBox.warning(d, "Slanje", f"Slanje nije uspelo:\n{res['error']}\n\nPoruka će biti otvorena u e-mail programu.")
                    fluxio_mailto(subject, msg + extra)
                else:
                    QMessageBox.information(d, "Hvala!", "Poruka je poslata. Hvala na povratnoj informaciji!")
                d.accept()

            w = FluxioWorker(job)
            w.fluxio_done.connect(done)
            d.workers.append(w)
            d.btnSend.setEnabled(False)
            w.start()
        else:
            fluxio_mailto(subject, msg + extra)
            d.accept()

    d.btnSend.clicked.connect(send)
    d.btnCancel.clicked.connect(d.reject)
    d.exec()


def fluxio_mailto(subject, body):
    url = f"mailto:{FLUXIO_SUPPORT_EMAIL}?subject={quote(subject)}&body={quote(body[:1800])}"
    QDesktopServices.openUrl(QUrl(url))
