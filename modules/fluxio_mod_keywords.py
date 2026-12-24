"""
fluxIO modul: KLJUČNE REČI I SADRŽAJ (Pro / Agency — u besplatnoj verziji zaključano).

  ┌ Ključne reči sajta ──────────┐ ┌ [Stranice] [Ključne reči] ─────────────────────────────────────────┐
  │ nakit                        │ │ Stranica · Status · Tražene · Nedostaju · Nađene · Pogodaka · Gustina │
  │ zlatni prsten …              │ ├ Sadržaj stranice (označene reči) ─────────────────────────────────────┤
  ├ Stranice i obavezne reči ────┤ │ legenda: ■ nakit 12  ■ prsten 4 (oblici)  ✗ ogrlica                    │
  │ /prstenje/ │ prsten, zlatni  │ │ URL · Title · Opis · Header / Sadržaj / Footer — H1…H6, tekst, ALT     │
  │ [+ Dodaj] [+ Izabrana] [−]   │ └────────────────────────────────────────────────────────────────────────┘
  │ ☑ Oblici reči  Šablon: Učitaj… Sačuvaj…                                                                 │

Podešavanje: fx["project"]["keywords"] (čuva se u .fxseo) i šablon .fxkw. Logika: fluxio_keywords.py.
"""
import html
import os

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLabel,
                             QMessageBox, QPlainTextEdit, QPushButton, QSplitter, QStackedWidget, QTableWidget,
                             QTableWidgetItem, QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

import fluxio_keywords as kwm
from fluxio_shared import (FLUXIO_SORT_ROLE, FluxioItem, fluxio_color, fluxio_license, fluxio_select_url, fluxio_status,
                           fluxio_table_enhance, fluxio_upsell, fx)

KEY = "keywords"
TITLE = "Ključne reči"
AREA = "right"
DETAILS = False
FLUXIO_PAGE_COLS = ["Stranica", "Status", "Tražene", "Nedostaju", "Nađene reči", "Pogodaka", "Gustina %", "Reči"]
FLUXIO_KW_COLS = ["Ključna reč", "Stranica", "U Title", "U H1", "Pojavljivanja", "Oblici na sajtu"]
FLUXIO_CACHE = {"key": None, "res": None}


def fluxio_licensed():
    return bool(fluxio_license()["limits"].get("keywords"))


def fluxio_kw_result():
    """Analiza ključnih reči za trenutni projekat (keš dok se ne promene stranice ili podešavanje). None ako nema reči."""
    import json
    project = fx.get("project") or {}
    if not kwm.fluxio_kw_has(project):
        return None
    cfg = kwm.fluxio_kw_config(project)
    key = (json.dumps(cfg, sort_keys=True, ensure_ascii=False), len(fx["order"]), id(fx["pages"]), fx.get("kw_gen", 0))
    if FLUXIO_CACHE["key"] != key:
        pages = [fx["pages"][u] for u in fx["order"] if u in fx["pages"]]
        FLUXIO_CACHE["res"] = kwm.fluxio_kw_analyze(pages, cfg)
        FLUXIO_CACHE["key"] = key
    return FLUXIO_CACHE["res"]


def fluxio_item(text, sort=None, level=None, tip=None, data=None):
    it = FluxioItem("" if text is None else str(text))
    if isinstance(sort, (int, float)) and not isinstance(sort, bool):
        it.setData(FLUXIO_SORT_ROLE, float(sort))
    if level:
        it.setForeground(QColor(fluxio_color(level)))
    if tip:
        it.setToolTip(tip)
    if data is not None:
        it.setData(Qt.ItemDataRole.UserRole, data)
    return it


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


def fluxio_btn(text, variant="ghost", tip=""):
    b = QPushButton(text)
    b.setProperty("fxVariant", variant)
    b.setProperty("fxSize", "sm")
    b.setToolTip(tip)
    return b


# ---------------------------------------------------------------------------
# Izgled
# ---------------------------------------------------------------------------

