"""
fluxIO dijalog: NAPREDAK ANALIZE (nemodalni prozor — analiza radi i kad se zatvori).

  Analiza sajta — primer.rs                                         [U toku]
  [██████████░░░░░░░░░]  12 / 40 stranica · 0:42 · još ~1:10 · 17 str/min
  ┌ Server ───────────────────────────────────────────────────────────────┐
  │ ● Server odgovara normalno                                             │
  │ 312 zahteva · prosečan odziv 240 ms · poslednji odgovor 200            │
  │ Tempo: 12 istovremeno, bez pauze                                       │
  └────────────────────────────────────────────────────────────────────────┘
  (ako server javi opterećenje: žuto/crveno obaveštenje + šta je aplikacija uradila + preporuka)
  [▸ Više informacija]                                   [Zaustavi] [Zatvori]
   └ Stranice (status, odziv, problemi; dvoklik → otvori u aplikaciji) · Server (događaji) · Log

Stanje servera čita iz fluxio_polite (tajmer 0,5 s). Ponovo se otvara klikom na status/traku napretka u zaglavlju.
"""
import time
from urllib.parse import urlparse

from PyQt6.QtCore import QEvent, QObject, Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QFrame, QHBoxLayout, QHeaderView, QLabel,
                             QPlainTextEdit, QProgressBar, QPushButton, QTableWidget, QTabWidget, QVBoxLayout)

import fluxio_polite as fpol
from fluxio_shared import FLUXIO_SORT_ROLE, FluxioItem, fluxio_color, fluxio_table_enhance, fx

FLUXIO_LEVEL = {   # nivo → (boja iz teme, naslov)
    "ok": ("success", "Server odgovara normalno"),
    "slow": ("warning", "Server sporo odgovara"),
    "slowed": ("warning", "Server je javio opterećenje — analiza je automatski usporena"),
    "blocked": ("error", "Analiza je zaustavljena — server je preopterećen"),
}
FLUXIO_EVENT_KIND = {"overload": ("warning", "Usporeno"), "recover": ("success", "Oporavak"),
                     "blocked": ("error", "Zaustavljeno"), "slow": ("warning", "Sporo"), "info": ("info", "Info")}
FLUXIO_REC_THREADS, FLUXIO_REC_DELAY = 2, 800      # preporuka za osetljiv server


def fluxio_item(text, sort=None):
    it = FluxioItem(str(text))
    if isinstance(sort, (int, float)) and not isinstance(sort, bool):
        it.setData(FLUXIO_SORT_ROLE, float(sort))
    return it


def fluxio_fmt_time(sec):
    sec = int(max(0, sec))
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60}:{sec % 60:02d}"


class FluxioProgressDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Napredak analize")
        self.setModal(False)
        self.setMinimumWidth(640)
        self.t0 = self.t_end = None
        self.total = self.done = 0
        self.state = "idle"            # running / done / stopped / blocked
        self.hosts = set()
        self.ev_seen = 0
        self.alerted = False
        self.rows = {}

        v = QVBoxLayout(self)
        v.setContentsMargins(22, 18, 22, 16)
        v.setSpacing(10)
        top = QHBoxLayout()
        self.lblTitle = QLabel("Analiza sajta")
        self.lblTitle.setProperty("fxRole", "panelTitle")
        self.lblState = QLabel("")
        self.lblState.setProperty("fxRole", "pill")
        top.addWidget(self.lblTitle, 1)
        top.addWidget(self.lblState, 0, Qt.AlignmentFlag.AlignVCenter)
        v.addLayout(top)

        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(10)
        v.addWidget(self.bar)
        self.lblProgress = QLabel("")
        self.lblProgress.setProperty("fxRole", "muted")
        v.addWidget(self.lblProgress)

        self.card = QFrame()
        self.card.setProperty("fxRole", "service")
        cv = QVBoxLayout(self.card)
        cv.setContentsMargins(14, 12, 14, 12)
        cv.setSpacing(4)
        self.lblServer = QLabel("")
        self.lblServer.setTextFormat(Qt.TextFormat.RichText)
        self.lblServer.setWordWrap(True)
        cv.addWidget(self.lblServer)
        self.lblAdvice = QLabel("")
        self.lblAdvice.setTextFormat(Qt.TextFormat.RichText)
        self.lblAdvice.setWordWrap(True)
        self.lblAdvice.hide()
        cv.addWidget(self.lblAdvice)
        adv = QHBoxLayout()
        self.btnApply = QPushButton(f"Primeni preporuku za ovaj projekat (Niti {FLUXIO_REC_THREADS}, Pauza {FLUXIO_REC_DELAY} ms)")
        self.btnApply.setProperty("fxSize", "sm")
        self.btnApply.setProperty("fxVariant", "ghost")
        self.btnApply.setToolTip("Važi od sledeće analize. Može se promeniti u traci (Niti) i u Podešavanjima projekta (Pauza).")
        self.btnApply.clicked.connect(self.fluxio_apply_recommendation)
        self.btnApply.hide()
        adv.addWidget(self.btnApply)
        adv.addStretch(1)
        cv.addLayout(adv)
        v.addWidget(self.card)

        bottom = QHBoxLayout()
        self.btnMore = QPushButton("▸ Više informacija")
        self.btnMore.setProperty("fxVariant", "link")
        self.btnMore.setCheckable(True)
        self.btnMore.toggled.connect(self.fluxio_toggle_more)
        self.chkAuto = QCheckBox("Otvori pri svakoj analizi")
        self.chkAuto.setChecked(fluxio_auto_open())
        self.chkAuto.toggled.connect(lambda on: fx["settings"].setValue("progress/auto", bool(on)))
        self.btnStop = QPushButton("Zaustavi")
        self.btnStop.setProperty("fxVariant", "ghost")
        self.btnStop.clicked.connect(self.fluxio_stop)
        self.btnClose = QPushButton("Zatvori")
        self.btnClose.setProperty("fxVariant", "accent")
        self.btnClose.setToolTip("Analiza nastavlja u pozadini. Ponovo: klik na status/traku napretka u zaglavlju.")
        self.btnClose.clicked.connect(self.hide)
        bottom.addWidget(self.btnMore)
        bottom.addSpacing(12)
        bottom.addWidget(self.chkAuto)
        bottom.addStretch(1)
        bottom.addWidget(self.btnStop)
        bottom.addWidget(self.btnClose)
        v.addLayout(bottom)

        # --- Više informacija
        self.tabs = QTabWidget()
        self.tblPages = self.fluxio_table(["#", "Stranica", "Status", "Odziv (ms)", "Problemi"], "progress_pages")
        self.tblPages.setToolTip("Dvoklik: otvori stranicu u aplikaciji (svi nalazi i detalji).")
        self.tblPages.cellDoubleClicked.connect(self.fluxio_open_page)
        self.tblEvents = self.fluxio_table(["Vreme", "Sajt", "Događaj", "Opis"], "progress_events")
        self.txtLog = QPlainTextEdit()
        self.txtLog.setReadOnly(True)
        self.txtLog.setMaximumBlockCount(2000)
        self.tabs.addTab(self.tblPages, "Stranice")
        self.tabs.addTab(self.tblEvents, "Server")
        self.tabs.addTab(self.txtLog, "Log")
        self.tabs.setMinimumHeight(300)
        self.tabs.hide()
        v.addWidget(self.tabs, 1)

        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.fluxio_tick)
        self.fluxio_tick()

    # ------------------------------------------------------------------ pomoćno
    def fluxio_table(self, cols, name):
        t = QTableWidget(0, len(cols))
        t.setHorizontalHeaderLabels(cols)
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setWordWrap(False)
        t.horizontalHeader().setStretchLastSection(True)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        fluxio_table_enhance(t, name)
        return t

    def fluxio_toggle_more(self, on):
        self.btnMore.setText(("▾ " if on else "▸ ") + "Više informacija")
        self.tabs.setVisible(on)
        if on:
            self.resize(max(self.width(), 860), max(self.height(), 620))
            self.tblPages.setColumnWidth(0, 44)
            self.tblPages.setColumnWidth(1, 430)
            self.tblPages.setColumnWidth(2, 70)
            self.tblPages.setColumnWidth(3, 90)
            self.tblEvents.setColumnWidth(0, 80)
            self.tblEvents.setColumnWidth(1, 150)
            self.tblEvents.setColumnWidth(2, 100)
        QTimer.singleShot(0, lambda: self.fluxio_fit(shrink=not on))

    def fluxio_stop(self):
        import fluxio_crawl_ctrl as ctrl
        ctrl.fluxio_stop()
        self.btnStop.setEnabled(False)

    def fluxio_open_page(self, row, _col):
        it = self.tblPages.item(row, 1)
        if it and it.text() in fx["pages"]:
            from fluxio_shared import fluxio_select_url, fluxio_show_module
            if "findings" in fx.get("modules", {}):
                fluxio_show_module("findings")
            fluxio_select_url(it.text())
            fx["win"].raise_()
            fx["win"].activateWindow()

    def fluxio_apply_recommendation(self):
        sb = fx["savebar"]
        sb.spinThreads.setValue(min(sb.spinThreads.value(), FLUXIO_REC_THREADS))
        sc = fx["project"].setdefault("scope", {})
        sc["delay_ms"] = max(int(sc.get("delay_ms", 0) or 0), FLUXIO_REC_DELAY)
        sc["threads"] = sb.spinThreads.value()
        fx["settings"].setValue("threads", sb.spinThreads.value())
        self.btnApply.setText(f"✓ Primenjeno: Niti {sb.spinThreads.value()}, Pauza {sc['delay_ms']} ms — važi od sledeće analize")
        self.btnApply.setEnabled(False)

    # ------------------------------------------------------------------ tok analize
    def fluxio_begin(self, urls, threads, delay_ms):
        self.t0, self.t_end = time.time(), None
        self.total, self.done = len(urls), 0
        self.state = "running"
        self.hosts = {urlparse(u).netloc.lower() for u in urls if u.startswith("http")}
        self.ev_seen = 0
        self.alerted = False
        self.rows = {}
        with fpol.FLUXIO_EVENTS_LOCK:          # događaji prethodne analize se ne prikazuju
            fpol.FLUXIO_EVENTS.clear()
        self.tblPages.setRowCount(0)
        self.tblEvents.setRowCount(0)
        self.txtLog.clear()
        self.btnStop.setEnabled(True)
        self.btnApply.setEnabled(True)
        self.btnApply.setText(f"Primeni preporuku za ovaj projekat (Niti {FLUXIO_REC_THREADS}, Pauza {FLUXIO_REC_DELAY} ms)")
        site = sorted(self.hosts)[0] if self.hosts else ""
        self.lblTitle.setText(f"Analiza sajta — {site}" + (f" (+{len(self.hosts) - 1})" if len(self.hosts) > 1 else ""))
        self.fluxio_log(f"Pokrenuto: {len(urls)} URL-ova, {threads} stranica paralelno"
                        + (f", pauza {delay_ms} ms" if delay_ms else "") + ".")
        self.timer.start()
        self.fluxio_tick()

    def fluxio_set_total(self, n):
        self.total = n

    def fluxio_progress(self, i, n):
        self.done, self.total = i, n
        self.bar.setMaximum(max(1, n))
        self.bar.setValue(min(i, n))

    def fluxio_page(self, obj):
        meta = (obj.get("meta") or [{}])[0]
        url = obj.get("url", meta.get("URL", ""))
        probs = [p for p in str(meta.get("Problemi", "") or "").split("; ") if p]
        t = self.tblPages
        sort = t.isSortingEnabled()
        t.setSortingEnabled(False)
        r = t.rowCount()
        t.insertRow(r)
        status = meta.get("Status", "")
        vals = [r + 1, url, status, meta.get("Vreme (ms)", ""), len(probs)]
        for c, val in enumerate(vals):
            it = fluxio_item(val, val)
            if c == 2:
                ok = isinstance(status, int) and status < 300
                it.setForeground(QColor(fluxio_color("success" if ok else ("warning" if isinstance(status, int) and status < 400 else "error"))))
            if c == 4:
                it.setToolTip("\n".join(probs[:25]) or "Bez problema")
                if probs:
                    it.setText(f"{len(probs)} — {probs[0][:60]}")
            if c == 3 and isinstance(val, int) and val > 3000:
                it.setForeground(QColor(fluxio_color("warning")))
            t.setItem(r, c, it)
        t.setSortingEnabled(sort)
        if not sort:
            t.scrollToBottom()

    def fluxio_log(self, msg):
        self.txtLog.appendPlainText(time.strftime("%H:%M:%S  ") + msg)

    def fluxio_end(self, result, stopped):
        self.t_end = time.time()
        _, blocked = (result or {}).get("overload") or {}, (result or {}).get("blocked") or []
        self.state = "blocked" if blocked else ("stopped" if stopped else "done")
        self.btnStop.setEnabled(False)
        self.fluxio_tick()
        self.timer.stop()
        self.fluxio_log({"blocked": "Analiza je zaustavljena zbog preopterećenja servera.",
                         "stopped": "Analiza je zaustavljena.", "done": "Analiza je završena."}[self.state])

    # ------------------------------------------------------------------ osvežavanje
    def fluxio_tick(self):
        # napredak
        self.bar.setMaximum(max(1, self.total))
        self.bar.setValue(min(self.done, self.total))
        if self.t0:
            el = (self.t_end or time.time()) - self.t0
            parts = [f"{self.done} / {self.total} stranica", f"proteklo {fluxio_fmt_time(el)}"]
            if self.state == "running" and self.done and self.total > self.done:
                parts.append(f"još oko {fluxio_fmt_time(el / self.done * (self.total - self.done))}")
            if self.done and el > 5:
                parts.append(f"{self.done / el * 60:.0f} str/min")
            self.lblProgress.setText(" · ".join(parts))
        else:
            self.lblProgress.setText("Analiza nije pokrenuta.")
        chip = {"running": "U toku", "done": "Završeno", "stopped": "Zaustavljeno", "blocked": "Zaustavljeno — server",
                "idle": "—"}[self.state]
        self.lblState.setText(chip)

        # događaji
        evs = fpol.fluxio_polite_events(self.ev_seen)
        if evs:
            self.ev_seen += len(evs)
            for e in evs:
                self.fluxio_add_event(e)
            if any(e["kind"] in ("overload", "blocked") for e in evs):
                self.fluxio_alert(evs)

        # server
        states = fpol.fluxio_polite_state()
        main = [s for s in states if s["host"] in self.hosts or s["level"] != "ok"]
        if not main and self.hosts:
            main = fpol.fluxio_polite_state(self.hosts)
        html, worst = [], "ok"
        order = ["ok", "slow", "slowed", "blocked"]
        for s in main[:4]:
            lvl = s["level"]
            worst = max(worst, lvl, key=order.index)
            color, title = FLUXIO_LEVEL[lvl]
            if self.state != "running" and lvl == "slowed":
                title = "Server je tokom analize javio opterećenje — analiza je bila usporena"
            elif self.state != "running" and lvl == "slow":
                title = "Server je sporo odgovarao"
            avg = f"{s['avg_ms']:.0f} ms" if s["avg_ms"] is not None else "—"
            tempo = (f"{s['limit']} istovremeno" + (f" (zadato {s['base_conn']})" if s["limit"] != s["base_conn"] else "")
                     + (f", pauza {s['delay']:.1f} s" if s["delay"] else ", bez pauze")
                     + (f" (zadato {s['base_delay']:.1f} s)" if s["delay"] != s["base_delay"] else ""))
            wait = f" · <b>nastavlja za {s['pause_left']:.0f} s</b>" if s["pause_left"] > 0.5 and self.state == "running" else ""
            over = f" · <span style='color:{fluxio_color('warning')}'>opterećenje javljeno {s['overloads']}×</span>" if s["overloads"] else ""
            html.append(
                f"<div><span style='color:{fluxio_color(color)};font-size:15px'>●</span> "
                f"<b>{title}</b> <span style='color:{fluxio_color('muted')}'>— {s['host']}</span></div>"
                f"<div style='color:{fluxio_color('muted')}'>{s['requests']} zahteva · prosečan odziv {avg} · "
                f"poslednji odgovor {s['last_code'] if s['last_code'] is not None else '—'}{over}</div>"
                f"<div style='color:{fluxio_color('muted')}'>Tempo: {tempo}{wait}</div>")
        if not html:
            html.append(f"<span style='color:{fluxio_color('muted')}'>Stanje servera će se prikazati čim krenu zahtevi.</span>")
        self.lblServer.setText("<br>".join(html))
        hit = worst in ("slowed", "blocked") or any(s["overloads"] for s in main)
        if hit:
            self.lblAdvice.setText(
                f"<div style='color:{fluxio_color('text')}'><b>Šta se desilo:</b> server je odgovorio da je preopterećen "
                "(najčešće deljeni hosting sa ograničenjem procesa/CPU — u cPanel-u se to vidi kao „faults“). "
                "Aplikacija je zato <b>sama smanjila broj istovremenih zahteva i uvela pauzu</b>, sačekala i ponovila "
                "zahteve; čim server ponovo odgovara normalno, tempo se postepeno vraća. "
                + ("Pošto je preopterećenje trajalo i pri najsporijem tempu, analiza je zaustavljena. Sačekajte nekoliko minuta. "
                   if worst == "blocked" else "")
                + "<br><b>Preporuka za ovaj sajt:</b> manje niti i pauza između zahteva.</div>")
        elif worst == "slow":
            self.lblAdvice.setText(f"<div style='color:{fluxio_color('muted')}'>Server odgovara sporije od očekivanog, ali "
                                   "ne javlja grešku — analiza nastavlja normalnim tempom.</div>")
        key = (hit, worst, self.state != "running")
        self.lblAdvice.setVisible(hit or worst == "slow")
        self.btnApply.setVisible(hit)
        if key != getattr(self, "fx_fit_key", None):          # promenio se sadržaj kartice → prozor mora da ga primi
            self.fx_fit_key = key
            QTimer.singleShot(0, self.fluxio_fit)
        fluxio_header_alert(worst if self.state == "running" else None)

    def fluxio_fit(self, shrink=False):
        """Visina po sadržaju (tekst koji se prelama Qt ne uračunava sam u minimum prozora)."""
        lay = self.layout()
        need = lay.totalHeightForWidth(self.width()) if lay.hasHeightForWidth() else lay.totalSizeHint().height()
        if self.tabs.isVisible():
            need = max(need, 620)
        self.setMinimumHeight(min(need, 900))
        if self.height() < need or (shrink and not self.tabs.isVisible()):
            self.resize(self.width(), need)

    def fluxio_add_event(self, e):
        t = self.tblEvents
        r = t.rowCount()
        t.insertRow(r)
        color, label = FLUXIO_EVENT_KIND.get(e["kind"], ("muted", e["kind"]))
        for c, val in enumerate([time.strftime("%H:%M:%S", time.localtime(e["t"])), e["host"], label, e["text"]]):
            it = fluxio_item(val, e["t"] if c == 0 else None)
            if c == 2:
                it.setForeground(QColor(fluxio_color(color)))
            it.setToolTip(e["text"])
            t.setItem(r, c, it)
        t.scrollToBottom()
        self.fluxio_log(f"[{label}] {e['host']}: {e['text']}")

    def fluxio_alert(self, evs):
        """Prvo opterećenje u ovoj analizi: korisnik mora da vidi — otvori prozor (ako je zatvoren) i zabeleži aktivnost."""
        from fluxio_shared import fluxio_activity_add
        last = [e for e in evs if e["kind"] in ("overload", "blocked")][-1]
        if last["kind"] == "blocked" or not self.alerted:
            fluxio_activity_add("Server je javio opterećenje" if last["kind"] == "overload" else "Analiza zaustavljena — server",
                                f"{last['host']}: {last['text']}", "warn")
        if not self.alerted or last["kind"] == "blocked":
            self.alerted = True
            if not self.isVisible():
                self.show()
            self.raise_()


