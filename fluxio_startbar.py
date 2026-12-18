"""
fluxIO systems — traka za početak analize (vrh strana „Analiza sajta“, „Ocena“, „Kvalitet“, „Brzina“, „Vizualizacije“).

  [ Sajt: primer.rs ] [Pronađi stranice] [User-Agent] [▶ Pokreni analizu] [Zaustavi]        [URL liste ▾]
  ┌ URL-ovi za analizu (N) ─────────────────────┐ ┌ Obrađene stranice (N) ───────────────────────┐
  │ [dodaj URL…] [Dodaj]                         │ │ filter · lista sa statusom (klik = stranica)  │
  │ lista: prevuci za redosled, dupli klik =     │ │                                                │
  │ izmena, Delete = brisanje · ↑ ↓ Ukloni Fajl… │ │                                                │
  └──────────────────────────────────────────────┘ └────────────────────────────────────────────────┘

Lista URL-ova je urednik nad Ulaz.txtUrls (isti podaci koje koristi analiza, projekat i Sitemap modul).
"""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (QAbstractItemView, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QMessageBox, QPushButton, QVBoxLayout, QWidget)

import fluxio_core as fc
from fluxio_shared import fluxio_status, fx


def fluxio_btn(text, variant="ghost", size="sm", tip=""):
    b = QPushButton(text)
    if variant:
        b.setProperty("fxVariant", variant)
    if size:
        b.setProperty("fxSize", size)
    b.setToolTip(tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def fluxio_startbar(win):
    import fluxio_crawl_ctrl as ctrl
    from modules.fluxio_mod_input import fluxio_load_file, fluxio_open_sitemap
    inp = fx["modules"]["input"]["w"]
    urls_w = fx["modules"]["urls"]["w"]
    box = QWidget()
    box.setObjectName("fxStartBox")
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(0)

    # --- red 1: početak analize (uvek vidljiv)
    bar = QFrame()
    bar.setObjectName("fxStartBar")
    h = QHBoxLayout(bar)
    h.setContentsMargins(14, 10, 14, 10)
    h.setSpacing(8)
    lbl = QLabel("Sajt")
    lbl.setProperty("fxRole", "fieldLabel")
    site = QLineEdit()
    site.setObjectName("txtStartSite")
    site.setPlaceholderText("primer.rs ili https://primer.rs — Enter pokreće analizu celog sajta")
    site.setClearButtonEnabled(True)
    site.setMinimumWidth(180)
    btn_find = fluxio_btn("Pronađi stranice", tip="Pronalazi sitemap sajta i puni listu URL-ova (analiza ne počinje)")
    inp.cmbUserAgent.setParent(bar)
    inp.cmbUserAgent.setToolTip("Kao koji pregledač/bot se predstavlja analiza")
    btn_go = fluxio_btn("▶  Pokreni analizu", "accent", None, "Analizira listu URL-ova; ako je lista prazna — ceo sajt iz polja „Sajt“ (F5)")
    btn_go.setObjectName("btnStartGo")
    btn_stop = fluxio_btn("Zaustavi", tip="Zaustavi analizu")
    btn_lists = fluxio_btn("URL liste ▾", tip="Prikaži / sakrij listu URL-ova za analizu i obrađene stranice")
    btn_lists.setCheckable(True)
    thr_lbl = QLabel("Niti")
    thr_lbl.setProperty("fxRole", "muted")
    threads = fx["savebar"].spinThreads                 # broj niti je ovde, pored „Pokreni analizu“ (ne u zaglavlju)
    threads.setParent(bar)
    threads.setToolTip("Broj stranica koje se analiziraju paralelno (1–16); prema sajtu ide najviše niti × 3 zahteva odjednom.\n"
                       "Ako server javi opterećenje (429/503/508), analiza sama usporava i to prikazuje u prozoru napretka.\n"
                       "Pauza između zahteva: Podešavanja projekta.")
    threads.setMinimumWidth(56)
    for wdg, st in ((lbl, 0), (site, 1), (btn_find, 0), (inp.cmbUserAgent, 0), (thr_lbl, 0), (threads, 0), (btn_go, 0),
                    (btn_stop, 0), (btn_lists, 0)):
        h.addWidget(wdg, st)
    v.addWidget(bar)

    # --- red 2: liste jedna pored druge (sklopivo)
    panel = QFrame()
    panel.setObjectName("fxUrlPanel")
    ph = QHBoxLayout(panel)
    ph.setContentsMargins(14, 8, 14, 10)
    ph.setSpacing(12)
    left = QFrame()
    left.setProperty("fxDash", "list")
    lv = QVBoxLayout(left)
    lv.setContentsMargins(12, 10, 12, 10)
    lv.setSpacing(6)
    head = QHBoxLayout()
    title = QLabel("URL-ovi za analizu")
    title.setProperty("fxRole", "cardTitle")
    count = QLabel("0")
    count.setProperty("fxRole", "pill")
    head.addWidget(title)
    head.addWidget(count)
    head.addStretch(1)
    for text, slot, tip in (("Fajl…", lambda: fluxio_load_file(inp), "Učitaj .txt / .csv / .xlsx"),
                            ("Sitemap…", fluxio_open_sitemap, "Izaberi grane sitemap-a"),
                            ("Očisti", lambda: inp.txtUrls.clear(), "Isprazni listu")):
        b = fluxio_btn(text, tip=tip, size="xs")
        b.clicked.connect(slot)
        head.addWidget(b)
    lv.addLayout(head)
    add_row = QHBoxLayout()
    add = QLineEdit()
    add.setPlaceholderText("Dodaj URL (ili više, odvojeno razmakom) pa Enter")
    btn_add = fluxio_btn("Dodaj", size="xs")
    add_row.addWidget(add, 1)
    add_row.addWidget(btn_add)
    lv.addLayout(add_row)
    lst = QListWidget()
    lst.setObjectName("lstStartUrls")
    lst.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
    lst.setDefaultDropAction(Qt.DropAction.MoveAction)
    lst.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    lst.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
    lst.setToolTip("Prevuci za promenu redosleda · dupli klik ili F2 = izmena · Delete = ukloni")
    lv.addWidget(lst, 1)
    tools = QHBoxLayout()
    b_up, b_down, b_del = fluxio_btn("↑ Gore", size="xs"), fluxio_btn("↓ Dole", size="xs"), fluxio_btn("Ukloni", size="xs")
    hint = QLabel("Prevuci za redosled · dupli klik = izmena")
    hint.setProperty("fxRole", "muted")
    for b in (b_up, b_down, b_del):
        tools.addWidget(b)
    tools.addStretch(1)
    tools.addWidget(hint)
    lv.addLayout(tools)
    ph.addWidget(left, 1)
    urls_w.setParent(panel)
    urls_w.setProperty("fxDash", "list")
    ph.addWidget(urls_w, 1)
    panel.setMinimumHeight(200)
    panel.setMaximumHeight(270)
    v.addWidget(panel)
    inp.setParent(box)                    # Ulaz modul ostaje (podaci), ali se ne prikazuje posebno
    inp.hide()

    st = {"sync": False}

    def to_text():
        if st["sync"]:
            return
        st["sync"] = True
        inp.txtUrls.setPlainText("\n".join(lst.item(i).text().strip() for i in range(lst.count()) if lst.item(i).text().strip()))
        st["sync"] = False
        count.setText(str(lst.count()))

    def from_text():
        if st["sync"]:
            return
        st["sync"] = True
        lst.clear()
        for u in fc.fluxio_normalize_input(inp.txtUrls.toPlainText().splitlines()):
            it = QListWidgetItem(u)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsEditable)
            lst.addItem(it)
        count.setText(str(lst.count()))
        st["sync"] = False
        btn_lists.setText(f"URL liste ({lst.count()}) ▾")

    def add_urls():
        new = fc.fluxio_normalize_input(add.text().replace(",", " ").split())
        if not new:
            return
        have = {lst.item(i).text() for i in range(lst.count())}
        for u in new:
            if u not in have:
                it = QListWidgetItem(u)
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsEditable)
                lst.addItem(it)
        add.clear()
        to_text()

    def move(delta):
        rows = sorted({lst.row(i) for i in lst.selectedItems()}, reverse=delta > 0)
        if not rows or (delta < 0 and rows[0] == 0) or (delta > 0 and rows[0] == lst.count() - 1):
            return
        for r in rows:
            it = lst.takeItem(r)
            lst.insertItem(r + delta, it)
            it.setSelected(True)
        to_text()

    def remove():
        for it in lst.selectedItems():
            lst.takeItem(lst.row(it))
        to_text()

    def toggle(on):
        panel.setVisible(on)
        fx["settings"].setValue("ui/url_panel", on)

    def go():
        text = site.text().strip()
        has_list = lst.count() > 0
        if text and (not has_list or fc.fluxio_host(text if text.startswith("http") else "https://" + text)
                     not in {fc.fluxio_host(lst.item(i).text()) for i in range(lst.count())}):
            fluxio_quick_site(text)
        elif has_list:
            ctrl.fluxio_start()
        else:
            site.setFocus()
            fluxio_status("Upišite sajt (npr. primer.rs) ili dodajte URL-ove u listu, pa pokrenite analizu.")

    def find():
        text = site.text().strip()
        if not text:
            site.setFocus()
            return
        fluxio_quick_site(text, start=False)
        btn_lists.setChecked(True)

    inp.txtUrls.textChanged.connect(from_text)
    lst.model().rowsMoved.connect(lambda *_: to_text())
    lst.itemChanged.connect(lambda *_: to_text())
    add.returnPressed.connect(add_urls)
    btn_add.clicked.connect(add_urls)
    b_up.clicked.connect(lambda: move(-1))
    b_down.clicked.connect(lambda: move(1))
    b_del.clicked.connect(remove)
    QShortcut(QKeySequence(Qt.Key.Key_Delete), lst, activated=remove, context=Qt.ShortcutContext.WidgetShortcut)
    btn_lists.toggled.connect(toggle)
    site.returnPressed.connect(go)
    btn_go.clicked.connect(go)
    btn_find.clicked.connect(find)
    btn_stop.clicked.connect(ctrl.fluxio_stop)
    btn_lists.setChecked(fx["settings"].value("ui/url_panel", True, bool))
    toggle(btn_lists.isChecked())
    from_text()
    fx["startbar"] = {"box": box, "site": site, "go": btn_go, "stop": btn_stop, "list": lst, "lists_btn": btn_lists}
    btn_stop.setEnabled(False)
    return box