def fluxio_setup(w):
    w.syncing = False
    w.cur_url = None
    w.timer = QTimer(w)
    w.timer.setSingleShot(True)
    w.timer.setInterval(700)
    w.timer.timeout.connect(lambda: fluxio_apply(w))
    w.stack = QStackedWidget()
    w.layRoot.addWidget(w.stack)
    w.stack.addWidget(fluxio_lock_page(w))
    main = QWidget()
    w.stack.addWidget(main)
    mv = QVBoxLayout(main)
    mv.setContentsMargins(0, 0, 0, 0)
    mv.setSpacing(0)

    bar = QFrame()
    bar.setProperty("fxRole", "modbar")
    bh = QHBoxLayout(bar)
    bh.setContentsMargins(12, 6, 12, 6)
    bh.setSpacing(8)
    w.lblStats = QLabel("")
    w.lblStats.setProperty("fxRole", "muted")
    w.chkVariants = QCheckBox("Oblici reči")
    w.chkVariants.setToolTip("Pronalazi i druge oblike: jednina/množina, padeži, bez kvačica, ćirilica\n"
                             "(prsten → prstena, prstenje; ogrlica → ogrlice; minđuše → minduse).\n"
                             "Isključeno = samo tačno upisan oblik.")
    w.chkVariants.setChecked(True)
    w.chkVariants.toggled.connect(lambda _: fluxio_changed(w))
    bload = fluxio_btn("Učitaj šablon…", tip="Učitaj ključne reči i pravila po stranicama iz .fxkw fajla")
    bsave = fluxio_btn("Sačuvaj šablon…", tip="Sačuvaj ključne reči i pravila po stranicama kao .fxkw šablon\n"
                                               "(za isti sajt kasnije ili sličan sajt). Uz projekat se čuvaju automatski.")
    bload.clicked.connect(lambda: fluxio_tpl_load(w))
    bsave.clicked.connect(lambda: fluxio_tpl_save(w))
    bh.addWidget(w.lblStats, 1)
    bh.addWidget(w.chkVariants)
    bh.addWidget(bload)
    bh.addWidget(bsave)
    mv.addWidget(bar)

    split = QSplitter(Qt.Orientation.Horizontal)
    split.setChildrenCollapsible(False)
    mv.addWidget(split, 1)

    # --- levo: podešavanje
    left = QWidget()
    lv = QVBoxLayout(left)
    lv.setContentsMargins(12, 10, 8, 10)
    lv.setSpacing(6)
    t1 = QLabel("Ključne reči sajta")
    t1.setProperty("fxRole", "cardTitle")
    d1 = QLabel("Jedna po redu (ili zarezom). Fraze su dozvoljene: „zlatni prsten“. Prate se na svim stranicama.")
    d1.setProperty("fxRole", "muted")
    d1.setWordWrap(True)
    w.txtGlobal = QPlainTextEdit()
    w.txtGlobal.setPlaceholderText("nakit\nzlatni prsten\nogrlica\nminđuše")
    w.txtGlobal.setMaximumHeight(150)
    w.txtGlobal.textChanged.connect(lambda: fluxio_changed(w))
    t2 = QLabel("Stranice i reči koje moraju da se pojave")
    t2.setProperty("fxRole", "cardTitle")
    d2 = QLabel("Stranica: putanja (/prstenje/), ceo URL ili šablon (*/prstenje/*). Reči: zarezom. "
                "Dupli klik na ćeliju = izmena.")
    d2.setProperty("fxRole", "muted")
    d2.setWordWrap(True)
    w.tblRules = QTableWidget(0, 2)
    w.tblRules.setHorizontalHeaderLabels(["Stranica", "Reči"])
    w.tblRules.verticalHeader().setVisible(False)
    w.tblRules.horizontalHeader().setStretchLastSection(True)
    w.tblRules.setColumnWidth(0, 150)
    w.tblRules.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
                               | QAbstractItemView.EditTrigger.AnyKeyPressed)
    w.tblRules.itemChanged.connect(lambda _: fluxio_changed(w))
    rb = QHBoxLayout()
    for label, fn, tip in (("+ Dodaj", lambda: fluxio_add_rule(w, ""), "Novo pravilo"),
                           ("+ Izabrana stranica", lambda: fluxio_add_rule(w, None), "Pravilo za stranicu izabranu levo/u tabeli"),
                           ("Ukloni", lambda: fluxio_remove_rule(w), "Ukloni izabrano pravilo")):
        b = fluxio_btn(label, tip=tip)
        b.clicked.connect(fn)
        rb.addWidget(b)
    rb.addStretch(1)
    for wdg in (t1, d1, w.txtGlobal, t2, d2):
        lv.addWidget(wdg)
    lv.addWidget(w.tblRules, 1)
    lv.addLayout(rb)
    left.setMinimumWidth(300)
    split.addWidget(left)

    # --- desno: rezultati + sadržaj
    right = QSplitter(Qt.Orientation.Vertical)
    w.tabs = QTabWidget()
    w.tblPages = fluxio_table(FLUXIO_PAGE_COLS, "kw_pages")
    w.tblPages.currentCellChanged.connect(lambda r, *_: fluxio_page_picked(w, r))
    w.tblPages.setToolTip("Klik: sadržaj stranice ispod · dupli klik: izaberi stranicu u celoj aplikaciji")
    w.tblPages.cellDoubleClicked.connect(lambda r, _c: w.tblPages.item(r, 0) and fluxio_select_url(
        w.tblPages.item(r, 0).data(Qt.ItemDataRole.UserRole)))
    w.tblKw = fluxio_table(FLUXIO_KW_COLS, "kw_words")
    w.tabs.addTab(w.tblPages, "Stranice")
    w.tabs.addTab(w.tblKw, "Ključne reči")
    right.addWidget(w.tabs)
    view = QWidget()
    vv = QVBoxLayout(view)
    vv.setContentsMargins(0, 6, 0, 0)
    vv.setSpacing(4)
    vh = QHBoxLayout()
    w.lblPage = QLabel("Sadržaj stranice")
    w.lblPage.setProperty("fxRole", "cardTitle")
    w.chkOnly = QCheckBox("Samo blokovi sa rečima")
    w.chkOnly.toggled.connect(lambda _: fluxio_show_content(w))
    w.chkHF = QCheckBox("Header i footer")
    w.chkHF.setChecked(True)
    w.chkHF.toggled.connect(lambda _: fluxio_show_content(w))
    vh.addWidget(w.lblPage, 1)
    vh.addWidget(w.chkOnly)
    vh.addWidget(w.chkHF)
    vv.addLayout(vh)
    w.txtContent = QTextBrowser()
    w.txtContent.setOpenExternalLinks(True)
    vv.addWidget(w.txtContent, 1)
    right.addWidget(view)
    right.setSizes([300, 420])
    split.addWidget(right)
    split.setSizes([340, 900])
    split.setStretchFactor(1, 1)
    fluxio_load_cfg(w)