# ---------------------------------------------------------------------- javne funkcije (kontroler analize)

def fluxio_auto_open():
    s = fx.get("settings")
    return str(s.value("progress/auto", "true")).lower() in ("true", "1") if s else True


def fluxio_progress_dialog(create=True):
    d = fx.get("progress_dlg")
    if d is None and create:
        d = FluxioProgressDialog(fx["win"])
        fx["progress_dlg"] = d
        fluxio_header_hook()
    return d


def fluxio_progress_show():
    d = fluxio_progress_dialog()
    d.fluxio_tick()
    d.show()
    d.raise_()
    d.activateWindow()


def fluxio_progress_begin(urls, threads, delay_ms):
    d = fluxio_progress_dialog()
    d.fluxio_begin(urls, threads, delay_ms)
    if fluxio_auto_open():
        d.show()
        d.raise_()


def fluxio_header_alert(level):
    """Status u zaglavlju dok traje analiza: ⚠ kad je server usporen (klik otvara prozor napretka)."""
    sb = fx.get("savebar")
    if not sb:
        return
    level = level if level in ("slowed", "blocked") else None
    if fx.get("server_alert") == level:
        return
    fx["server_alert"] = level              # fluxio_crawl_ctrl.fluxio_on_progress dodaje „⚠ …“ ispred statusa
    if level:
        sb.lblStatus.setText(fluxio_server_prefix() + sb.lblStatus.text())
        sb.lblStatus.setStyleSheet(f"color: {fluxio_color('warning')}; font-weight: 600;")
        sb.lblStatus.setToolTip("Server je javio opterećenje — analiza je automatski usporena. Klik: detalji i preporuka.")
    else:
        sb.lblStatus.setStyleSheet("")
        sb.lblStatus.setToolTip("Klik: napredak analize i stanje servera")


def fluxio_server_prefix():
    return {"slowed": "⚠ Server usporen · ", "blocked": "⚠ Server preopterećen · "}.get(fx.get("server_alert"), "")


class FluxioHeaderClick(QObject):
    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.MouseButtonRelease and ev.button() == Qt.MouseButton.LeftButton:
            if fx.get("progress_dlg") is not None and fx["progress_dlg"].t0:
                fluxio_progress_show()
                return True
        return False


def fluxio_header_hook():
    sb = fx.get("savebar")
    if not sb or getattr(sb, "fx_progress_hook", None):
        return
    sb.fx_progress_hook = FluxioHeaderClick(sb)
    for w in (sb.progressBar, sb.lblStatus, sb.lblStatusDot):
        w.installEventFilter(sb.fx_progress_hook)
        w.setCursor(Qt.CursorShape.PointingHandCursor)
        w.setToolTip("Klik: napredak analize i stanje servera")
