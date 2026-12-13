"""
fluxIO systems — Technical SEO Checker
Zajedničko stanje i GUI pomoćne funkcije koje koriste svi moduli (dock-ovi).
"""
import csv
import html
import json
import logging
import os
import re
import sys
import webbrowser

from PyQt6 import uic
from PyQt6.QtCore import QObject, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QAction, QBrush, QColor, QFont, QGuiApplication, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import (QAbstractItemView, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QMenu, QPlainTextEdit,
                             QPushButton, QTableWidgetItem, QVBoxLayout)

import fluxio_core as fc
from fluxio_theme import FLUXIO_COLORS, fluxio_color, fluxio_th  # noqa: F401  (re-export za module)

FLUXIO_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
FLUXIO_MAX_ROWS = 20000  # GUI limit po tabeli; Excel izvoz uvek sadrži sve

FLUXIO_WIDE = {"URL": 300, "Title": 320, "Meta description": 380, "Tekst": 520, "Href": 360, "Slika": 380,
               "Anchor tekst": 240, "Vrednost": 420, "Polja": 380, "Naslov": 380, "Redirect": 240, "Asset": 420,
               "Canonical": 300, "Problemi": 460, "Indeksabilnost": 220, "Sitemap URL-ovi": 320, "Izvor": 300,
               "Blokirani resursi": 320, "og:image": 260, "og:description": 260, "Pod naslovom": 240,
               "Domen": 220, "Platforma": 170, "Host": 180, "Tip": 150, "Poruka": 460, "ALT varijante": 280,
               "Anchor varijante": 300, "Primer stranice": 280, "Problem": 360, "Preporuka": 420, "Primer URL": 280,
               "Poslednja provera": 150}

# Globalno stanje aplikacije — jedan rečnik, bez klasa
fx = {
    "win": None, "settings": None, "header": None, "savebar": None,
    "pages": {}, "order": [], "robots": {}, "site": {}, "vitals": [], "selected": None,
    "modules": {}, "dirty": set(), "timer": None, "worker": None, "vworker": None,
    "icons": {}, "project_path": "", "log_bridge": None, "project": {}, "skipped": [],
}


class FluxioWorker(QThread):
    """Pokreće zadatak u pozadini i šalje signale GUI-ju."""
    fluxio_item = pyqtSignal(object)
    fluxio_progress = pyqtSignal(int, int, str)
    fluxio_log = pyqtSignal(str)
    fluxio_done = pyqtSignal(object)

    def __init__(self, job):
        super().__init__()
        self.job = job
        self.stop = False

    def run(self):
        try:
            result = self.job(self)
        except Exception as e:
            logging.getLogger("fluxio").exception("Greška u pozadinskom zadatku")
            result = {"error": f"{e.__class__.__name__}: {e}"}
        self.fluxio_done.emit(result)


class FluxioLogBridge(QObject):
    """Prosleđuje logging poruke (iz bilo koje niti) u Debug modul."""
    fluxio_line = pyqtSignal(str, str)


class FluxioLogHandler(logging.Handler):
    def emit(self, record):
        if fx["log_bridge"]:
            fx["log_bridge"].fluxio_line.emit(record.levelname, self.format(record))


# ---------------------------------------------------------------------------
# Opšte
# ---------------------------------------------------------------------------

def fluxio_ui_path(*parts):
    return os.path.join(FLUXIO_DIR, "ui", *parts)


def fluxio_load_ui(*parts):
    return uic.loadUi(fluxio_ui_path(*parts))


def fluxio_pages():
    return [fx["pages"][u] for u in fx["order"] if u in fx["pages"]]


def fluxio_dot(level):
    if level not in fx["icons"]:
        pm = QPixmap(10, 10)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor(FLUXIO_COLORS[level][0]))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(1, 1, 8, 8)
        p.end()
        fx["icons"][level] = QIcon(pm)
    return fx["icons"][level]