def fluxio_lock_page(w):
    page = QWidget()
    v = QVBoxLayout(page)
    v.addStretch(1)
    card = QFrame()
    card.setProperty("fxDash", "card")
    card.setMaximumWidth(620)
    cv = QVBoxLayout(card)
    cv.setContentsMargins(26, 22, 26, 22)
    t = QLabel("🔒  Ključne reči i sadržaj — Pro funkcija")
    t.setProperty("fxRole", "cardTitle")
    d = QLabel("Unesite ključne reči (npr. nakit, zlatni prsten) i za svaku stranicu reči koje moraju da se pojave. "
               "Aplikacija ih pronalazi u naslovu, opisu, H naslovima, tekstu i ALT opisima — i u drugim oblicima "
               "(jednina/množina, padeži, bez kvačica, ćirilica) — i označava ih bojom u sadržaju i strukturi stranice. "
               "Pravila se čuvaju kao šablon za ponovnu upotrebu.<br><br>Dostupno u <b>Pro</b> i <b>Agency</b> verziji.")
    d.setWordWrap(True)
    d.setTextFormat(Qt.TextFormat.RichText)
    b = QPushButton("Nadogradi / unesi ključ…")
    b.setProperty("fxVariant", "accent")
    b.clicked.connect(lambda: (fluxio_upsell("Ključne reči i sadržaj"), fluxio_render(w)))
    cv.addWidget(t)
    cv.addWidget(d)
    row = QHBoxLayout()
    row.addWidget(b)
    row.addStretch(1)
    cv.addLayout(row)
    h = QHBoxLayout()
    h.addStretch(1)
    h.addWidget(card, 1)
    h.addStretch(1)
    v.addLayout(h)
    v.addStretch(2)
    return page


# ---------------------------------------------------------------------------
# Podešavanje (projekat ↔ polja)
# ---------------------------------------------------------------------------

def fluxio_load_cfg(w):
    cfg = kwm.fluxio_kw_config(fx.get("project") or {})
    w.syncing = True
    w.txtGlobal.setPlainText("\n".join(cfg["global"]))
    w.chkVariants.setChecked(cfg["variants"])
    w.tblRules.setRowCount(0)
    for r in cfg["pages"]:
        fluxio_rule_row(w, r.get("page", ""), ", ".join(kwm.fluxio_kw_list(r.get("words") or [])))
    w.syncing = False
    w.cfg_project = id(fx.get("project"))


