"""
fluxIO dijalog: NOVA ANALIZA SAJTA — sve na jednom mestu pre pokretanja.

  Nova analiza sajta
  [ Sajt: primer.rs ____________________ ] [Pronađi stranice]   Pronađeno 124 URL-a u 3 mape sajta
  ┌ Mape sajta (izaberite grane) ───────────┐ ┌ Stranice za analizu (102) ────────────────────────┐
  │ ☑ sitemap_index.xml                     │ │ filter · [Dodaj URL] [Fajl…] [Očisti]              │
  │   ☑ page-sitemap.xml        12          │ │ lista (prevuci za redosled, Delete = ukloni)        │
  │   ☐ post-sitemap.xml        90          │ │                                                     │
  └─────────────────────────────────────────┘ └─────────────────────────────────────────────────────┘
  User-Agent [Chrome ▾] · Niti [4] · Pauza [0 ms] · Najviše stranica [0 = sve] · ☐ robots.txt · ☐ bez ?parametara
  102 stranice · procena oko 2 min                                          [Otkaži] [▶ Pokreni analizu]

Posle „Pokreni“: lista ide u Ulaz (isti podaci kao projekat), podešavanja u projekat, otvara se prozor napretka.
Drugi sajt od trenutnog projekta → novi projekat; isti sajt → projekat (pravila, ključne reči…) se zadržava.
"""
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QHeaderView,
                             QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QSpinBox, QSplitter,
                             QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

import fluxio_core as fc
from fluxio_shared import FluxioWorker, fluxio_status, fx

FLUXIO_SEC_PER_PAGE = 1.2           # gruba procena: sekundi po stranici pri 1 niti


def fluxio_btn(text, variant="ghost", size="sm", tip=""):
    b = QPushButton(text)
    if variant:
        b.setProperty("fxVariant", variant)
    if size:
        b.setProperty("fxSize", size)
    b.setToolTip(tip)
    return b