def fluxio_page_level(page):
    m = page["meta"][0] if page.get("meta") else {}
    st = m.get("Status")
    if not isinstance(st, int) or st >= 400:
        return "error"
    if st >= 300 or str(m.get("Indeksabilnost", "")).startswith("Ne-") or m.get("Problemi"):
        return "warning"
    return "success"


def fluxio_activity_list():
    """Poslednje aktivnosti (najnovija prva): [{t, title, text, kind}] — kind: done / warn / error / info."""
    try:
        return json.loads(fx["settings"].value("activity/items", "[]", str)) if fx["settings"] else []
    except ValueError:
        return []


def fluxio_activity_add(title, text="", kind="done"):
    """Beleži aktivnost (kontrolna tabla → Aktivnost, zvonce u zaglavlju). Čuva poslednjih 40."""
    import time
    if not fx["settings"]:
        return
    items = [{"t": time.time(), "title": title[:80], "text": text[:220], "kind": kind}] + fluxio_activity_list()
    fx["settings"].setValue("activity/items", json.dumps(items[:40], ensure_ascii=False))
    for hook in fx.setdefault("activity_hooks", []):
        try:
            hook()
        except Exception:
            logging.getLogger("fluxio").exception("activity hook")


def fluxio_activity_unread():
    seen = float(fx["settings"].value("activity/seen", 0) or 0) if fx["settings"] else 0
    return sum(1 for i in fluxio_activity_list() if i["t"] > seen)


def fluxio_status(text, state=None):
    sb = fx["savebar"]
    if state == "done" and text and not (sb and text == sb.lblStatus.text()):     # ponovljen isti status se ne beleži
        head, _, rest = text.partition(": ") if ": " in text[:60] else text.partition(" — ")
        kind = "done"
        if head in ("Gotovo", "Zaustavljeno"):
            head, kind = ("Analiza završena", "done") if head == "Gotovo" else ("Analiza zaustavljena", "warn")
        fluxio_activity_add(head if rest else text, rest if rest else "", kind)
    if not sb:
        return
    sb.lblStatus.setText(text)
    if state is not None:
        sb.lblStatusDot.setProperty("fxState", state)
        sb.lblStatusDot.style().unpolish(sb.lblStatusDot)
        sb.lblStatusDot.style().polish(sb.lblStatusDot)


def fluxio_open_url(url):
    webbrowser.open(url)


# ---------------------------------------------------------------------------
# Osvežavanje modula — renderuje se samo ono što je vidljivo
# ---------------------------------------------------------------------------

def fluxio_refresh(keys=None):
    for key, m in fx["modules"].items():
        if keys and key not in keys:
            continue
        if not hasattr(m["mod"], "fluxio_render"):
            continue
        if m["dock"].isVisible():
            m["mod"].fluxio_render(m["w"])
            fx["dirty"].discard(key)
        else:
            fx["dirty"].add(key)


def fluxio_schedule_refresh():
    fx["timer"].start(300)


def fluxio_on_dock_visible(key, visible):
    if visible and key in fx["dirty"]:
        m = fx["modules"][key]
        m["mod"].fluxio_render(m["w"])
        fx["dirty"].discard(key)


def fluxio_show_module(key):
    m = fx["modules"].get(key)
    if m and fx.get("open_module"):
        fx["open_module"](key)        # glavni meni: prebaci na stranu (kategoriju) koja sadrži modul
        return
    if m:
        m["dock"].show()
        m["dock"].raise_()


def fluxio_select_url(url):
    """Selektuje URL u modulu 'URL-ovi' (ili 'Svi' kad je url None)."""
    fx["selected"] = url
    urls = fx["modules"].get("urls")
    if urls and hasattr(urls["mod"], "fluxio_set_current"):
        urls["mod"].fluxio_set_current(urls["w"], url)
    fluxio_refresh()


# ---------------------------------------------------------------------------
# Tabele — zajednička logika za sve tabelarne module
# ---------------------------------------------------------------------------