def fluxio_rule_row(w, page, words):
    t = w.tblRules
    r = t.rowCount()
    t.insertRow(r)
    t.setItem(r, 0, QTableWidgetItem(page))
    t.setItem(r, 1, QTableWidgetItem(words))
    return r


def fluxio_cfg_from_ui(w):
    pages = []
    for r in range(w.tblRules.rowCount()):
        p = (w.tblRules.item(r, 0).text() if w.tblRules.item(r, 0) else "").strip()
        words = kwm.fluxio_kw_list(w.tblRules.item(r, 1).text() if w.tblRules.item(r, 1) else "")
        if p or words:
            pages.append({"page": p, "words": words})
    return {"global": kwm.fluxio_kw_list(w.txtGlobal.toPlainText()), "pages": pages, "variants": w.chkVariants.isChecked()}


def fluxio_changed(w):
    if not w.syncing:
        w.timer.start()


def fluxio_apply(w):
    if fx.get("project") is None:
        return
    fx["project"]["keywords"] = fluxio_cfg_from_ui(w)
    fluxio_render(w, reload_cfg=False)
    st = fx["modules"].get("structure")
    if st:
        fx["dirty"].add("structure")


def fluxio_add_rule(w, page):
    if page is None:
        page = w.cur_url or fx.get("selected") or ""
        if page:
            from urllib.parse import urlparse
            page = urlparse(page).path or "/"
    r = fluxio_rule_row(w, page, "")
    w.tblRules.setCurrentCell(r, 0 if not page else 1)
    w.tblRules.editItem(w.tblRules.item(r, 0 if not page else 1))


def fluxio_remove_rule(w):
    r = w.tblRules.currentRow()
    if r >= 0:
        w.tblRules.removeRow(r)
        fluxio_changed(w)


def fluxio_tpl_save(w):
    from fluxio_shared import fluxio_require
    if not fluxio_require("keywords", "Ključne reči i sadržaj"):
        return
    cfg = fluxio_cfg_from_ui(w)
    site = (fx.get("project") or {}).get("site", "")
    host = site.split("://", 1)[-1].strip("/").replace("www.", "") or "sajt"
    path, _ = QFileDialog.getSaveFileName(fx["win"], "Sačuvaj šablon ključnih reči", f"kljucne-reci-{host}.fxkw",
                                          "Šablon ključnih reči (*.fxkw)")
    if not path:
        return
    try:
        kwm.fluxio_kw_template_save(path, cfg, name=(fx.get("project") or {}).get("name", ""), site=site)
    except OSError as e:
        QMessageBox.warning(fx["win"], "Šablon", f"Šablon nije sačuvan: {e}")
        return
    fluxio_status(f"Šablon ključnih reči sačuvan: {os.path.basename(path)}", "done")


def fluxio_tpl_load(w):
    path, _ = QFileDialog.getOpenFileName(fx["win"], "Učitaj šablon ključnih reči", "", "Šablon ključnih reči (*.fxkw)")
    if not path:
        return
    try:
        cfg = kwm.fluxio_kw_template_load(path)
    except (OSError, ValueError) as e:
        QMessageBox.warning(fx["win"], "Šablon", f"Šablon nije učitan: {e}")
        return
    cur = fluxio_cfg_from_ui(w)
    if (cur["global"] or cur["pages"]) and QMessageBox.question(
            fx["win"], "Šablon", "Zameniti trenutne ključne reči i pravila šablonom?\n(Ne = dodaj uz postojeće)") \
            != QMessageBox.StandardButton.Yes:
        cfg["global"] = kwm.fluxio_kw_list(cur["global"] + cfg["global"])
        cfg["pages"] = cur["pages"] + cfg["pages"]
    fx["project"]["keywords"] = cfg
    fluxio_load_cfg(w)
    fluxio_render(w, reload_cfg=False)
    fluxio_status(f"Učitan šablon ključnih reči: {os.path.basename(path)}", "done")


# ---------------------------------------------------------------------------
# Prikaz
# ---------------------------------------------------------------------------

