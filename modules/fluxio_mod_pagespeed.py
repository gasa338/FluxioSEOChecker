"""
fluxIO modul: PageSpeed — kontrolna tabla za Google PageSpeed Insights (Lighthouse).

Pokreće se POSEBNO, posle osnovne analize, i samo za izabrane stranice — sajtovi sa stotinama stranica nemaju potrebu
da se svaka testira (jedan test traje 15–60 s, na Google serverima).

  ┌ Podešavanje testa ─────────────────────┐ ┌ Stranice za test ───────────────────────────┐
  │ API ključ · Izbor (najvažnije / ručno / │ │ filter · [Predlog] [Sve] [Ništa] · 10 od 120 │
  │ prvih N) · Broj · Uređaj · Kategorije · │ │ ☑ https://sajt.rs/            (inlinkova 54) │
  │ Paralelno · procena · [▶ Pokreni]       │ │ ☐ https://sajt.rs/blog/…                     │
  └─────────────────────────────────────────┘ └──────────────────────────────────────────────┘
  [Perf. mobilni] [Perf. desktop] [Pristupačnost] [Najbolje prakse] [SEO] [Core Web Vitals]
  Rezultati po stranicama (tabela + detalji izabranog testa) · Najveće uštede · Neispunjene provere

Rezultati idu u fx["vitals"] (čuvaju se u projektu) i automatski u izveštaje: generalni pregled, tehnička
specifikacija i ponuda (fluxio_psi_report).
"""
import base64
import html
from concurrent.futures import ThreadPoolExecutor, as_completed

from PyQt6.QtCore import QByteArray, Qt, QUrl
from PyQt6.QtGui import QColor, QImage, QTextDocument
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                             QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QPushButton, QScrollArea,
                             QSpinBox, QSplitter, QTableWidget, QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

import fluxio_pagespeed as ps
from fluxio_core import fluxio_level
from fluxio_psi_report import FLUXIO_PSI_CAT_NAMES, fluxio_fmt_saving, fluxio_psi_color, fluxio_psi_summary
from fluxio_shared import (FLUXIO_SORT_ROLE, FluxioItem, FluxioWorker, fluxio_activity_add, fluxio_color, fluxio_open_url,
                           fluxio_schedule_refresh, fluxio_status, fluxio_table_enhance, fx)

KEY = "pagespeed"
TITLE = "PageSpeed"
AREA = "right"
DETAILS = False
FLUXIO_MODES = [("auto", "Najvažnije stranice (automatski)"), ("manual", "Ručni izbor"), ("first", "Prvih N po redu analize")]
FLUXIO_STRATS = [("mobile",), ("desktop",), ("mobile", "desktop")]
FLUXIO_RESULT_COLS = ["Stranica", "Uređaj", "Perf.", "Prist.", "Prakse", "SEO", "CWV", "LCP", "CLS", "TBT", "Testirano", "Status"]
FLUXIO_SEC_PER_TEST = 30


def fluxio_card(title, sub=""):
    f = QFrame()
    f.setProperty("fxDash", "card")
    v = QVBoxLayout(f)
    v.setContentsMargins(18, 14, 18, 14)
    v.setSpacing(8)
    t = QLabel(title)
    t.setProperty("fxRole", "cardTitle")
    v.addWidget(t)
    if sub:
        s = QLabel(sub)
        s.setProperty("fxRole", "muted")
        s.setWordWrap(True)
        v.addWidget(s)
    return f, v


def fluxio_item(text, sort=None, level=None, tip=None):
    it = FluxioItem("" if text is None else str(text))
    if isinstance(sort, (int, float)) and not isinstance(sort, bool):
        it.setData(FLUXIO_SORT_ROLE, float(sort))
    if level:
        it.setForeground(QColor(fluxio_color(level)))
    if tip:
        it.setToolTip(tip)
    return it