def fluxio_filter_rows(rows, columns, search="", issues_only=False):
    if issues_only:
        cols = [c for c in columns if c in fc.FLUXIO_STATUS_COLS or c == "Problemi"]
        rows = [r for r in rows if any(fc.fluxio_level(r.get(c, ""), c) in ("error", "warning")
                                       or (c == "Problemi" and r.get(c)) for c in cols)]
    if search:
        s = search.lower()
        rows = [r for r in rows if any(s in str(v).lower() for k, v in r.items() if not k.startswith("_"))]
    return rows


def fluxio_rows(key, url="__selected__", search="", issues_only=False):
    if url == "__selected__":
        url = fx["selected"]
    if key == "vitals":
        rows = [r for r in fx["vitals"] if url is None or r["URL"] == url]
    else:
        pages = [fx["pages"][url]] if url in fx["pages"] else fluxio_pages()
        rows = [r for p in pages for r in p.get(key, [])]
    return fluxio_filter_rows(rows, fc.FLUXIO_COLUMNS.get(key, []), search, issues_only)


def fluxio_fill_table(table, columns, rows):
    table.setSortingEnabled(False)
    table.setUpdatesEnabled(False)
    table.clearContents()
    table.setColumnCount(len(columns))
    table.setHorizontalHeaderLabels(columns)
    shown = rows[:FLUXIO_MAX_ROWS]
    table.setRowCount(len(shown))
    status_cols = [(i, c) for i, c in enumerate(columns) if c in fc.FLUXIO_STATUS_COLS]
    for r, row in enumerate(shown):
        for c, col in enumerate(columns):
            val = row.get(col, "")
            item = FluxioItem()
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                item.setData(Qt.ItemDataRole.DisplayRole, val)
            else:
                text = str(val)
                item.setText(text)
                if len(text) > 40:
                    item.setToolTip("<div style='max-width:520px'>" + html.escape(text[:2000]) + "</div>")
            table.setItem(r, c, item)
        for c, col in status_cols:
            level = fc.fluxio_level(row.get(col, ""), col)
            if level:
                fg, bg = FLUXIO_COLORS[level]
                it = table.item(r, c)
                it.setForeground(QBrush(QColor(fg)))
                it.setBackground(QBrush(QColor(bg)))
                f = it.font()
                f.setWeight(QFont.Weight.DemiBold)
                it.setFont(f)
    if table.property("fxWidthsSet") != len(columns):
        for c, col in enumerate(columns):
            default = 210 if col in fc.FLUXIO_STATUS_COLS else max(90, len(col) * 9 + 30)
            table.setColumnWidth(c, FLUXIO_WIDE.get(col, default))
        table.setProperty("fxWidthsSet", len(columns))
    table.horizontalHeader().setStretchLastSection(True)
    fluxio_apply_columns(table)
    table.setUpdatesEnabled(True)
    table.setSortingEnabled(True)
    return len(rows)


# ---------------------------------------------------------------------------
# Sortiranje i izbor kolona — važi za SVE tabele (fluxio_table_enhance)
# ---------------------------------------------------------------------------

FLUXIO_SORT_ROLE = Qt.ItemDataRole.UserRole + 50       # opciono: eksplicitan ključ za sortiranje (npr. rang prioriteta)
FLUXIO_RE_THOUSANDS = re.compile(r"^[-+−]?\d{1,3}(?:\.\d{3})+(?:,\d+)?(?=\D|$)")
FLUXIO_RE_NUMBER = re.compile(r"^[-+−]?\d+(?:[.,]\d+)?(?=[^\d.,:]|$)")
FLUXIO_RE_DATE = re.compile(r"^(\d{1,2})\.(\d{1,2})\.(?:\s*(\d{4})\.?)?(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?$")