def fluxio_startbar_sync():
    """Posle novog/otvorenog projekta: polje „Sajt“ prati projekat; dugmad prate da li analiza radi."""
    sb = fx.get("startbar")
    if not sb:
        return
    site = fx["project"].get("site", "") if fx.get("project") else ""
    if site and not sb["site"].hasFocus():
        sb["site"].setText(site.split("://", 1)[-1].rstrip("/"))
    busy = bool(fx.get("worker") and fx["worker"].isRunning())
    sb["go"].setEnabled(not busy)
    sb["stop"].setEnabled(busy)


def fluxio_quick_site(site, start=True):
    """Ceo sajt: domen → sitemap → svi URL-ovi u listu → (pokreni analizu). Koristi i Kontrolna tabla i pretraga."""
    import fluxio_crawl_ctrl as ctrl
    from modules.fluxio_mod_input import fluxio_add_urls
    site = site.strip()
    if not site:
        return
    base = site if site.startswith("http") else "https://" + site
    if fx["order"] and start and QMessageBox.question(fx["win"], "Analiza sajta", "Obrisati trenutne rezultate i analizirati sajt "
                                                      f"{fc.fluxio_host(base)}?") != QMessageBox.StandardButton.Yes:
        return
    from fluxio_project import fluxio_project_new
    if start:
        ctrl.fluxio_clear_results()
        fx["project_path"] = ""
        ctrl.fluxio_set_project(fluxio_project_new(name=fc.fluxio_host(base), site=fc.fluxio_base(base)))
        ctrl.fluxio_title()
    inp = fx["modules"]["input"]["w"]
    inp.txtUrls.clear()
    ua = fc.FLUXIO_USER_AGENTS.get(inp.cmbUserAgent.currentText())
    fluxio_status(f"Tražim stranice sajta {fc.fluxio_host(base)} (sitemap)…", "busy")

    def job(worker):
        return {"urls": fc.fluxio_sitemap_discover(fc.fluxio_session(ua), base, worker.fluxio_log.emit, lambda: worker.stop)[1]}

    def done(result):
        ctrl.fluxio_busy(False)
        urls = result.get("urls") or [fc.fluxio_base(base) + "/"]
        fluxio_add_urls(inp, urls)
        fluxio_status(f"Pronađeno {len(urls)} URL-ova{' iz sitemap-a' if result.get('urls') else ' (sitemap nije pronađen — analiziram početnu)'}.")
        if start:
            ctrl.fluxio_start()

    ctrl.fluxio_run(job, done)