class FluxioStartDialog(QDialog):
    def __init__(self, parent, site="", discover=False):
        super().__init__(parent)
        self.setWindowTitle("Nova analiza sajta")
        self.resize(1080, 700)
        self.worker = None
        self.nodes = []
        self.node_items = {}
        self.syncing = False
        inp = fx["modules"]["input"]["w"]
        project = fx.get("project") or {}
        sc = project.get("scope", {})

        v = QVBoxLayout(self)
        v.setContentsMargins(22, 18, 22, 16)
        v.setSpacing(10)
        t = QLabel("Nova analiza sajta")
        t.setProperty("fxRole", "panelTitle")
        sub = QLabel("Upišite sajt i kliknite „Pronađi stranice“ — aplikacija čita mapu sajta (sitemap). Izaberite grane i "
                     "stranice, proverite podešavanja i pokrenite analizu.")
        sub.setProperty("fxRole", "muted")
        sub.setWordWrap(True)
        v.addWidget(t)
        v.addWidget(sub)

        row = QHBoxLayout()
        lbl = QLabel("Sajt")
        lbl.setProperty("fxRole", "fieldLabel")
        self.txtSite = QLineEdit(site or (project.get("site", "").split("://", 1)[-1].rstrip("/")))
        self.txtSite.setPlaceholderText("primer.rs ili https://primer.rs")
        self.txtSite.setClearButtonEnabled(True)
        self.txtSite.setMinimumHeight(34)
        self.txtSite.returnPressed.connect(self.fluxio_find)
        self.btnFind = fluxio_btn("Pronađi stranice", "accent", None, "Čita robots.txt i sitemap sajta")
        self.btnFind.clicked.connect(self.fluxio_find)
        self.lblFind = QLabel("")
        self.lblFind.setProperty("fxRole", "muted")
        row.addWidget(lbl)
        row.addWidget(self.txtSite, 2)
        row.addWidget(self.btnFind)
        row.addWidget(self.lblFind, 2)
        v.addLayout(row)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        left = QFrame()
        left.setProperty("fxDash", "card")
        lv = QVBoxLayout(left)
        lv.setContentsMargins(14, 12, 14, 12)
        tl = QLabel("Mape sajta")
        tl.setProperty("fxRole", "cardTitle")
        dl = QLabel("Označite grane čije stranice idu na analizu (npr. stranice i proizvode, bez arhive blogova).")
        dl.setProperty("fxRole", "muted")
        dl.setWordWrap(True)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Mapa", "URL-ova"])
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.itemChanged.connect(self.fluxio_tree_changed)
        lv.addWidget(tl)
        lv.addWidget(dl)
        lv.addWidget(self.tree, 1)
        split.addWidget(left)

        right = QFrame()
        right.setProperty("fxDash", "card")
        rv = QVBoxLayout(right)
        rv.setContentsMargins(14, 12, 14, 12)
        head = QHBoxLayout()
        self.lblList = QLabel("Stranice za analizu")
        self.lblList.setProperty("fxRole", "cardTitle")
        head.addWidget(self.lblList, 1)
        for text, slot, tip in (("Fajl…", self.fluxio_file, "Dodaj URL-ove iz .txt / .csv / .xlsx"),
                                ("Očisti", self.fluxio_clear, "Isprazni listu")):
            b = fluxio_btn(text, tip=tip, size="xs")
            b.clicked.connect(slot)
            head.addWidget(b)
        rv.addLayout(head)
        addrow = QHBoxLayout()
        self.txtAdd = QLineEdit()
        self.txtAdd.setPlaceholderText("Dodaj URL (ili više, razmakom) pa Enter")
        self.txtAdd.returnPressed.connect(self.fluxio_add)
        self.txtFilter = QLineEdit()
        self.txtFilter.setPlaceholderText("Filter…")
        self.txtFilter.setClearButtonEnabled(True)
        self.txtFilter.setMaximumWidth(180)
        self.txtFilter.textChanged.connect(self.fluxio_filter)
        addrow.addWidget(self.txtAdd, 1)
        addrow.addWidget(self.txtFilter)
        rv.addLayout(addrow)
        self.lst = QListWidget()
        self.lst.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.lst.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.lst.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.lst.setToolTip("Prevuci za redosled · Delete = ukloni izabrane")
        self.lst.model().rowsInserted.connect(lambda *_: self.fluxio_update())
        self.lst.model().rowsRemoved.connect(lambda *_: self.fluxio_update())
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self.lst, activated=self.fluxio_remove,
                  context=Qt.ShortcutContext.WidgetShortcut)
        rv.addWidget(self.lst, 1)
        tools = QHBoxLayout()
        bdel = fluxio_btn("Ukloni izabrane", size="xs")
        bdel.clicked.connect(self.fluxio_remove)
        hint = QLabel("Prevuci za redosled · Delete = ukloni")
        hint.setProperty("fxRole", "muted")
        tools.addWidget(bdel)
        tools.addStretch(1)
        tools.addWidget(hint)
        rv.addLayout(tools)
        split.addWidget(right)
        split.setSizes([420, 620])
        v.addWidget(split, 1)

        # --- podešavanja
        opts = QHBoxLayout()
        opts.setSpacing(8)
        self.cmbUa = QComboBox()
        self.cmbUa.addItems([inp.cmbUserAgent.itemText(i) for i in range(inp.cmbUserAgent.count())])
        self.cmbUa.setCurrentText(inp.cmbUserAgent.currentText())
        self.cmbUa.setToolTip("Kao koji pregledač/bot se analiza predstavlja serveru")
        self.spinThreads = QSpinBox()
        self.spinThreads.setRange(1, 16)
        self.spinThreads.setValue(fx["savebar"].spinThreads.value())
        self.spinThreads.setToolTip("Stranica paralelno (prema sajtu najviše niti × 3 zahteva). Mali/deljeni hosting: 1–2.")
        self.spinDelay = QSpinBox()
        self.spinDelay.setRange(0, 10000)
        self.spinDelay.setSingleStep(100)
        self.spinDelay.setSuffix(" ms")
        self.spinDelay.setValue(int(sc.get("delay_ms", 0) or 0))
        self.spinDelay.setToolTip("Pauza između zahteva istom sajtu (0 = bez pauze). Ako server javi opterećenje, analiza sama usporava.")
        self.spinMax = QSpinBox()
        self.spinMax.setRange(0, 100000)
        self.spinMax.setSpecialValueText("sve")
        self.spinMax.setValue(int(sc.get("max_urls", 0) or 0))
        self.spinMax.setToolTip("Najviše stranica u analizi (0 = sve iz liste, do limita licence)")
        self.chkRobots = QCheckBox("Poštuj robots.txt")
        self.chkRobots.setChecked(bool(sc.get("respect_robots")))
        self.chkParams = QCheckBox("Bez URL-ova sa ?parametrima")
        self.chkParams.setChecked(bool(sc.get("ignore_params")))
        for text, wdg in (("User-Agent", self.cmbUa), ("Niti", self.spinThreads), ("Pauza", self.spinDelay),
                          ("Najviše stranica", self.spinMax)):
            l = QLabel(text)
            l.setProperty("fxRole", "muted")
            opts.addWidget(l)
            opts.addWidget(wdg)
            opts.addSpacing(6)
        opts.addWidget(self.chkRobots)
        opts.addWidget(self.chkParams)
        opts.addStretch(1)
        v.addLayout(opts)
        for wdg in (self.spinThreads, self.spinMax):
            wdg.valueChanged.connect(lambda _: self.fluxio_update())
        for wdg, width in ((self.cmbUa, 170), (self.spinThreads, 64), (self.spinDelay, 96), (self.spinMax, 90)):
            wdg.setMinimumHeight(32)
            wdg.setMinimumWidth(width)

        bottom = QHBoxLayout()
        self.lblSum = QLabel("")
        self.lblSum.setProperty("fxRole", "fieldLabel")
        cancel = fluxio_btn("Otkaži", size=None)
        cancel.clicked.connect(self.reject)
        self.btnGo = fluxio_btn("▶  Pokreni analizu", "accent", None, "Pokreće analizu izabranih stranica (F5)")
        self.btnGo.clicked.connect(self.fluxio_go)
        bottom.addWidget(self.lblSum, 1)
        bottom.addWidget(cancel)
        bottom.addWidget(self.btnGo)
        v.addLayout(bottom)

        # postojeća lista (Ulaz) — ako je za isti sajt
        cur = fc.fluxio_normalize_input(inp.txtUrls.toPlainText().splitlines())
        host = self.fluxio_host()
        if cur and (not host or all(fc.fluxio_host(u) == host for u in cur[:20])):
            self.fluxio_set_list(cur)
        self.fluxio_update()
        if discover or (self.txtSite.text().strip() and not cur):
            QTimer.singleShot(0, self.fluxio_find)
        else:
            self.txtSite.setFocus()

    # ------------------------------------------------------------------ lista
    def fluxio_host(self):
        s = self.txtSite.text().strip()
        return fc.fluxio_host(s if s.startswith("http") else "https://" + s) if s else ""

    def fluxio_urls(self):
        return [self.lst.item(i).text().strip() for i in range(self.lst.count()) if self.lst.item(i).text().strip()]

    def fluxio_set_list(self, urls):
        self.lst.clear()
        seen = set()
        for u in urls:
            if u not in seen:
                seen.add(u)
                self.lst.addItem(QListWidgetItem(u))
        self.fluxio_filter(self.txtFilter.text())
        self.fluxio_update()

    def fluxio_add(self):
        new = fc.fluxio_normalize_input(self.txtAdd.text().replace(",", " ").split())
        have = set(self.fluxio_urls())
        for u in new:
            if u not in have:
                self.lst.addItem(QListWidgetItem(u))
        self.txtAdd.clear()

    def fluxio_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Učitaj URL-ove", "", "URL liste (*.txt *.csv *.xlsx *.xlsm);;Svi fajlovi (*)")
        if not path:
            return
        try:
            urls = fc.fluxio_read_url_file(path)
        except Exception as e:
            QMessageBox.warning(self, "Greška", f"Fajl nije moguće pročitati:\n{e}")
            return
        self.fluxio_set_list(self.fluxio_urls() + list(urls))

    def fluxio_clear(self):
        self.lst.clear()
        self.syncing = True
        for it in self.node_items.values():
            it.setCheckState(0, Qt.CheckState.Unchecked)
        self.syncing = False

    def fluxio_remove(self):
        for it in self.lst.selectedItems():
            self.lst.takeItem(self.lst.row(it))

    def fluxio_filter(self, text):
        q = (text or "").strip().lower()
        for i in range(self.lst.count()):
            it = self.lst.item(i)
            it.setHidden(bool(q) and q not in it.text().lower())

    def fluxio_update(self):
        n = self.lst.count()
        mx = self.spinMax.value()
        k = min(n, mx) if mx else n
        sec = k * FLUXIO_SEC_PER_PAGE / max(1, self.spinThreads.value()) + (8 if k else 0)
        when = f"oko {max(1, round(sec / 60))} min" if sec >= 90 else f"oko {int(sec)} s"
        self.lblList.setText(f"Stranice za analizu ({n})")
        self.lblSum.setText(f"{k} {'stranica' if k != 1 else 'stranica'} za analizu · procena {when}"
                            + (f" (od {n} u listi)" if mx and n > mx else "") if k else
                            "Lista je prazna — upišite sajt i kliknite „Pronađi stranice“ ili dodajte URL-ove.")
        self.btnGo.setEnabled(bool(k) and not (self.worker and self.worker.isRunning()))

    # ------------------------------------------------------------------ sitemap
    def fluxio_find(self):
        site = self.txtSite.text().strip()
        if not site:
            self.txtSite.setFocus()
            return
        if self.worker and self.worker.isRunning():
            return
        ua = fc.FLUXIO_USER_AGENTS.get(self.cmbUa.currentText())
        self.btnFind.setEnabled(False)
        self.btnGo.setEnabled(False)
        self.lblFind.setText("Tražim mapu sajta…")

        def job(worker):
            nodes = []
            maps, urls = fc.fluxio_sitemap_discover(fc.fluxio_session(ua), site, worker.fluxio_log.emit, lambda: worker.stop, nodes)
            return {"urls": urls, "nodes": nodes}

        self.worker = FluxioWorker(job)
        self.worker.fluxio_log.connect(lambda m: self.lblFind.setText(m[:90]))
        self.worker.fluxio_done.connect(self.fluxio_found)
        self.worker.start()

    def fluxio_found(self, res):
        self.btnFind.setEnabled(True)
        if res.get("error"):
            self.lblFind.setText(f"Greška: {res['error'][:120]}")
            self.fluxio_update()
            return
        self.nodes = res.get("nodes") or []
        urls = res.get("urls") or []
        site = self.txtSite.text().strip()
        base = fc.fluxio_base(site if site.startswith("http") else "https://" + site)
        self.fluxio_build_tree()
        if urls:
            self.lblFind.setText(f"Pronađeno {len(urls)} URL-ova u {len(self.nodes)} mapa sajta.")
            self.fluxio_set_list(urls)
        else:
            self.lblFind.setText("Mapa sajta nije pronađena — dodata je početna stranica; ostale dodajte ručno ili iz fajla.")
            self.fluxio_set_list([base + "/"])
        self.fluxio_update()

    def fluxio_build_tree(self):
        self.syncing = True
        self.tree.clear()
        self.node_items = {}
        by_url = {n["url"]: n for n in self.nodes}
        for n in self.nodes:
            parent = self.node_items.get(n.get("parent")) if n.get("parent") in by_url else None
            label = n["url"].split("://", 1)[-1]
            count = len(n.get("locs") or []) if n["kind"] == "urlset" else ""
            it = QTreeWidgetItem(parent or self.tree, [label, str(count)])
            it.setToolTip(0, n["url"])
            it.setData(0, Qt.ItemDataRole.UserRole, n["url"])
            flags = it.flags() | Qt.ItemFlag.ItemIsUserCheckable
            if n["kind"] == "index":
                flags |= Qt.ItemFlag.ItemIsAutoTristate
            it.setFlags(flags)
            it.setCheckState(0, Qt.CheckState.Checked)
            self.node_items[n["url"]] = it
        self.tree.expandAll()
        self.syncing = False

    def fluxio_tree_changed(self, it, col):
        if self.syncing or col != 0:
            return
        node = next((n for n in self.nodes if n["url"] == it.data(0, Qt.ItemDataRole.UserRole)), None)
        if not node:
            return
        QTimer.singleShot(0, self.fluxio_sync_from_tree)

    def fluxio_sync_from_tree(self):
        """Lista = URL-ovi označenih urlset mapa (ručno dodati URL-ovi van mapa ostaju)."""
        in_maps = {u for n in self.nodes if n["kind"] == "urlset" for u in n.get("locs") or []}
        chosen = []
        for n in self.nodes:
            it = self.node_items.get(n["url"])
            if n["kind"] == "urlset" and it is not None and it.checkState(0) == Qt.CheckState.Checked:
                chosen += n.get("locs") or []
        manual = [u for u in self.fluxio_urls() if u not in in_maps]
        self.fluxio_set_list(list(dict.fromkeys(manual + chosen)))

    # ------------------------------------------------------------------ pokretanje
    def fluxio_go(self):
        import fluxio_crawl_ctrl as ctrl
        from fluxio_project import fluxio_project_new
        urls = self.fluxio_urls()
        if not urls:
            return
        host = fc.fluxio_host(urls[0])
        project = fx.get("project") or {}
        same = project.get("site") and fc.fluxio_host(project["site"]) == host
        if fx["order"] and not same and QMessageBox.question(
                self, "Nova analiza", f"Trenutni rezultati su za drugi sajt. Napraviti novi projekat za {host}?") \
                != QMessageBox.StandardButton.Yes:
            return
        if not same:
            ctrl.fluxio_clear_results()
            fx["project_path"] = ""
            ctrl.fluxio_set_project(fluxio_project_new(name=host, site=fc.fluxio_base(urls[0])))
            ctrl.fluxio_title()
        sc = fx["project"].setdefault("scope", {})
        sc.update({"delay_ms": self.spinDelay.value(), "max_urls": self.spinMax.value(),
                   "respect_robots": self.chkRobots.isChecked(), "ignore_params": self.chkParams.isChecked()})
        inp = fx["modules"]["input"]["w"]
        inp.cmbUserAgent.setCurrentText(self.cmbUa.currentText())
        fx["savebar"].spinThreads.setValue(self.spinThreads.value())
        inp.txtUrls.setPlainText("\n".join(urls))
        st = fx.get("startbar")
        if st:
            st["site"].setText(host)
        self.accept()
        QTimer.singleShot(0, ctrl.fluxio_start)

    def done(self, r):
        if self.worker and self.worker.isRunning():
            self.worker.stop = True
            self.worker.wait(3000)
        super().done(r)


def fluxio_dlg_start(site="", discover=False, parent=None):
    if fx.get("worker") and fx["worker"].isRunning():
        QMessageBox.information(fx["win"], "Analiza", "Analiza je u toku — sačekajte ili je zaustavite.")
        return False
    d = FluxioStartDialog(parent or fx["win"], site, discover)
    fx["start_dlg"] = d
    ok = d.exec() == QDialog.DialogCode.Accepted
    fx["start_dlg"] = None
    return ok