def fluxio_render(w, reload_cfg=True):
    if not fluxio_licensed():
        w.stack.setCurrentIndex(0)
        return
    w.stack.setCurrentIndex(1)
    if reload_cfg and getattr(w, "cfg_project", None) != id(fx.get("project")):
        fluxio_load_cfg(w)
    res = fluxio_kw_result()
    fluxio_fill_pages(w, res)
    fluxio_fill_words(w, res)
    if fx.get("selected") and fx["selected"] in fx["pages"]:
        w.cur_url = fx["selected"]
    if not w.cur_url and res and res["pages"]:
        w.cur_url = res["pages"][0]["url"]
    fluxio_show_content(w)
    if not res:
        w.lblStats.setText("Unesite ključne reči levo — rezultati se prikazuju odmah (posle analize sajta).")
    else:
        miss = sum(1 for p in res["pages"] if p["missing"])
        req = sum(1 for p in res["pages"] if p["required"])
        w.lblStats.setText(f"{len(res['keywords'])} reči · {res['n']} stranica"
                           + (f" · pravila pokrivaju {req} str., nedostaju reči na {miss}" if req else ""))


def fluxio_fill_pages(w, res):
    t = w.tblPages
    t.setSortingEnabled(False)
    rows = (res or {}).get("pages", [])
    t.setRowCount(len(rows))
    for i, p in enumerate(rows):
        lvl = "error" if p["missing"] else "warning" if p["weak"] else "success" if p["required"] else None
        hits = sum(r["exact"] + r["variant"] for r in p["res"].values())
        vals = [fluxio_item(p["url"].split("://", 1)[-1], tip=p["url"], data=p["url"]),
                fluxio_item(p["status"], level=lvl, tip=p["status"]),
                fluxio_item(len(p["required"]) or "", len(p["required"]), tip=", ".join(p["required"])),
                fluxio_item(", ".join(p["missing"]), len(p["missing"]), "error" if p["missing"] else None),
                fluxio_item(", ".join(p["found"]), len(p["found"]), tip=", ".join(p["found"])),
                fluxio_item(hits, hits), fluxio_item(p["density"], p["density"]), fluxio_item(p["words"], p["words"])]
        for c, it in enumerate(vals):
            t.setItem(i, c, it)
    t.setSortingEnabled(True)
    if rows and t.columnWidth(0) < 150:
        for c, wd in enumerate((260, 220, 60, 140, 200, 70, 70)):
            t.setColumnWidth(c, wd)


def fluxio_fill_words(w, res):
    t = w.tblKw
    t.setSortingEnabled(False)
    rows = (res or {}).get("summary", [])
    t.setRowCount(len(rows))
    n = max(1, (res or {}).get("n", 1))
    for i, s in enumerate(rows):
        kw = s["kw"]
        forms = ", ".join(f"{f} ×{c}" for f, c in s["forms"].most_common(6))
        name = fluxio_item(kw.text, tip="\n".join(s["urls"][:30]))
        name.setBackground(QColor(kw.color))
        name.setForeground(QColor("#12151a"))
        vals = [name, fluxio_item(f"{s['pages']} / {n}", s["pages"], "error" if not s["pages"] else None),
                fluxio_item(s["title"], s["title"]), fluxio_item(s["h1"], s["h1"]), fluxio_item(s["total"], s["total"]),
                fluxio_item(forms, tip=forms)]
        for c, it in enumerate(vals):
            t.setItem(i, c, it)
    t.setSortingEnabled(True)
    if rows and t.columnWidth(0) < 150:
        for c, wd in enumerate((180, 80, 70, 60, 100)):
            t.setColumnWidth(c, wd)


def fluxio_page_picked(w, row):
    it = w.tblPages.item(row, 0) if row >= 0 else None
    if it and it.data(Qt.ItemDataRole.UserRole):
        w.cur_url = it.data(Qt.ItemDataRole.UserRole)
        fluxio_show_content(w)


