"""
fluxIO modul: Monitoring odziva
Periodično proverava stranice (status, TTFB, ukupno vreme odziva), čuva istoriju i upozorava kada stranica
ne radi ili je sporija od praga. Radi dok je aplikacija otvorena. Izgled: ui/modules/monitor.ui
"""
import logging
import time

from PyQt6.QtCore import QStandardPaths, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox, QSystemTrayIcon

import fluxio_core as fc
import fluxio_monitor as mon
from fluxio_charts import fluxio_chart_line
from fluxio_shared import (FluxioWorker, fluxio_dot, fluxio_license, fluxio_pages, fluxio_status, fluxio_table_bind,
                           fluxio_table_refresh, fluxio_table_values, fx)
from fluxio_summary import fluxio_speed_label

KEY = "monitor"
TITLE = "Monitoring odziva"
AREA = "right"
FLUXIO_INTERVALS = [1, 5, 15, 30, 60]          # minuta
FLUXIO_RANGES = [1, 24, 24 * 7, 24 * 30]       # sati
FLUXIO_MON_COLUMNS = ["URL", "Status", "TTFB (ms)", "Odziv (ms)", "Ocena odziva", "Prosek (ms)", "p90 (ms)",
                      "Max (ms)", "Dostupnost %", "Provera", "Greške", "Poslednja provera"]
log = logging.getLogger("fluxio")


def fluxio_setup(w):
    mon.fluxio_mon_init(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))
    s = fx["settings"]
    w.cmbInterval.setCurrentIndex(int(s.value("monitor/interval", 1)))
    w.spinThreshold.setValue(int(s.value("monitor/threshold", 1500)))
    w.chkNotify.setChecked(s.value("monitor/notify", True, bool))
    w.timer = QTimer(w)
    w.timer.timeout.connect(lambda: fluxio_check(w))
    w.worker = None
    w.tray = None
    w.current = ""
    w.last = {}
    fluxio_table_bind(w.tblMon, FLUXIO_MON_COLUMNS, lambda: fluxio_rows(w), name="monitoring")
    w.tblMon.currentCellChanged.connect(lambda r, *_: fluxio_on_row(w, r))
    w.btnMonStart.clicked.connect(lambda: fluxio_toggle(w))
    w.btnMonCheck.clicked.connect(lambda: fluxio_check(w))
    w.btnMonCsv.clicked.connect(lambda: fluxio_csv(w))
    w.btnMonClear.clicked.connect(lambda: fluxio_clear(w))
    w.cmbRange.currentIndexChanged.connect(lambda _: fluxio_render(w))
    w.cmbSource.currentIndexChanged.connect(lambda _: fluxio_render(w))
    w.splitMonitor.setStretchFactor(0, 1)
    w.splitMonitor.setStretchFactor(1, 0)
    QTimer.singleShot(0, lambda: w.splitMonitor.setSizes([max(220, w.height() - 360), 340]))


def fluxio_targets(w):
    src = w.cmbSource.currentIndex()
    if src == 1 and fx["selected"]:
        urls = [fx["selected"]]
    elif src == 2:
        urls = fc.fluxio_normalize_input(fx["modules"]["input"]["w"].txtUrls.toPlainText().splitlines())
    else:
        urls = [p["url"] for p in fluxio_pages()]
    cap = fluxio_license()["limits"]["monitor_urls"]
    return urls[:cap] if cap else urls


def fluxio_rows(w):
    urls = fluxio_targets(w)
    stats = mon.fluxio_mon_stats(urls, FLUXIO_RANGES[w.cmbRange.currentIndex()])
    rows = []
    for u in urls:
        s = stats.get(u)
        if not s:
            rows.append({"URL": u, "Status": "—", "Poslednja provera": "nije provereno"})
            continue
        ts, status, ttfb, total, err = s["last"]
        rows.append({"URL": u, "Status": status or f"Greška: {err}", "TTFB (ms)": ttfb if ttfb is not None else "",
                     "Odziv (ms)": total if total is not None else "", "Ocena odziva": fluxio_speed_label(total) if status and status < 400 else f"Greška: {status or err}",
                     "Prosek (ms)": s["avg"] or "", "p90 (ms)": s["p90"] or "", "Max (ms)": s["max"] or "",
                     "Dostupnost %": s["uptime"], "Provera": s["checks"], "Greške": s["errors"],
                     "Poslednja provera": time.strftime("%d.%m. %H:%M:%S", time.localtime(ts))})
    return rows


def fluxio_render(w):
    sizes = w.splitMonitor.sizes()
    if sum(sizes) and sizes[0] < 160:
        w.splitMonitor.setSizes([int(sum(sizes) * 0.5), int(sum(sizes) * 0.5)])
    fluxio_table_refresh(w.tblMon)
    for r in range(w.tblMon.rowCount()):
        if w.tblMon.item(r, 0) and w.tblMon.item(r, 0).text() == w.current:
            w.tblMon.setCurrentCell(r, 0)
            break
    fluxio_chart(w)


def fluxio_on_row(w, row):
    if row < 0:
        return
    w.current = fluxio_table_values(w.tblMon, row).get("URL", "")
    fluxio_chart(w)