def fluxio_sort_key(value):
    """(grupa, broj, tekst): brojevi (i '12 ms', '1.234', '45 %') numerički, datumi hronološki, tekst prirodno
    ('stranica-2' < 'stranica-10'), prazno uvek na kraju."""
    if value is None:
        return (2, 0.0, ())
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return (0, float(value), ())
    text = str(value).strip()
    if not text or text in ("—", "-", "–"):
        return (2, 0.0, ())
    d = FLUXIO_RE_DATE.match(text)
    if d:
        day, mon, year, hh, mm, ss = (int(x or 0) for x in d.groups())
        return (0, float(f"{year:04d}{mon:02d}{day:02d}{hh:02d}{mm:02d}{ss:02d}"), ())
    m = FLUXIO_RE_THOUSANDS.match(text)
    if m:
        return (0, float(m.group().replace("−", "-").replace(".", "").replace(",", ".")), ())
    m = FLUXIO_RE_NUMBER.match(text)
    if m:
        return (0, float(m.group().replace("−", "-").replace(",", ".")), ())
    parts = tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", text.casefold()) if p)
    return (1, 0.0, parts)


class FluxioItem(QTableWidgetItem):
    """Ćelija sa pametnim sortiranjem (brojevi, jedinice, datumi, prirodni tekst; prazno uvek na dnu)."""

    def fluxio_key(self):
        explicit = self.data(FLUXIO_SORT_ROLE)
        if explicit is not None:
            return (0, float(explicit), ())
        raw = self.data(Qt.ItemDataRole.DisplayRole)
        cache = getattr(self, "_fx_key", None)
        if cache is None or cache[0] != raw:
            cache = (raw, fluxio_sort_key(raw))
            self._fx_key = cache
        return cache[1]

    def __lt__(self, other):
        a = self.fluxio_key()
        b = other.fluxio_key() if isinstance(other, FluxioItem) else fluxio_sort_key(other.text())
        if (a[0] == 2) != (b[0] == 2):                  # prazne ćelije ostaju na dnu i kod opadajućeg sortiranja
            t = self.tableWidget()
            desc = t is not None and t.horizontalHeader().sortIndicatorOrder() == Qt.SortOrder.DescendingOrder
            return (b[0] == 2) != desc
        try:
            return a < b
        except TypeError:
            return str(a) < str(b)


class FluxioStickyMenu(QMenu):
    """Meni koji ostaje otvoren dok se štikliraju kolone."""

    def mouseReleaseEvent(self, e):
        a = self.activeAction()
        if a is not None and a.isEnabled() and a.isCheckable():
            a.trigger()
            return
        super().mouseReleaseEvent(e)


def fluxio_table_name(table):
    return getattr(table, "fx_name", None) or table.objectName() or "tabela"


def fluxio_hidden_columns(table):
    if not fx["settings"]:
        return set()
    try:
        return set(json.loads(fx["settings"].value(f"tables/{fluxio_table_name(table)}/hidden", "[]", str)))
    except ValueError:
        return set()


def fluxio_apply_columns(table):
    """Sakriva kolone koje je korisnik isključio (pamti se po nazivu kolone, po tabeli)."""
    if not getattr(table, "fx_enh", False):
        return
    hidden = fluxio_hidden_columns(table)
    headers = fluxio_table_headers(table)
    if hidden and all(h in hidden for h in headers):
        hidden = set()
    for c, h in enumerate(headers):
        table.setColumnHidden(c, h in hidden)


def fluxio_set_column_visible(table, header, visible):
    hidden = fluxio_hidden_columns(table)
    if visible:
        hidden.discard(header)
    else:
        if not [h for h in fluxio_table_headers(table) if h not in hidden and h != header]:
            return                                       # bar jedna kolona mora ostati
        hidden.add(header)
    fx["settings"].setValue(f"tables/{fluxio_table_name(table)}/hidden", json.dumps(sorted(hidden), ensure_ascii=False))
    fluxio_apply_columns(table)


