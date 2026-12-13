"""fluxIO: Provera ažuriranja — čita JSON sa FLUXIO_UPDATE_URL: {"version", "url", "notes"}."""
import requests
from PyQt6.QtWidgets import QMessageBox

from fluxio_config import FLUXIO_UPDATE_URL, FLUXIO_VERSION
from fluxio_shared import FluxioWorker, fluxio_open_url, fluxio_status, fx


def fluxio_version_tuple(v):
    return tuple(int(x) if x.isdigit() else 0 for x in str(v).strip().lstrip("v").split("."))


def fluxio_check_updates(silent=False):
    def job(_):
        r = requests.get(FLUXIO_UPDATE_URL, timeout=10)
        r.raise_for_status()
        return r.json()

    def done(data):
        fx.pop("update_worker", None)
        if not isinstance(data, dict) or data.get("error") or "version" not in data:
            if not silent:
                QMessageBox.warning(fx["win"], "Ažuriranja",
                                    f"Provera nije uspela.\n\n{(data or {}).get('error', 'Neispravan odgovor servera.')}\n\nAdresa: {FLUXIO_UPDATE_URL}")
            return
        fx["settings"].setValue("updates/last_seen", data["version"])
        if fluxio_version_tuple(data["version"]) > fluxio_version_tuple(FLUXIO_VERSION):
            box = QMessageBox(fx["win"])
            box.setWindowTitle("Dostupna nova verzija")
            box.setText(f"<b>Dostupna je verzija {data['version']}</b> (vi imate {FLUXIO_VERSION}).")
            box.setInformativeText(data.get("notes", ""))
            dl = box.addButton("Preuzmi", QMessageBox.ButtonRole.AcceptRole)
            box.addButton("Kasnije", QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() == dl and data.get("url"):
                fluxio_open_url(data["url"])
        elif not silent:
            QMessageBox.information(fx["win"], "Ažuriranja", f"Imate najnoviju verziju ({FLUXIO_VERSION}).")
        else:
            fluxio_status(f"Verzija {FLUXIO_VERSION} je najnovija.")

    w = FluxioWorker(job)
    w.fluxio_done.connect(done)
    fx["update_worker"] = w
    w.start()
