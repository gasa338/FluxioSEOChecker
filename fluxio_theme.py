"""
fluxIO systems — teme (svetla / tamna / prema sistemu).
ui/fluxio_style.qss je ŠABLON: vrednosti @naziv se zamenjuju bojama iz FLUXIO_THEMES pri primeni teme.
Bez zavisnosti od ostatka aplikacije — fluxio_shared i moduli uvoze odavde (FLUXIO_COLORS, fluxio_color).
"""
import os
import re
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QGuiApplication, QPalette

FLUXIO_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
FLUXIO_THEME_MODES = [("system", "Prema sistemu"), ("light", "Svetla"), ("dark", "Tamna")]

FLUXIO_THEMES = {
    "light": {
        "bg": "#f4f5f8", "surface": "#ffffff", "surface2": "#f9fafb", "raised": "#ffffff", "hover": "#f1f3f5",
        "zebra": "#fafbfc", "line": "#e5e7eb", "line2": "#d1d5db", "line_soft": "#f0f1f3",
        "ink": "#111827", "text": "#1f2937", "muted": "#6b7280", "faint": "#9ca3af", "disabled": "#c4c9d1",
        "accent": "#6e56f5", "accent_hover": "#5b43e6", "accent_text": "#ffffff", "accent_soft": "#f1eeff",
        "accent_line": "#d9d1ff", "accent_disabled": "#c9bffb", "accent2": "#3fb4f2",
        "selection": "#ebe7ff", "selection_text": "#111827",
        "btn": "#1f2937", "btn_hover": "#111827", "btn_text": "#ffffff",
        "ghost": "#ffffff", "ghost_hover": "#f3f4f6",
        "input": "#ffffff", "code": "#f6f7f9",
        "bar": "#f4f5f8", "bar_text": "#6b7280", "bar_strong": "#111827", "bar_input": "#ffffff", "bar_line": "#e5e7eb",
        "tooltip": "#1f2937", "tooltip_text": "#ffffff",
        "log": "#111827", "log_text": "#d1d5db",
        "success": "#10b981", "warning": "#d48a00", "error": "#dc3c43", "info": "#3b63d9",
        "success_bg": "#e7f6ef", "warning_bg": "#fdf4e1", "error_bg": "#fdeced", "info_bg": "#ebf0ff",
        "neutral": "#9ca3af", "neutral_bg": "#f0f1f3",
        "chip": "#f0f1f3", "chip_text": "#374151",
        "check_icon": "check-white.svg", "chevron_icon": "chevron-light.svg",
    },
    "dark": {
        "bg": "#0e1014", "surface": "#16191f", "surface2": "#1b1f26", "raised": "#1f232b", "hover": "#232831",
        "zebra": "#191c23", "line": "#262b34", "line2": "#343a45", "line_soft": "#1f232b",
        "ink": "#f3f4f6", "text": "#d9dde3", "muted": "#8d95a3", "faint": "#636b78", "disabled": "#4b525e",
        "accent": "#8b7bff", "accent_hover": "#a093ff", "accent_text": "#ffffff", "accent_soft": "#25203f",
        "accent_line": "#3c3470", "accent_disabled": "#3d3666", "accent2": "#4cc3ff",
        "selection": "#2b2652", "selection_text": "#f3f4f6",
        "btn": "#e5e7eb", "btn_hover": "#ffffff", "btn_text": "#111318",
        "ghost": "#1b1f26", "ghost_hover": "#252a33",
        "input": "#12151a", "code": "#1d2129",
        "bar": "#1b1f26", "bar_text": "#a9b0bc", "bar_strong": "#f3f4f6", "bar_input": "#12151a", "bar_line": "#343a45",
        "tooltip": "#2a2f39", "tooltip_text": "#f3f4f6",
        "log": "#0a0c0f", "log_text": "#c9ced6",
        "success": "#34c48b", "warning": "#e3a52b", "error": "#f06a6f", "info": "#7c9bff",
        "success_bg": "#12301f", "warning_bg": "#332810", "error_bg": "#3a181b", "info_bg": "#1a2445",
        "neutral": "#8d95a3", "neutral_bg": "#242932",
        "chip": "#252a33", "chip_text": "#c9ced6",
        "check_icon": "check-white.svg", "chevron_icon": "chevron-dark.svg",
    },
}

# Boje statusa (tekst, pozadina) — rečnik se menja U MESTU pri promeni teme, pa postojeći importi ostaju ispravni
FLUXIO_COLORS = {}
FLUXIO_ACTIVE = {"name": "light", "mode": "system"}

# Boje iz starog (svetlog) dizajna koje se pojavljuju u HTML tekstu labela → nazivi u temi
FLUXIO_HTML_FG = {"#677080": "muted", "#12151a": "ink", "#1d222b": "text", "#2a303a": "text", "#e0464c": "error",
                  "#12a06c": "success", "#c98400": "warning", "#3e63dd": "info", "#ff6a3d": "accent"}