def fluxio_show_all_columns(table):
    fx["settings"].remove(f"tables/{fluxio_table_name(table)}/hidden")
    fluxio_apply_columns(table)


def fluxio_clear_sort(table):
    """Vraća prvobitni redosled redova."""
    table.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
    if getattr(table, "fx_bind", None):
        fluxio_table_refresh(table)
    elif callable(getattr(table, "fx_refill", None)):
        table.fx_refill()


def fluxio_columns_menu(table, global_pos, column=None):
    """Meni kolona: štikliranje vidljivih kolona (meni ostaje otvoren) + sortiranje."""
    headers = fluxio_table_headers(table)
    if not headers:
        return
    hh = table.horizontalHeader()
    menu = FluxioStickyMenu(table)
    title = menu.addAction("Prikazane kolone")
    title.setEnabled(False)
    hidden = fluxio_hidden_columns(table)
    for logical in sorted(range(len(headers)), key=hh.visualIndex):
        h = headers[logical]
        if not h.strip():
            continue
        act = menu.addAction(h)
        act.setCheckable(True)
        act.setChecked(h not in hidden)
        act.toggled.connect(lambda on, hdr=h: fluxio_set_column_visible(table, hdr, on))
    menu.addSeparator()
    menu.addAction("Prikaži sve kolone", lambda: fluxio_show_all_columns(table))
    if column is not None and 0 <= column < len(headers) and table.isSortingEnabled():
        menu.addSeparator()
        menu.addAction(f"Sortiraj rastuće: {headers[column]}", lambda: table.sortByColumn(column, Qt.SortOrder.AscendingOrder))
        menu.addAction(f"Sortiraj opadajuće: {headers[column]}", lambda: table.sortByColumn(column, Qt.SortOrder.DescendingOrder))
    if hh.sortIndicatorSection() >= 0:
        menu.addAction("Poništi sortiranje", lambda: fluxio_clear_sort(table))
    menu.addAction("Prilagodi širinu kolona sadržaju", table.resizeColumnsToContents)
    menu.exec(global_pos)


def fluxio_table_enhance(table, name=None):
    """Sortiranje klikom na zaglavlje (rastuće → opadajuće → bez), desni klik na zaglavlje = izbor kolona,
    pomeranje kolona prevlačenjem zaglavlja. Bezbedno je pozvati više puta."""
    if name:
        table.fx_name = name
    if getattr(table, "fx_enh", False):
        return
    table.fx_enh = True
    hh = table.horizontalHeader()
    hh.setSectionsClickable(True)
    hh.setSortIndicatorShown(True)
    hh.setSortIndicatorClearable(True)
    hh.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
    hh.setSectionsMovable(True)
    hh.setFirstSectionMovable(True)
    hh.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    hh.customContextMenuRequested.connect(lambda pos: fluxio_columns_menu(table, hh.mapToGlobal(pos), hh.logicalIndexAt(pos)))
    hh.setToolTip("Klik = sortiranje (rastuće / opadajuće / bez) · desni klik = izbor kolona · prevlačenje = redosled")
    table.setAlternatingRowColors(True)
    table.setSortingEnabled(True)
    fluxio_apply_columns(table)


def fluxio_columns_button(table, near):
    """Dodaje dugme „Kolone“ ispred zadatog dugmeta (npr. CSV) u istom rasporedu."""
    if getattr(table, "fx_columns_btn", None) or near is None or near.parentWidget() is None:
        return
    lay = near.parentWidget().layout()
    if lay is None or lay.indexOf(near) < 0:
        return
    btn = QPushButton("Kolone")
    btn.setProperty("fxVariant", "ghost")
    btn.setProperty("fxSize", near.property("fxSize") or "sm")
    btn.setToolTip("Izaberite koje kolone se prikazuju u tabeli")
    btn.clicked.connect(lambda: fluxio_columns_menu(table, btn.mapToGlobal(btn.rect().bottomLeft())))
    lay.insertWidget(lay.indexOf(near), btn)
    table.fx_columns_btn = btn


