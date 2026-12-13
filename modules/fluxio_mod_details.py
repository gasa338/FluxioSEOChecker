"""
fluxIO modul: Detalji reda
Prikazuje CEO sadržaj izabranog reda iz bilo koje tabele (bez skraćivanja „…“), sa prelomom teksta.
Izgled: ui/modules/details.ui
"""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QGuiApplication
from PyQt6.QtWidgets import QHeaderView, QSizePolicy, QTableWidgetItem

import fluxio_core as fc
from fluxio_shared import FLUXIO_COLORS, fluxio_color, fluxio_open_url

KEY = "details"
TITLE = "Detalji reda"
AREA = "bottom"


def fluxio_setup(w):
    t = w.tblDetails
    t.setColumnCount(2)
    t.setHorizontalHeaderLabels(["Polje", "Vrednost"])
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setMinimumSectionSize(18)
    t.verticalHeader().setDefaultSectionSize(20)
    t.horizontalHeader().setVisible(False)
    t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
    t.horizontalHeader().setStretchLastSection(True)
    t.setColumnWidth(0, 170)
    # Panel sme da se smanji skroz (do trake sa naslovom) — ne „gura“ module iznad sebe
    t.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
    w.setMinimumHeight(0)
    w.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Ignored)
    t.setWordWrap(True)
    t.horizontalHeader().sectionResized.connect(lambda *_: fluxio_row_heights(t))
    t.setTextElideMode(Qt.TextElideMode.ElideNone)
    w.values = {}
    w.btnDetCopy.clicked.connect(lambda: QGuiApplication.clipboard().setText(
        "\n".join(f"{k}: {v}" for k, v in w.values.items())))
    w.btnDetOpen.clicked.connect(lambda: fluxio_open_first_link(w))
    w.btnDetOpen.setEnabled(False)


def fluxio_message(w, text):
    """Prazan panel sa porukom (npr. kada aktivni modul nema izabran red)."""
    w.values = {}
    w.lblDetTitle.setText(text)
    w.tblDetails.setRowCount(0)
    w.btnDetOpen.setEnabled(False)


def fluxio_show_row(w, table, values):
    w.values = values
    title = table.window().windowTitle() if table.window() is not table else ""
    w.lblDetTitle.setText(f"{values.get('URL') or values.get('Slika') or values.get('Asset') or next(iter(values.values()), '')}"[:140])
    t = w.tblDetails
    t.setRowCount(len(values))
    for r, (k, v) in enumerate(values.items()):
        key = QTableWidgetItem(k)
        f = key.font()
        f.setWeight(QFont.Weight.DemiBold)
        key.setFont(f)
        key.setForeground(QBrush(QColor(fluxio_color("muted"))))
        key.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        val = QTableWidgetItem(v)
        val.setFlags(val.flags() | Qt.ItemFlag.ItemIsSelectable)
        level = fc.fluxio_level(v, k) if k in fc.FLUXIO_STATUS_COLS else None
        if level:
            val.setForeground(QBrush(QColor(FLUXIO_COLORS[level][0])))
        val.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        t.setItem(r, 0, key)
        t.setItem(r, 1, val)
    fluxio_row_heights(t)
    w.btnDetOpen.setEnabled(any(str(v).startswith("http") for v in values.values()))


def fluxio_row_heights(t):
    """Kompaktni redovi: 20 px po liniji teksta, više samo kad vrednost ne staje u jedan red."""
    fm = t.fontMetrics()
    width = max(100, t.columnWidth(1) - 14)
    line = fm.height() + 2
    for r in range(t.rowCount()):
        text = t.item(r, 1).text() if t.item(r, 1) else ""
        lines = sum(max(1, -(-fm.horizontalAdvance(part) // width)) for part in (text.split("\n") or [""]))
        t.setRowHeight(r, max(20, min(lines, 12) * line + 4))


def fluxio_open_first_link(w):
    for k in ("Slika", "Asset", "Href", "URL"):
        v = w.values.get(k, "")
        if v.startswith("http"):
            fluxio_open_url(v)
            return