def fluxio_chart(w):
    url = w.current or (fluxio_targets(w)[:1] or [""])[0]
    hours = FLUXIO_RANGES[w.cmbRange.currentIndex()]
    hist = mon.fluxio_mon_history(url, hours) if url else []
    pts = [(ts, total, bool(st) and st < 400) for ts, st, ttfb, total, err in hist]
    width = max(600, w.lblMonChart.width() - 10)
    img = fluxio_chart_line(f"Vreme odziva — {url or 'izaberite stranicu'}", pts, width, max(160, min(320, w.lblMonChart.height() - 4)),
                            w.spinThreshold.value(), f"{w.cmbRange.currentText()} · {len(pts)} provera")
    w.lblMonChart.setPixmap(QPixmap.fromImage(img))
    vals = [t for _, t, ok in pts if ok and t is not None]
    w.lblMonStats.setText(
        f"Prosek: <b>{round(sum(vals) / len(vals))} ms</b> · min {min(vals)} · max {max(vals)} ms · "
        f"dostupnost <b>{round(100 * len(vals) / len(pts), 1)}%</b>" if vals else
        (f"Svih {len(pts)} provera vratilo je grešku (stranica ne radi)." if pts else "Još nema provera za ovu stranicu."))


def fluxio_toggle(w):
    if w.timer.isActive():
        w.timer.stop()
        w.btnMonStart.setText("Pokreni praćenje")
        fluxio_status("Monitoring zaustavljen.", "done")
        return
    if not fluxio_targets(w):
        QMessageBox.information(fx["win"], "Monitoring", "Nema stranica za praćenje — analizirajte sajt ili unesite listu u modul Ulaz.")
        return
    minutes = FLUXIO_INTERVALS[w.cmbInterval.currentIndex()]
    lim = fluxio_license()["limits"]
    if minutes < lim["monitor_min"]:
        minutes = lim["monitor_min"]
        w.cmbInterval.setCurrentIndex(FLUXIO_INTERVALS.index(minutes) if minutes in FLUXIO_INTERVALS else 2)
        fluxio_status(f"Vaša verzija dozvoljava proveru najčešće na {minutes} min (Pro: 1 min).")
    s = fx["settings"]
    s.setValue("monitor/interval", w.cmbInterval.currentIndex())
    s.setValue("monitor/threshold", w.spinThreshold.value())
    s.setValue("monitor/notify", w.chkNotify.isChecked())
    w.timer.start(minutes * 60 * 1000)
    w.btnMonStart.setText(f"Zaustavi praćenje ({minutes} min)")
    fluxio_check(w)


def fluxio_check(w):
    if w.worker and w.worker.isRunning():
        return
    urls = fluxio_targets(w)
    if not urls:
        return
    ua = fc.FLUXIO_USER_AGENTS.get(fx["modules"]["input"]["w"].cmbUserAgent.currentText())
    w.worker = FluxioWorker(lambda _: mon.fluxio_mon_run(urls, ua))
    w.worker.fluxio_done.connect(lambda rows: fluxio_checked(w, rows))
    w.btnMonCheck.setEnabled(False)
    w.worker.start()


def fluxio_checked(w, rows):
    w.btnMonCheck.setEnabled(True)
    if isinstance(rows, dict):
        log.error("Monitoring: %s", rows.get("error"))
        return
    thr = w.spinThreshold.value()
    alerts = []
    for r in rows:
        down = not r["status"] or r["status"] >= 400
        slow = (r["total_ms"] or 0) > thr
        log.info("Monitoring %s  %s  TTFB %s ms  ukupno %s ms", r["status"] or r["error"], r["url"], r["ttfb_ms"], r["total_ms"])
        prev = w.last.get(r["url"])
        if down or slow:
            alerts.append(f"{'NE RADI' if down else 'SPORO'} — {r['url']} ({r['status'] or r['error']}, {r['total_ms']} ms)")
        elif prev and prev != "ok":
            alerts.append(f"PONOVO RADI — {r['url']} ({r['total_ms']} ms)")
        w.last[r["url"]] = "down" if down else "slow" if slow else "ok"
    fluxio_status(f"Monitoring {time.strftime('%H:%M:%S')}: provereno {len(rows)}, upozorenja {len(alerts)}.",
                  "done" if not alerts else None)
    for a in alerts:
        log.warning("Monitoring: %s", a)
    if alerts and w.chkNotify.isChecked():
        fluxio_notify(w, "fluxIO monitoring", "\n".join(alerts[:5]) + (f"\n… još {len(alerts) - 5}" if len(alerts) > 5 else ""))
    fluxio_render(w)


def fluxio_notify(w, title, text):
    from fluxio_shared import fluxio_activity_add
    fluxio_activity_add(title, text, "warn")
    QApplication.beep()
    if QSystemTrayIcon.isSystemTrayAvailable():
        if not w.tray:
            w.tray = QSystemTrayIcon(fluxio_dot("warning"), fx["win"])
            w.tray.setToolTip("fluxIO Technical SEO Checker — monitoring")
            w.tray.show()
        w.tray.showMessage(title, text, QSystemTrayIcon.MessageIcon.Warning, 8000)


def fluxio_csv(w):
    path, _ = QFileDialog.getSaveFileName(fx["win"], "Istorija odziva (CSV)", "fluxio-monitoring.csv", "CSV (*.csv)")
    if path:
        mon.fluxio_mon_export(path, fluxio_targets(w), FLUXIO_RANGES[w.cmbRange.currentIndex()])
        fluxio_status(f"Istorija sačuvana: {path}", "done")


def fluxio_clear(w):
    if QMessageBox.question(fx["win"], "Obriši istoriju", "Obrisati istoriju provera za prikazane stranice?") == QMessageBox.StandardButton.Yes:
        mon.fluxio_mon_clear(fluxio_targets(w))
        fluxio_render(w)