def fluxio_show_content(w):
    res = fluxio_kw_result()
    url = w.cur_url
    page = fx["pages"].get(url) if url else None
    mut = fluxio_color("muted")
    if not page:
        w.lblPage.setText("Sadržaj stranice")
        w.txtContent.setHtml(f"<div style='color:{mut};padding:14px'>Pokrenite analizu sajta, unesite ključne reči i izaberite "
                             "stranicu u tabeli — ovde se prikazuje njen sadržaj sa označenim rečima.</div>")
        return
    w.lblPage.setText("Sadržaj: " + url.split("://", 1)[-1])
    kws = res["keywords"] if res else []
    variants = w.chkVariants.isChecked()
    prow = next((p for p in (res or {}).get("pages", []) if p["url"] == url), None)
    mark = (lambda t: kwm.fluxio_kw_mark(t, kws, variants)) if kws else html.escape
    h = []
    if kws:
        chips = []
        for k in kws:
            r = prow["res"][k.text] if prow else None
            n = sum(r["fields"].values()) if r else 0
            req = prow and k.text in prow["required"]
            missing = prow and k.text in prow["missing"]
            style = (f"background-color:{k.color};color:#12151a;" if n else f"color:{fluxio_color('error') if missing else mut};")
            chips.append(f"<span style='{style}'>&nbsp;{html.escape(k.text)}{' ★' if req else ''} · {n}&nbsp;</span>")
        h.append("<p>" + " &nbsp;".join(chips) + "</p>")
        h.append(f"<p style='color:{mut};font-size:11px'><b>podebljano</b> = tačan oblik · <u>podvučeno</u> = drugi oblik "
                 "(množina, padež, bez kvačica) · ★ = obavezna reč za ovu stranicu</p>")
        if prow and prow["missing"]:
            h.append(f"<p style='color:{fluxio_color('error')}'><b>Nedostaju:</b> {html.escape(', '.join(prow['missing']))}</p>")
        if prow and prow["weak"]:
            h.append(f"<p style='color:{fluxio_color('warning')}'><b>Nisu u Title ni H1:</b> {html.escape(', '.join(prow['weak']))}</p>")
    fields = kwm.fluxio_kw_page_fields(page)
    lab = lambda s: f"<span style='color:{mut};font-size:10px'>{s}</span> "
    h.append(f"<p>{lab('URL')}{mark(fields['url'][0].strip())}</p>")
    h.append(f"<p>{lab('TITLE')}<b>{mark(fields['title'][0])}</b></p>")
    h.append(f"<p>{lab('OPIS')}{mark(fields['desc'][0]) or '—'}</p>")
    content = page.get("content")
    if not content:                                          # stariji projekat — samo naslovi i paragrafi
        content = [{"tag": h_.get("Tag", "").lower(), "area": h_.get("Oblast", "Sadržaj"), "text": h_.get("Tekst", "")}
                   for h_ in page.get("headings") or []] + \
                  [{"tag": "p", "area": p_.get("Oblast", "Sadržaj"), "text": p_.get("Tekst", "")} for p_ in page.get("paragraphs") or []]
        h.append(f"<p style='color:{mut}'>Projekat je iz starije verzije — prikazani su samo naslovi i paragrafi. "
                 "Ponovite analizu za ceo tekst stranice.</p>")
    only = w.chkOnly.isChecked() and kws
    for area in ("Header", "Sadržaj", "Footer"):
        if area != "Sadržaj" and not w.chkHF.isChecked():
            continue
        blocks = [b for b in content if b.get("area") == area]
        if not blocks:
            continue
        part = []
        for b in blocks:
            text = b["text"]
            if only and not kwm.fluxio_kw_find(text, kws, variants):
                continue
            tag = b.get("tag", "")
            if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
                size = {"h1": 17, "h2": 15, "h3": 13.5}.get(tag, 12.5)
                part.append(f"<p style='margin-top:8px'>{lab(tag.upper())}<span style='font-size:{size}px;font-weight:bold'>"
                            f"{mark(text)}</span></p>")
            else:
                part.append(f"<p>{lab(tag)}{mark(text)}</p>")
        if part:
            h.append(f"<h3 style='color:{fluxio_color('accent')};margin-top:14px'>{area}</h3>" + "".join(part))
    if fields["alt"]:
        alts = [a for a in fields["alt"] if not only or kwm.fluxio_kw_find(a, kws, variants)]
        if alts:
            h.append(f"<h3 style='color:{fluxio_color('accent')}'>ALT opisi slika</h3>"
                     + "".join(f"<p>{lab('alt')}{mark(a)}</p>" for a in alts[:80]))
    pos = w.txtContent.verticalScrollBar().value() if getattr(w, "shown_url", None) == url else 0
    w.txtContent.setHtml("".join(h))
    w.txtContent.verticalScrollBar().setValue(pos)
    w.shown_url = url


# ---------------------------------------------------------------------------
# Za druge module (Struktura) i izveštaj
# ---------------------------------------------------------------------------

def fluxio_kw_for_highlight():
    """(ključne reči, oblici) za označavanje u drugim modulima — prazno ako nema licence ili reči."""
    if not fluxio_licensed():
        return [], True
    res = fluxio_kw_result()
    if not res:
        return [], True
    return res["keywords"], kwm.fluxio_kw_config(fx.get("project"))["variants"]