def fluxio_table_style(table, name=None):
    fluxio_table_enhance(table, name)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(30)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    table.horizontalHeader().setHighlightSections(False)
    table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    table.setTextElideMode(Qt.TextElideMode.ElideRight)
    table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    table.customContextMenuRequested.connect(lambda pos: fluxio_table_menu(table, pos))
    table.currentCellChanged.connect(lambda r, *_: fluxio_inspect(table, r))
    table.cellDoubleClicked.connect(lambda r, c: fluxio_table_dbl(table, r, c))


def fluxio_table_headers(table):
    return [table.horizontalHeaderItem(c).text() if table.horizontalHeaderItem(c) else ""
            for c in range(table.columnCount())]


def fluxio_table_values(table, row):
    headers = fluxio_table_headers(table)
    return {h: (table.item(row, c).text() if table.item(row, c) else "") for c, h in enumerate(headers)}


def fluxio_table_menu(table, pos):
    item = table.itemAt(pos)
    if not item:
        return
    row = item.row()
    values = fluxio_table_values(table, row)
    header = table.horizontalHeaderItem(item.column()).text()
    menu = QMenu(table)
    menu.addAction("Prikaži ceo tekst ćelije…", lambda: fluxio_cell_dialog(header, item.text()))
    menu.addAction("Kopiraj ćeliju", lambda: QGuiApplication.clipboard().setText(item.text()))
    menu.addAction("Kopiraj red", lambda: QGuiApplication.clipboard().setText("\t".join(values.values())))
    links = [v for v in values.values() if v.startswith(("http://", "https://"))]
    if links:
        menu.addSeparator()
        for link in dict.fromkeys(links):
            menu.addAction(f"Otvori u pregledaču: {link[:70]}", lambda l=link: fluxio_open_url(l))
    if values.get("URL") in fx["pages"]:
        menu.addAction("Prikaži samo ovu stranicu", lambda: fluxio_select_url(values["URL"]))
    menu.addSeparator()
    if getattr(table, "fx_enh", False):
        menu.addAction("Kolone…", lambda: fluxio_columns_menu(table, table.viewport().mapToGlobal(pos), item.column()))
    menu.addAction("Izvezi tabelu (CSV)…", lambda: fluxio_table_csv(table))
    menu.exec(table.viewport().mapToGlobal(pos))


def fluxio_table_csv(table, name="tabela"):
    path, _ = QFileDialog.getSaveFileName(table, "Izvezi CSV", f"fluxio-{name}.csv", "CSV (*.csv)")
    if not path:
        return
    headers = fluxio_table_headers(table)
    hh = table.horizontalHeader()
    cols = [c for c in sorted(range(len(headers)), key=hh.visualIndex) if not table.isColumnHidden(c)]   # kao na ekranu
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow([headers[c] for c in cols])
        for r in range(table.rowCount()):
            w.writerow([table.item(r, c).text() if table.item(r, c) else "" for c in cols])
    fluxio_status(f"CSV sačuvan: {path}", "done")


def fluxio_table_dbl(table, row, col):
    """Dupli klik: na URL koloni (u zbirnom prikazu) otvara stranicu, inače prikazuje ceo tekst ćelije."""
    headers = fluxio_table_headers(table)
    it = table.item(row, col)
    if not it:
        return
    if headers[col] == "URL" and fx["selected"] is None and it.text() in fx["pages"]:
        fluxio_select_url(it.text())
    else:
        fluxio_cell_dialog(headers[col], it.text())