FLUXIO_HTML_BG = {"#f3f1ec": "code", "#eef0f3": "chip", "#ffffff": "surface", "#f4f5f7": "bg"}
FLUXIO_HTML_LINE = {"#e4e7ec": "line"}


def fluxio_color(name):
    """Boja iz aktivne teme, npr. fluxio_color('muted')."""
    return FLUXIO_THEMES[FLUXIO_ACTIVE["name"]][name]


def fluxio_is_dark():
    return FLUXIO_ACTIVE["name"] == "dark"


def fluxio_th(html_text):
    """Prilagođava boje u HTML-u za labele i preglede aktivnoj temi (izveštaji/PDF ostaju svetli)."""
    t = FLUXIO_THEMES[FLUXIO_ACTIVE["name"]]

    def sub(m):
        prop, value = m.group(1), m.group(2).lower()
        if prop == "background":
            if value == "#12151a":                         # tamni blok koda ostaje taman
                return m.group(0) if FLUXIO_ACTIVE["name"] == "light" else f"{prop}:{t['log']}"
            key = FLUXIO_HTML_BG.get(value)
        elif prop.startswith("border"):
            key = FLUXIO_HTML_LINE.get(value)
        else:
            key = FLUXIO_HTML_FG.get(value) if value != "#e4e7ec" else None
        return f"{prop}:{t[key]}" if key else m.group(0)

    return re.sub(r"(color|background|border-bottom|border)\s*:\s*(#[0-9a-fA-F]{6})", sub, html_text)


def fluxio_system_scheme():
    try:
        scheme = QGuiApplication.styleHints().colorScheme()
        return "dark" if scheme == Qt.ColorScheme.Dark else "light"
    except AttributeError:                                  # Qt < 6.5
        return "light"


def fluxio_resolve(mode):
    return fluxio_system_scheme() if mode == "system" else (mode if mode in FLUXIO_THEMES else "light")


def fluxio_palette(t):
    p = QPalette()
    roles = {
        QPalette.ColorRole.Window: t["bg"], QPalette.ColorRole.WindowText: t["text"],
        QPalette.ColorRole.Base: t["surface"], QPalette.ColorRole.AlternateBase: t["zebra"],
        QPalette.ColorRole.Text: t["text"], QPalette.ColorRole.Button: t["surface2"],
        QPalette.ColorRole.ButtonText: t["text"], QPalette.ColorRole.BrightText: t["ink"],
        QPalette.ColorRole.Highlight: t["selection"], QPalette.ColorRole.HighlightedText: t["selection_text"],
        QPalette.ColorRole.ToolTipBase: t["tooltip"], QPalette.ColorRole.ToolTipText: t["tooltip_text"],
        QPalette.ColorRole.PlaceholderText: t["faint"], QPalette.ColorRole.Link: t["info"],
        QPalette.ColorRole.LinkVisited: t["info"],
        QPalette.ColorRole.Light: t["raised"], QPalette.ColorRole.Midlight: t["line"],
        QPalette.ColorRole.Mid: t["line2"], QPalette.ColorRole.Dark: t["line2"], QPalette.ColorRole.Shadow: "#000000",
    }
    for role, value in roles.items():
        p.setColor(role, QColor(value))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, QColor(t["disabled"]))
    return p


def fluxio_stylesheet(name):
    t = dict(FLUXIO_THEMES[name])
    t["icons"] = os.path.join(FLUXIO_DIR, "ui", "icons").replace("\\", "/")
    with open(os.path.join(FLUXIO_DIR, "ui", "fluxio_style.qss"), encoding="utf-8") as f:
        qss = re.sub(r"/\*.*?\*/", "", f.read(), flags=re.S)     # komentari smeju da pominju @nazive
    # @naziv → vrednost (nepoznat naziv = KeyError, da se greška u šablonu odmah vidi)
    return re.sub(r"@([a-z_0-9]+)", lambda m: t[m.group(1)], qss)


def fluxio_apply_theme(app, mode):
    """Primeni temu ('system' / 'light' / 'dark'). Vraća stvarno primenjenu ('light' / 'dark')."""
    name = fluxio_resolve(mode)
    FLUXIO_ACTIVE.update(name=name, mode=mode)
    t = FLUXIO_THEMES[name]
    FLUXIO_COLORS.clear()
    FLUXIO_COLORS.update({
        "success": (t["success"], t["success_bg"]), "warning": (t["warning"], t["warning_bg"]),
        "error": (t["error"], t["error_bg"]), "info": (t["info"], t["info_bg"]), None: (t["neutral"], t["neutral_bg"]),
    })
    app.setPalette(fluxio_palette(t))
    app.setStyleSheet(fluxio_stylesheet(name))
    return name


# Podrazumevane (svetle) boje dok se tema ne primeni — npr. u testovima bez GUI-ja
FLUXIO_COLORS.update({
    "success": ("#0f9d68", "#e7f6ef"), "warning": ("#b77900", "#fdf4e1"), "error": ("#dc3c43", "#fdeced"),
    "info": ("#3b63d9", "#ebf0ff"), None: ("#9ca3af", "#f0f1f3"),
})