def fluxio_setup(w):
    s = fx["settings"]
    w.worker = None
    w.page_key = None
    w.syncing = False
    root = w.layRoot
    scroll = QScrollArea()
    scroll.setObjectName("scrollHome")
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    host = QWidget()
    host.setObjectName("homeHost")
    v = QVBoxLayout(host)
    v.setContentsMargins(26, 20, 26, 20)
    v.setSpacing(14)
    scroll.setWidget(host)
    root.addWidget(scroll)

    head = QVBoxLayout()
    head.setSpacing(2)
    t = QLabel("PageSpeed — Google Lighthouse")
    t.setProperty("fxRole", "dashTitle")
    sub = QLabel("Brzina, pristupačnost, najbolje prakse i SEO po Google-u, uključujući Core Web Vitals stvarnih korisnika. "
                 "Pokreće se posebno, za stranice koje izaberete — ne opterećuje osnovnu analizu, a rezultati ulaze u izveštaje i ponudu.")
    sub.setProperty("fxRole", "dashSub")
    sub.setWordWrap(True)
    head.addWidget(t)
    head.addWidget(sub)
    v.addLayout(head)

    # --- podešavanje + stranice
    top = QHBoxLayout()
    top.setSpacing(14)
    card, cv = fluxio_card("Podešavanje testa")
    g = QGridLayout()
    g.setHorizontalSpacing(10)
    g.setVerticalSpacing(8)
    w.txtKey = QLineEdit(s.value("psi_key", "", str))
    w.txtKey.setEchoMode(QLineEdit.EchoMode.Password)
    w.txtKey.setPlaceholderText("Google API ključ (obavezan, besplatan)")
    w.txtKey.setClearButtonEnabled(True)
    btnCheck = QPushButton("Proveri ključ")
    btnCheck.setProperty("fxVariant", "ghost")
    btnCheck.setProperty("fxSize", "sm")
    btnCheck.setToolTip("Za par sekundi proverava da li je ključ ispravan i da li je PageSpeed Insights API uključen\n"
                        "(ne troši pravi test).")
    btnCheck.clicked.connect(lambda: fluxio_check_key(w))
    btnGuide = QPushButton("Uputstvo")
    btnGuide.setProperty("fxVariant", "ghost")
    btnGuide.setProperty("fxSize", "sm")
    btnGuide.setToolTip("Kako se pravi besplatan Google API ključ — korak po korak i video.")
    btnGuide.clicked.connect(lambda: fluxio_open_guide())
    keyrow = QHBoxLayout()
    keyrow.addWidget(w.txtKey, 1)
    keyrow.addWidget(btnCheck)
    keyrow.addWidget(btnGuide)
    w.lblKey = QLabel("")
    w.lblKey.setWordWrap(True)
    w.lblKey.setProperty("fxRole", "muted")
    w.lblKey.setText("" if w.txtKey.text().strip() else
                     "Potreban je besplatan Google API ključ — kliknite „Uputstvo“ (oko 3 minuta, jednom).")
    w.lblKey.setVisible(bool(w.lblKey.text()))
    keybox = QVBoxLayout()
    keybox.setSpacing(3)
    keybox.addLayout(keyrow)
    keybox.addWidget(w.lblKey)
    lblK = QLabel("API ključ")
    g.addWidget(lblK, 0, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
    g.addLayout(keybox, 0, 1)
    w.cmbMode = QComboBox()
    for _, label in FLUXIO_MODES:
        w.cmbMode.addItem(label)
    w.cmbMode.setCurrentIndex(int(s.value("psi/mode", 0)))
    w.cmbMode.setToolTip("Najvažnije: početna, pa po jedna najpovezanija stranica iz svake sekcije sajta (/blog, /proizvodi… —\n"
                         "obično isti šablon), pa ostale po broju internih linkova.\nRučni izbor: označite stranice desno.")
    g.addWidget(QLabel("Stranice"), 1, 0)
    g.addWidget(w.cmbMode, 1, 1)
    w.spinCount = QSpinBox()
    w.spinCount.setRange(1, 500)
    w.spinCount.setValue(int(s.value("psi/count", 10)))
    w.spinCount.setSuffix(" stranica")
    g.addWidget(QLabel("Broj"), 2, 0)
    g.addWidget(w.spinCount, 2, 1)
    w.cmbStrat = QComboBox()
    w.cmbStrat.addItems(["Mobilni", "Desktop", "Mobilni i desktop"])
    w.cmbStrat.setCurrentIndex(int(s.value("psi/strategy", 2)))
    w.cmbStrat.setToolTip("Google rangira prema mobilnoj verziji — mobilni test je najvažniji.")
    g.addWidget(QLabel("Uređaj"), 3, 0)
    g.addWidget(w.cmbStrat, 3, 1)
    cats = QHBoxLayout()
    saved = s.value("psi/cats", ",".join(ps.FLUXIO_PSI_CATS), str).split(",")
    w.chkCats = {}
    for cid, label in ps.FLUXIO_PSI_CATS.items():
        chk = QCheckBox(label.replace(" (Lighthouse)", ""))
        chk.setChecked(cid in saved or cid == "performance")
        if cid == "performance":                                # uvek uključeno (osnova testa)
            chk.setToolTip("Performanse se uvek mere (Core Web Vitals).")
            chk.toggled.connect(lambda on, c=chk: c.setChecked(True) if not on else None)
        cats.addWidget(chk)
        w.chkCats[cid] = chk
    cats.addStretch(1)
    g.addWidget(QLabel("Kategorije"), 4, 0)
    g.addLayout(cats, 4, 1)
    w.spinPar = QSpinBox()
    w.spinPar.setRange(1, 4)
    w.spinPar.setValue(int(s.value("psi/parallel", 2)))
    w.spinPar.setToolTip("Koliko testova istovremeno. Google pri svakom testu učitava stranicu sa svih resursima —\n"
                         "za mali/deljeni hosting ostavite 1–2.")
    g.addWidget(QLabel("Paralelno"), 5, 0)
    g.addWidget(w.spinPar, 5, 1)
    g.setColumnStretch(1, 1)
    for wid in (w.txtKey, w.cmbMode, w.spinCount, w.cmbStrat, w.spinPar):
        wid.setMinimumHeight(34)
    cv.addLayout(g)
    w.lblEstimate = QLabel("")
    w.lblEstimate.setProperty("fxRole", "muted")
    w.lblEstimate.setWordWrap(True)
    cv.addWidget(w.lblEstimate)
    w.bar = QProgressBar()
    w.bar.setTextVisible(False)
    w.bar.setFixedHeight(8)
    w.bar.hide()
    cv.addWidget(w.bar)
    w.lblRun = QLabel("")
    w.lblRun.setProperty("fxRole", "muted")
    w.lblRun.setWordWrap(True)
    cv.addWidget(w.lblRun)
    btns = QHBoxLayout()
    w.btnRun = QPushButton("▶ Pokreni PageSpeed")
    w.btnRun.setProperty("fxVariant", "accent")
    w.btnRun.clicked.connect(lambda: fluxio_run(w))
    w.btnStop = QPushButton("Zaustavi")
    w.btnStop.setProperty("fxVariant", "ghost")
    w.btnStop.setEnabled(False)
    w.btnStop.clicked.connect(lambda: fluxio_stop(w))
    btns.addWidget(w.btnRun)
    btns.addWidget(w.btnStop)
    btns.addStretch(1)
    cv.addLayout(btns)
    cv.addStretch(1)
    card.setMinimumWidth(470)
    top.addWidget(card, 5)

    card2, cv2 = fluxio_card("Stranice za test", "Predlog se pravi iz osnovne analize. Označite/odznačite po želji — "
                                                 "ručna izmena prebacuje izbor na „Ručni izbor“.")
    bar2 = QHBoxLayout()
    w.txtPFilter = QLineEdit()
    w.txtPFilter.setPlaceholderText("Filter stranica…")
    w.txtPFilter.setClearButtonEnabled(True)
    w.txtPFilter.textChanged.connect(lambda _: fluxio_filter_pages(w))
    bar2.addWidget(w.txtPFilter, 1)
    for label, fn in (("Predlog", lambda: fluxio_apply_pick(w, force=True)), ("Sve", lambda: fluxio_check_all(w, True)),
                      ("Ništa", lambda: fluxio_check_all(w, False))):
        b = QPushButton(label)
        b.setProperty("fxVariant", "ghost")
        b.setProperty("fxSize", "sm")
        b.clicked.connect(fn)
        bar2.addWidget(b)
    cv2.addLayout(bar2)
    w.lstPages = QListWidget()
    w.lstPages.setMinimumHeight(190)
    w.lstPages.itemChanged.connect(lambda _: fluxio_pages_changed(w))
    cv2.addWidget(w.lstPages, 1)
    w.lblPicked = QLabel("")
    w.lblPicked.setProperty("fxRole", "muted")
    cv2.addWidget(w.lblPicked)
    top.addWidget(card2, 6)
    v.addLayout(top)

    # --- KPI
    kpis = QHBoxLayout()
    kpis.setSpacing(12)
    w.kpi = {}
    for key, label in (("perf_m", "PERFORMANSE · MOBILNI"), ("perf_d", "PERFORMANSE · DESKTOP"), ("a11y", "PRISTUPAČNOST"),
                       ("bp", "NAJBOLJE PRAKSE"), ("seo", "SEO (LIGHTHOUSE)"), ("cwv", "CORE WEB VITALS")):
        f = QFrame()
        f.setProperty("fxDash", "card")
        fv = QVBoxLayout(f)
        fv.setContentsMargins(16, 12, 16, 12)
        fv.setSpacing(2)
        l1 = QLabel(label)
        l1.setProperty("fxRole", "kpiLabel")
        l2 = QLabel("—")
        l2.setProperty("fxRole", "kpiValue")
        l3 = QLabel("")
        l3.setProperty("fxRole", "kpiSub")
        l3.setWordWrap(True)
        for x in (l1, l2, l3):
            fv.addWidget(x)
        kpis.addWidget(f, 1)
        w.kpi[key] = (l2, l3)
    v.addLayout(kpis)

    # --- rezultati
    w.tabs = QTabWidget()
    w.tabs.setMinimumHeight(420)
    split = QSplitter(Qt.Orientation.Horizontal)
    w.tblRes = fluxio_table(FLUXIO_RESULT_COLS, "psi_results")
    w.tblRes.currentCellChanged.connect(lambda r, *_: fluxio_show_detail(w, r))
    w.txtDetail = QTextBrowser()
    w.txtDetail.setOpenExternalLinks(True)
    split.addWidget(w.tblRes)
    split.addWidget(w.txtDetail)
    split.setSizes([760, 420])
    w.tabs.addTab(split, "Rezultati po stranicama")
    w.tblOpps = fluxio_table(["Preporuka", "Stranica", "Moguća ušteda", "Uređaj", "Opis"], "psi_opps")
    w.tabs.addTab(w.tblOpps, "Najveće uštede")
    w.tblFails = fluxio_table(["Kategorija", "Provera", "Stranica"], "psi_fails")
    w.tabs.addTab(w.tblFails, "Neispunjene provere")
    v.addWidget(w.tabs, 1)

    for wid in (w.spinCount, w.spinPar):
        wid.valueChanged.connect(lambda _: fluxio_settings_changed(w))
    for wid in (w.cmbMode, w.cmbStrat):
        wid.currentIndexChanged.connect(lambda _: fluxio_settings_changed(w))
    for chk in w.chkCats.values():
        chk.toggled.connect(lambda _: fluxio_settings_changed(w))
    w.txtKey.editingFinished.connect(lambda: s.setValue("psi_key", w.txtKey.text().strip()))
    fluxio_render(w)


def fluxio_table(cols, name):
    t = QTableWidget(0, len(cols))
    t.setHorizontalHeaderLabels(cols)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    t.setAlternatingRowColors(True)
    t.setWordWrap(False)
    t.horizontalHeader().setStretchLastSection(True)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    fluxio_table_enhance(t, name)
    return t


# ---------------------------------------------------------------------------
# Izbor stranica
# ---------------------------------------------------------------------------

def fluxio_mode(w):
    return FLUXIO_MODES[w.cmbMode.currentIndex()][0]


def fluxio_all_pages():
    return [fx["pages"][u] for u in fx["order"] if u in fx["pages"]]


def fluxio_candidates():
    """[(url, opis)] — stranice iz analize; bez analize: URL-ovi iz liste za analizu."""
    pages = fluxio_all_pages()
    if pages:
        return [(c["url"], f"internih linkova: {c['inlinks']}" + (" · nije indeksabilna" if not c["indexable"] else ""))
                for c in ps.fluxio_psi_candidates(pages)]
    import fluxio_crawl_ctrl as ctrl
    return [(u, "iz liste za analizu (osnovna analiza nije pokrenuta)") for u in ctrl.fluxio_input_urls() if not u.endswith(".xml")]


def fluxio_rebuild_pages(w):
    cands = fluxio_candidates()
    key = tuple(u for u, _ in cands)
    if key == w.page_key:
        return
    w.page_key = key
    saved = set(((fx.get("project") or {}).get("pagespeed") or {}).get("urls") or [])
    tested = {r["URL"]: r for r in fx["vitals"] if r.get("Status") == "OK"}
    w.syncing = True
    w.lstPages.clear()
    for u, note in cands:
        it = QListWidgetItem(u)
        it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        it.setCheckState(Qt.CheckState.Unchecked)
        r = tested.get(u)
        it.setToolTip(note + (f"\nPoslednji test: {r.get('Performanse')}/100 ({r.get('Strategija')})" if r else ""))
        w.lstPages.addItem(it)
    w.syncing = False
    if fluxio_mode(w) == "manual" and saved:
        fluxio_set_checked(w, saved)
    else:
        fluxio_apply_pick(w)


def fluxio_set_checked(w, urls):
    w.syncing = True
    for i in range(w.lstPages.count()):
        it = w.lstPages.item(i)
        it.setCheckState(Qt.CheckState.Checked if it.text() in urls else Qt.CheckState.Unchecked)
    w.syncing = False
    fluxio_update_estimate(w)


def fluxio_apply_pick(w, force=False):
    mode = fluxio_mode(w)
    if mode == "manual" and not force:
        fluxio_update_estimate(w)
        return
    pages = fluxio_all_pages()
    n = w.spinCount.value()
    if pages:
        urls = ps.fluxio_psi_pick(pages, n, "first" if mode == "first" else "auto")
    else:
        urls = [w.lstPages.item(i).text() for i in range(min(n, w.lstPages.count()))]
    fluxio_set_checked(w, set(urls))


def fluxio_check_all(w, on):
    vis = [w.lstPages.item(i) for i in range(w.lstPages.count()) if not w.lstPages.item(i).isHidden()]
    w.syncing = True
    for it in vis:
        it.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
    w.syncing = False
    fluxio_pages_changed(w)


def fluxio_pages_changed(w):
    if w.syncing:
        return
    if fluxio_mode(w) != "manual":                              # ručna izmena → ručni izbor
        w.cmbMode.blockSignals(True)
        w.cmbMode.setCurrentIndex([m for m, _ in FLUXIO_MODES].index("manual"))
        w.cmbMode.blockSignals(False)
        fx["settings"].setValue("psi/mode", w.cmbMode.currentIndex())
    fx["project"].setdefault("pagespeed", {})["urls"] = fluxio_checked(w)
    fluxio_update_estimate(w)


def fluxio_filter_pages(w):
    q = w.txtPFilter.text().strip().lower()
    for i in range(w.lstPages.count()):
        it = w.lstPages.item(i)
        it.setHidden(bool(q) and q not in it.text().lower())


def fluxio_checked(w):
    return [w.lstPages.item(i).text() for i in range(w.lstPages.count())
            if w.lstPages.item(i).checkState() == Qt.CheckState.Checked]


def fluxio_strategies(w):
    return FLUXIO_STRATS[w.cmbStrat.currentIndex()]


def fluxio_update_estimate(w):
    urls = fluxio_checked(w)
    tests = len(urls) * len(fluxio_strategies(w))
    sec = tests * FLUXIO_SEC_PER_TEST / max(1, w.spinPar.value())
    w.lblPicked.setText(f"Izabrano {len(urls)} od {w.lstPages.count()} stranica")
    when = f"oko {max(1, round(sec / 60))} min" if sec >= 60 else f"oko {int(sec)} s"
    w.lblEstimate.setText(f"{tests} {'test' if tests == 1 else 'testova'} ({len(urls)} str. × {len(fluxio_strategies(w))} "
                          f"{'uređaj' if len(fluxio_strategies(w)) == 1 else 'uređaja'}) · {when}. Testove izvršava Google; "
                          "osnovna analiza i rad u aplikaciji nisu blokirani." if tests else "Izaberite bar jednu stranicu.")
    w.btnRun.setEnabled(bool(tests) and not (w.worker and w.worker.isRunning()))


def fluxio_settings_changed(w):
    s = fx["settings"]
    s.setValue("psi/mode", w.cmbMode.currentIndex())
    s.setValue("psi/count", w.spinCount.value())
    s.setValue("psi/strategy", w.cmbStrat.currentIndex())
    s.setValue("psi/parallel", w.spinPar.value())
    s.setValue("psi/cats", ",".join(c for c, chk in w.chkCats.items() if chk.isChecked()))
    w.spinCount.setEnabled(fluxio_mode(w) != "manual")
    fluxio_apply_pick(w)


# ---------------------------------------------------------------------------
# Pokretanje
# ---------------------------------------------------------------------------

def fluxio_run(w):
    urls = fluxio_checked(w)
    if not urls:
        return
    key = w.txtKey.text().strip()
    fx["settings"].setValue("psi_key", key)
    if not key:
        box = QMessageBox(fx["win"])
        box.setWindowTitle("PageSpeed — potreban je API ključ")
        box.setText("Google ne dozvoljava PageSpeed testove bez API ključa.")
        box.setInformativeText("Ključ je besplatan (25.000 testova dnevno) i pravi se jednom, za oko 3 minuta.")
        open_btn = box.addButton("Otvori uputstvo", QMessageBox.ButtonRole.ActionRole)
        box.addButton("Zatvori", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is open_btn:
            fluxio_open_guide()
        w.txtKey.setFocus()
        return
    if fx.get("vworker") and fx["vworker"].isRunning():
        QMessageBox.information(fx["win"], "PageSpeed", "PageSpeed test je već u toku.")
        return
    strategies = fluxio_strategies(w)
    cats = tuple(c for c, chk in w.chkCats.items() if chk.isChecked())
    jobs = [(u, st) for u in urls for st in strategies]
    par = w.spinPar.value()
    fx["project"].setdefault("pagespeed", {})["urls"] = urls

    def job(worker):
        done = ok = 0
        with ThreadPoolExecutor(max_workers=par) as ex:
            futs = {}
            for u, st in jobs:
                futs[ex.submit(lambda u=u, st=st: None if worker.stop else
                               ps.fluxio_pagespeed(u, key, st, cats, stop=lambda: worker.stop))] = (u, st)
            for f in as_completed(futs):
                done += 1
                row = f.result()
                if row:
                    ok += row.get("Status") == "OK"
                    worker.fluxio_item.emit(row)
                u, st = futs[f]
                worker.fluxio_progress.emit(done, len(jobs), f"{'Mobilni' if st == 'mobile' else 'Desktop'} · {u}")
                if worker.stop:
                    for f2 in futs:
                        f2.cancel()
        return {"done": done, "ok": ok, "total": len(jobs)}

    w.worker = FluxioWorker(job)
    fx["vworker"] = w.worker
    w.worker.fluxio_item.connect(lambda row: fluxio_on_row(w, row))
    w.worker.fluxio_progress.connect(lambda i, n, label: fluxio_on_progress(w, i, n, label))
    w.worker.fluxio_done.connect(lambda res: fluxio_on_done(w, res))
    w.btnRun.setEnabled(False)
    w.btnStop.setEnabled(True)
    w.bar.setMaximum(len(jobs))
    w.bar.setValue(0)
    w.bar.show()
    w.lblRun.setText(f"Pokrenuto {len(jobs)} testova ({par} paralelno)… prvi rezultati za oko {FLUXIO_SEC_PER_TEST} s.")
    fluxio_status(f"PageSpeed: {len(jobs)} testova u toku…", "busy")
    w.worker.start()


def fluxio_open_guide(tab="text"):
    from dialogs.fluxio_dlg_guide import fluxio_dlg_guide
    fluxio_dlg_guide("psi_key", fx["win"], tab)


def fluxio_check_key(w):
    """Provera ključa u pozadini (par sekundi); rezultat u labeli ispod polja."""
    key = w.txtKey.text().strip()
    fx["settings"].setValue("psi_key", key)
    if not key:
        w.lblKey.setText("Unesite API ključ — kliknite „Uputstvo“ ako ga još nemate.")
        w.lblKey.show()
        return
    w.lblKey.setStyleSheet("")
    w.lblKey.setText("Proveravam ključ…")
    w.lblKey.show()
    worker = FluxioWorker(lambda _wk: {"res": ps.fluxio_psi_check_key(key)})

    def done(r):
        ok, msg = r.get("res", (None, r.get("error", "")))
        color = fluxio_color("success" if ok else "error" if ok is False else "warning")
        w.lblKey.setText(("✓ " if ok else "✗ " if ok is False else "") + msg)
        w.lblKey.setStyleSheet(f"color: {color}; font-weight: 600;")

    worker.fluxio_done.connect(done)
    w.key_worker = worker                                       # referenca dok nit radi
    worker.start()


def fluxio_stop(w):
    if w.worker and w.worker.isRunning():
        w.worker.stop = True
        w.lblRun.setText("Zaustavljam… testovi koji su već kod Google-a se završavaju.")
        w.btnStop.setEnabled(False)


def fluxio_on_row(w, row):
    fx["vitals"][:] = [r for r in fx["vitals"] if not (r["URL"] == row["URL"] and r.get("Strategija") == row.get("Strategija"))]
    fx["vitals"].append(row)
    fluxio_render(w)
    fluxio_schedule_refresh()


def fluxio_on_progress(w, i, n, label):
    w.bar.setMaximum(n)
    w.bar.setValue(i)
    w.lblRun.setText(f"Završeno {i} / {n} — {label}")
    fluxio_status(f"PageSpeed {i} / {n} — {label}", "busy")


def fluxio_on_done(w, res):
    w.bar.hide()
    w.btnStop.setEnabled(False)
    fluxio_update_estimate(w)
    if res.get("error"):
        w.lblRun.setText(f"Greška: {res['error']}")
        fluxio_status("PageSpeed: greška.", "done")
        return
    failed = res.get("done", 0) - res.get("ok", 0)
    summ = fluxio_psi_summary(fx["vitals"])
    perf = None
    if summ:
        d = summ["devices"].get("Mobilni") or next(iter(summ["devices"].values()))
        perf = d["scores"]["Performanse"]
    text = (f"PageSpeed završen: {res.get('ok', 0)} od {res.get('total', 0)} testova"
            + (f", {failed} neuspešnih" if failed else "") + (f" · mobilni prosek {perf}/100" if perf is not None else ""))
    w.lblRun.setText(text + (" · rezultati su u izveštajima (generalni, tehnički, ponuda)." if res.get("ok") else ""))
    fluxio_status(text, "done")
    fluxio_activity_add("PageSpeed završen", text.split(": ", 1)[-1], "warn" if failed else "done")
    if failed:
        errs = [r.get("Status", "") for r in fx["vitals"] if r.get("Status", "OK") != "OK"]
        if errs:
            w.lblRun.setText(w.lblRun.text() + f"\nPoslednja greška: {errs[-1][:220]}")


# ---------------------------------------------------------------------------
# Prikaz
# ---------------------------------------------------------------------------

def fluxio_render(w):
    fluxio_rebuild_pages(w)
    fluxio_update_estimate(w)
    s = fluxio_psi_summary(fx["vitals"])
    fluxio_render_kpis(w, s)
    fluxio_render_results(w)
    fluxio_render_opps(w, s)


def fluxio_render_kpis(w, s):
    def put(key, val, sub):
        l2, l3 = w.kpi[key]
        l2.setText("—" if val is None else str(val))
        l2.setStyleSheet(f"color: {fluxio_psi_color(val)};" if isinstance(val, (int, float)) else "")
        l3.setText(sub)

    devs = (s or {}).get("devices", {})
    m, d = devs.get("Mobilni"), devs.get("Desktop")
    put("perf_m", m["scores"]["Performanse"] if m else None, f"prosek, {m['n']} str." if m else "nije testirano")
    put("perf_d", d["scores"]["Performanse"] if d else None, f"prosek, {d['n']} str." if d else "nije testirano")
    main = m or d
    for key, col in (("a11y", "Pristupačnost"), ("bp", "Najbolje prakse"), ("seo", "SEO (Lighthouse)")):
        val = main["scores"][col] if main else None
        put(key, val, ("mobilni" if m else "desktop") + " prosek" if val is not None else "kategorija nije testirana" if main else "")
    l2, l3 = w.kpi["cwv"]
    if not main:
        l2.setText("—")
        l2.setStyleSheet("")
        l3.setText("stvarni korisnici (CrUX)")
    elif main["cwv_pass"] or main["cwv_fail"]:
        ok = main["cwv_fail"] == 0
        l2.setText("Prolazi" if ok else "Ne prolazi")
        l2.setStyleSheet(f"color: {fluxio_color('success' if ok else 'error')}; font-size: 22px;")
        l3.setText(f"{main['cwv_pass']} od {main['n']} str. · stvarni korisnici")
    else:
        l2.setText("Nema")
        l2.setStyleSheet(f"color: {fluxio_color('muted')}; font-size: 22px;")
        l3.setText("premalo poseta za Chrome UX Report")


def fluxio_render_results(w):
    t = w.tblRes
    cur = t.currentRow()
    sort = t.isSortingEnabled()
    t.setSortingEnabled(False)
    rows = sorted(fx["vitals"], key=lambda r: (r.get("URL", ""), r.get("Strategija", "")))
    t.setRowCount(len(rows))
    for i, r in enumerate(rows):
        m = r.get("_metrics") or {}
        ok = r.get("Status") == "OK"
        vals = [
            fluxio_item(r["URL"], tip=r["URL"]),
            fluxio_item(r.get("Strategija")),
            *[fluxio_item(r.get(c, ""), r.get(c) if isinstance(r.get(c), int) else None, fluxio_level(r.get(c, ""), c))
              for c in ("Performanse", "Pristupačnost", "Najbolje prakse", "SEO (Lighthouse)")],
            fluxio_item(r.get("CWV ocena", ""), level=fluxio_level(r.get("CWV ocena", ""), "CWV ocena")),
            fluxio_item(str(r.get("LCP (lab)", "")).split(" · ")[-1], m.get("LCP"), fluxio_level(r.get("LCP (lab)", ""))),
            fluxio_item(str(r.get("CLS (lab)", "")).split(" · ")[-1], m.get("CLS"), fluxio_level(r.get("CLS (lab)", ""))),
            fluxio_item(str(r.get("TBT (lab)", "")).split(" · ")[-1], m.get("TBT"), fluxio_level(r.get("TBT (lab)", ""))),
            fluxio_item(str(r.get("_tested", "")).replace("T", " ")[:16]),
            fluxio_item("OK" if ok else r.get("Status", ""), level=None if ok else "error", tip=r.get("Status", "")),
        ]
        for c, it in enumerate(vals):
            it.setData(Qt.ItemDataRole.UserRole, (r["URL"], r.get("Strategija")))
            t.setItem(i, c, it)
    t.setSortingEnabled(sort)
    if rows and t.columnWidth(0) < 200:
        for c, wd in enumerate((330, 70, 50, 50, 56, 46, 90, 66, 60, 70, 120)):
            t.setColumnWidth(c, wd)
    if 0 <= cur < t.rowCount():
        t.selectRow(cur)
    elif rows and not w.txtDetail.toPlainText():
        t.selectRow(0)
    if not rows:
        w.txtDetail.setHtml(f"<div style='color:{fluxio_color('muted')};padding:12px'><b>Još nema PageSpeed rezultata.</b><br><br>"
                            "1. Unesite besplatan Google API ključ — dugme <b>Uputstvo</b> (tekst i video), pa "
                            "<b>Proveri ključ</b>.<br>2. Izaberite koliko i koje stranice (predlog se pravi iz "
                            "osnovne analize).<br>3. Kliknite „▶ Pokreni PageSpeed“.<br><br>Rezultati automatski ulaze u "
                            "generalni izveštaj, tehničku specifikaciju i ponudu.</div>")


def fluxio_render_opps(w, s):
    t = w.tblOpps
    t.setSortingEnabled(False)
    opps = (s or {}).get("opps", [])
    t.setRowCount(len(opps))
    for i, g in enumerate(opps):
        sav = g["max_ms"] * 1000 + g["kb"]
        for c, it in enumerate([fluxio_item(g["title"], tip=g["desc"]), fluxio_item(len(g["pages"]), len(g["pages"])),
                                fluxio_item(fluxio_fmt_saving(g), sav), fluxio_item(", ".join(sorted(g["devices"]))),
                                fluxio_item(g["desc"][:200], tip=g["desc"])]):
            t.setItem(i, c, it)
    t.setSortingEnabled(True)
    if opps and t.columnWidth(0) < 200:
        for c, wd in enumerate((330, 70, 140, 130)):
            t.setColumnWidth(c, wd)
    f = w.tblFails
    f.setSortingEnabled(False)
    rows = [(FLUXIO_PSI_CAT_NAMES.get(cat, cat), g["title"], len(g["pages"]))
            for cat, items in (s or {}).get("fails", {}).items() for g in items.values()]
    f.setRowCount(len(rows))
    for i, (cat, title, n) in enumerate(rows):
        for c, it in enumerate([fluxio_item(cat), fluxio_item(title, tip=title), fluxio_item(n, n)]):
            f.setItem(i, c, it)
    f.setSortingEnabled(True)
    if rows and f.columnWidth(1) < 200:
        f.setColumnWidth(0, 150)
        f.setColumnWidth(1, 520)
    w.tabs.setTabText(1, f"Najveće uštede ({len(opps)})")
    w.tabs.setTabText(2, f"Neispunjene provere ({len(rows)})")


def fluxio_show_detail(w, row):
    it = w.tblRes.item(row, 0) if row >= 0 else None
    if not it:
        return
    url, strat = it.data(Qt.ItemDataRole.UserRole)
    r = next((x for x in fx["vitals"] if x["URL"] == url and x.get("Strategija") == strat), None)
    if not r:
        return
    e = html.escape
    mut = fluxio_color("muted")
    h = [f"<p style='font-size:13px'><b>{e(strat)}</b> · <span style='color:{mut}'>{e(url)}</span></p>"]
    if r.get("Status") != "OK":
        h.append(f"<p style='color:{fluxio_color('error')}'>{e(r.get('Status', ''))}</p>")
        w.txtDetail.setHtml("".join(h))
        return
    h.append("<p>" + " &nbsp; ".join(f"{lbl}: <b style='color:{fluxio_psi_color(r.get(col))}'>{e(str(r.get(col, '—')))}</b>"
                                     for col, lbl in (("Performanse", "Performanse"), ("Pristupačnost", "Pristupačnost"),
                                                      ("Najbolje prakse", "Prakse"), ("SEO (Lighthouse)", "SEO"))) + "</p>")
    h.append("<p>" + "<br>".join(f"{lbl}: <b>{e(str(r.get(col, '') or '—'))}</b>" for col, lbl in
                                 (("LCP (lab)", "LCP"), ("CLS (lab)", "CLS"), ("TBT (lab)", "TBT"), ("FCP (lab)", "FCP"),
                                  ("Speed Index", "Speed Index"), ("INP (field)", "INP (stvarni korisnici)"),
                                  ("CWV ocena", "Core Web Vitals"))) + f"<br><span style='color:{mut}'>{e(r.get('Field izvor', ''))}</span></p>")
    if r.get("_lcp_el"):
        h.append(f"<p style='color:{mut}'>LCP element: <code>{e(r['_lcp_el'][:160])}</code></p>")
    opps = r.get("_opps") or []
    if opps:
        h.append("<h4>Preporuke</h4><ul>")
        for o in opps[:12]:
            sav = " · ".join(x for x in (f"{o['ms']} ms" if o.get("ms") else "", f"{o['kb']} KB" if o.get("kb") else "") if x)
            h.append(f"<li><b>{e(o['title'])}</b>" + (f" — <span style='color:{fluxio_color('warning')}'>{e(sav)}</span>" if sav else "")
                     + (f"<br><span style='color:{mut}'>{e(o.get('desc', '')[:220])}</span>" if o.get("desc") else "") + "</li>")
        h.append("</ul>")
    for cat, lst in (r.get("_fails") or {}).items():
        h.append(f"<h4>{e(FLUXIO_PSI_CAT_NAMES.get(cat, cat))} — neispunjeno ({len(lst)})</h4><ul>"
                 + "".join(f"<li>{e(f['title'])}</li>" for f in lst[:10]) + "</ul>")
    doc = QTextDocument()
    doc.setDefaultFont(w.txtDetail.font())
    shot = r.get("_shot") or ""
    if shot.startswith("data:image"):
        img = QImage.fromData(QByteArray(base64.b64decode(shot.split(",", 1)[1])))
        if not img.isNull():
            doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl("psi://shot"), img)
            h.append(f"<h4>Snimak ekrana (kako ga vidi Google)</h4><p><img src='psi://shot' width='{min(180, img.width())}'></p>")
    doc.setHtml("".join(h))
    w.txtDetail.setDocument(doc)