def fluxio_cell_dialog(title, text):
    """Ceo sadržaj ćelije u prozoru sa skrolom i mogućnošću kopiranja."""
    dlg = QDialog(fx["win"])
    dlg.setWindowTitle(title)
    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(16, 16, 16, 16)
    box = QPlainTextEdit(text)
    box.setReadOnly(True)
    box.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
    lay.addWidget(box)
    row = QHBoxLayout()
    row.addStretch(1)
    copy = QPushButton("Kopiraj")
    copy.setProperty("fxVariant", "ghost")
    copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(text))
    close = QPushButton("Zatvori")
    close.clicked.connect(dlg.accept)
    row.addWidget(copy)
    row.addWidget(close)
    lay.addLayout(row)
    dlg.resize(720, 360 if len(text) < 1500 else 560)
    dlg.exec()


def fluxio_inspect(table, row):
    """Šalje izabrani red u modul 'Detalji reda' (ceo tekst svih kolona)."""
    det = fx["modules"].get("details")
    if det and row >= 0 and table.columnCount():
        det["mod"].fluxio_show_row(det["w"], table, fluxio_table_values(table, row))


def fluxio_inspect_tree(tree, item):
    """Stabla: šalje kolone izabranog čvora + putanju do njega u „Detalji reda“."""
    det = fx["modules"].get("details")
    if not det or item is None:
        return
    hdr = tree.headerItem()
    values = {}
    for c in range(tree.columnCount()):
        name = (hdr.text(c) if hdr else "") or f"Kolona {c + 1}"
        values[name] = item.text(c)
    path, p = [], item.parent()
    while p is not None:
        path.insert(0, p.text(0))
        p = p.parent()
    if path:
        values["Putanja"] = " › ".join(path)
    if item.childCount():
        values["Podčvorova"] = str(item.childCount())
    det["mod"].fluxio_show_row(det["w"], tree, values)


def fluxio_details_sync(key):
    """Kad se prikaže modul, „Detalji reda“ prikazuju izabrani red baš tog modula (ili poruku da red nije izabran)."""
    from PyQt6.QtWidgets import QTableWidget, QTreeWidget
    det, m = fx["modules"].get("details"), fx["modules"].get(key)
    if not det or not m or key == "details":
        return
    for t in m["w"].findChildren(QTableWidget):
        if t.isVisible() and t.currentRow() >= 0 and getattr(t, "fx_enh", False):
            fluxio_inspect(t, t.currentRow())
            return
    for t in m["w"].findChildren(QTreeWidget):
        if t.isVisible() and t.currentItem() is not None:
            fluxio_inspect_tree(t, t.currentItem())
            return
    det["mod"].fluxio_message(det["w"], f"{m['mod'].TITLE}: izaberite red da biste videli ceo sadržaj")


def fluxio_apply_wrap(table, wrap):
    table.setWordWrap(wrap)
    table.setTextElideMode(Qt.TextElideMode.ElideNone if wrap else Qt.TextElideMode.ElideRight)
    if wrap and table.rowCount() <= 3000:
        table.resizeRowsToContents()
    elif not wrap:
        for r in range(table.rowCount()):
            table.setRowHeight(r, 30)


def fluxio_table_bind(table, columns, rows_fn, txt_filter=None, chk_issues=None, btn_csv=None, lbl_count=None,
                      chk_wrap=None, name="tabela"):
    """Povezuje tabelu sa filterom, 'Samo problemi', 'Prelomi tekst', CSV i brojačem.
    rows_fn() vraća sve redove; columns može biti lista ili funkcija."""
    fluxio_table_style(table, name)
    fluxio_columns_button(table, btn_csv)
    table.fx_bind = {"columns": columns, "rows_fn": rows_fn, "filter": txt_filter, "issues": chk_issues,
                     "count": lbl_count, "wrap": chk_wrap}
    refresh = lambda *_: fluxio_table_refresh(table)
    if txt_filter:
        txt_filter.textChanged.connect(refresh)
    if chk_issues:
        chk_issues.toggled.connect(refresh)
    if chk_wrap:
        chk_wrap.toggled.connect(lambda on: fluxio_apply_wrap(table, on))
    if btn_csv:
        btn_csv.clicked.connect(lambda: fluxio_table_csv(table, name))
    cols = columns() if callable(columns) else columns
    fluxio_fill_table(table, cols, [])


