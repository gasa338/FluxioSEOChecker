"""
fluxIO modul: Web Vitals
Google PageSpeed Insights: performanse 0–100, LCP/CLS/TBT/FCP (lab) i LCP/CLS/INP/FID (stvarni korisnici).
Izgled: ui/modules/vitals.ui
"""
from PyQt6.QtWidgets import QMessageBox

import fluxio_core as fc
from fluxio_pagespeed import fluxio_pagespeed
from fluxio_shared import FluxioWorker, fluxio_schedule_refresh, fluxio_status, fluxio_table_render, fluxio_table_setup, fx

KEY = "vitals"
TITLE = "Web Vitals"
AREA = "right"


def fluxio_setup(w):
    fluxio_table_setup(w, KEY)
    w.txtApiKey.setText(fx["settings"].value("psi_key", "", str))
    w.btnVitals.clicked.connect(lambda: fluxio_run_vitals(w))


def fluxio_render(w):
    fluxio_table_render(w, KEY)


def fluxio_run_vitals(w):
    url = fx["selected"]
    targets = [url] if url else list(fx["order"])
    if not targets:
        inp = fx["modules"]["input"]["w"]
        targets = fc.fluxio_normalize_input(inp.txtUrls.toPlainText().splitlines())[:1]
    if not targets:
        QMessageBox.information(fx["win"], "Web Vitals", "Nema URL-a za test.")
        return
    if len(targets) > 10 and QMessageBox.question(
            fx["win"], "Web Vitals", f"Pokrenuti PageSpeed za {len(targets)} URL-ova? Svaki test traje 15–40 s.") != QMessageBox.StandardButton.Yes:
        return
    key = w.txtApiKey.text().strip()
    fx["settings"].setValue("psi_key", key)
    strategy = "mobile" if w.cmbStrategy.currentIndex() == 0 else "desktop"

    def job(worker):
        for i, u in enumerate(targets, 1):
            if worker.stop:
                break
            worker.fluxio_log.emit(f"PageSpeed {i}/{len(targets)}: {u}")
            worker.fluxio_item.emit(fluxio_pagespeed(u, key, strategy))
        return {}

    def on_item(row):
        fx["vitals"][:] = [r for r in fx["vitals"] if not (r["URL"] == row["URL"] and r["Strategija"] == row["Strategija"])]
        fx["vitals"].append(row)
        fluxio_schedule_refresh()

    def done(_):
        w.btnVitals.setEnabled(True)
        fluxio_status("PageSpeed završen.", "done")
        fluxio_schedule_refresh()

    worker = FluxioWorker(job)
    worker.fluxio_log.connect(lambda m: fluxio_status(m, "busy"))
    worker.fluxio_item.connect(on_item)
    worker.fluxio_done.connect(done)
    fx["vworker"] = worker
    w.btnVitals.setEnabled(False)
    worker.start()