def fluxio_table_refresh(table):
    b = table.fx_bind
    cols = b["columns"]() if callable(b["columns"]) else b["columns"]
    rows = fluxio_filter_rows(b["rows_fn"](), cols, b["filter"].text().strip() if b["filter"] else "",
                              b["issues"].isChecked() if b["issues"] else False)
    total = fluxio_fill_table(table, cols, rows)
    if b["count"]:
        b["count"].setText(f"{total:,}".replace(",", ".") + (f"  (prikazano {FLUXIO_MAX_ROWS})" if total > FLUXIO_MAX_ROWS else ""))
    if b["wrap"] and b["wrap"].isChecked():
        fluxio_apply_wrap(table, True)
    return total


def fluxio_table_setup(w, key):
    """Standardni tabelarni modul: w.table, w.txtFilter, w.chkIssues, w.chkWrap, w.btnCsv, w.lblCount."""
    fluxio_table_bind(w.table, fc.FLUXIO_COLUMNS[key], lambda: fluxio_rows(key), w.txtFilter, w.chkIssues,
                      w.btnCsv, w.lblCount, getattr(w, "chkWrap", None), key)


def fluxio_table_render(w, key):
    fluxio_table_refresh(w.table)


def fluxio_action(menu, text, slot, shortcut=None):
    act = QAction(text, menu)
    if shortcut:
        act.setShortcut(shortcut)
    act.triggered.connect(slot)
    menu.addAction(act)
    return act


# ---------------------------------------------------------------------------
# Projekti (nedavni) i licenca — pomoćne funkcije
# ---------------------------------------------------------------------------

def fluxio_recent():
    import json
    try:
        return json.loads(fx["settings"].value("projects/recent", "[]", str))
    except ValueError:
        return []


def fluxio_recent_add(path, project, score=None):
    import datetime
    import json
    items = [r for r in fluxio_recent() if r.get("path") != path]
    items.insert(0, {"path": path, "name": project.get("name") or os.path.basename(path), "site": project.get("site", ""),
                     "client": project.get("client", ""), "date": datetime.datetime.now().strftime("%d.%m.%Y. %H:%M"), "score": score})
    fx["settings"].setValue("projects/recent", json.dumps(items[:30], ensure_ascii=False))


def fluxio_recent_remove(path):
    import json
    fx["settings"].setValue("projects/recent", json.dumps([r for r in fluxio_recent() if r.get("path") != path], ensure_ascii=False))


def fluxio_license():
    from fluxio_license import fluxio_license_state
    return fluxio_license_state(fx["settings"])


def fluxio_upsell(feature):
    """Poruka kada funkcija nije dostupna u trenutnoj verziji. Vraća False."""
    from PyQt6.QtWidgets import QMessageBox
    from fluxio_config import FLUXIO_BUY_URL, FLUXIO_PRICES
    lic = fluxio_license()
    box = QMessageBox(fx["win"])
    box.setWindowTitle("Pro funkcija")
    box.setText(f"<b>{feature}</b> je dostupno u Pro i Agency verziji.")
    box.setInformativeText(f"Vaša verzija: {lic['label']}.\nPro: {FLUXIO_PRICES['pro']} · Agency: {FLUXIO_PRICES['agency']}")
    buy = box.addButton("Kupi licencu", QMessageBox.ButtonRole.AcceptRole)
    act = box.addButton("Unesi ključ…", QMessageBox.ButtonRole.ActionRole)
    box.addButton("Zatvori", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() == buy:
        fluxio_open_url(FLUXIO_BUY_URL)
    elif box.clickedButton() == act:
        from dialogs.fluxio_dlg_license import fluxio_dlg_license
        fluxio_dlg_license(fx["win"])
    return False


def fluxio_require(feature_key, feature_name):
    return bool(fluxio_license()["limits"].get(feature_key)) or fluxio_upsell(feature_name)
