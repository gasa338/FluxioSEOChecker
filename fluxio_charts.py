"""
fluxIO systems — grafikoni crtani direktno sa QPainter-om (bez dodatnih biblioteka).
Svaka funkcija vraća QImage (2× rezolucija) — koristi se u modulu Vizualizacije i u izveštaju.
"""
import base64

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPen

FLUXIO_INK = "#12151a"
FLUXIO_MUTED = "#677080"
FLUXIO_LINE = "#e4e7ec"
FLUXIO_PALETTE = ["#ff6a3d", "#12151a", "#3e63dd", "#12a06c", "#c98400", "#e0464c", "#8b5cf6", "#0ea5e9",
                  "#9aa1ad", "#f59e0b"]
FLUXIO_SCALE = 2


def fluxio_canvas(width, height):
    img = QImage(width * FLUXIO_SCALE, height * FLUXIO_SCALE, QImage.Format.Format_ARGB32_Premultiplied)
    img.setDevicePixelRatio(FLUXIO_SCALE)
    img.fill(QColor("#ffffff"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    return img, p


def fluxio_font(size, bold=False):
    f = QFont("Segoe UI")
    f.setPointSizeF(size)
    f.setBold(bold)
    return f


def fluxio_title(p, title, width, subtitle=""):
    p.setPen(QColor(FLUXIO_INK))
    p.setFont(fluxio_font(10.5, True))
    p.drawText(QRectF(16, 10, width - 32, 22), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title)
    if subtitle:
        p.setPen(QColor(FLUXIO_MUTED))
        p.setFont(fluxio_font(8))
        p.drawText(QRectF(16, 30, width - 32, 16), Qt.AlignmentFlag.AlignLeft, subtitle)


def fluxio_chart_hbar(title, items, width=560, unit="", subtitle=""):
    """items = [(oznaka, vrednost, boja|None)] — horizontalni bar grafikon."""
    items = items[:14]
    row_h = 26
    top = 52 if subtitle else 44
    height = top + max(1, len(items)) * row_h + 14
    img, p = fluxio_canvas(width, height)
    fluxio_title(p, title, width, subtitle)
    if not items:
        p.setPen(QColor(FLUXIO_MUTED))
        p.drawText(QRectF(16, top, width - 32, 20), Qt.AlignmentFlag.AlignLeft, "Nema podataka")
        p.end()
        return img
    label_w = min(200, max(80, max(len(str(l)) for l, _, _ in items) * 7))
    max_v = max(v for _, v, _ in items) or 1
    bar_w = width - label_w - 32 - 70
    for i, (label, value, color) in enumerate(items):
        y = top + i * row_h
        p.setPen(QColor("#2a303a"))
        p.setFont(fluxio_font(8.5))
        text = str(label) if len(str(label)) <= 30 else str(label)[:28] + "…"
        p.drawText(QRectF(16, y, label_w, row_h - 6), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#f0f1f4"))
        p.drawRoundedRect(QRectF(24 + label_w, y + 5, bar_w, row_h - 16), 4, 4)
        p.setBrush(QColor(color or FLUXIO_PALETTE[0]))
        p.drawRoundedRect(QRectF(24 + label_w, y + 5, max(3, bar_w * value / max_v), row_h - 16), 4, 4)
        p.setPen(QColor(FLUXIO_INK))
        p.setFont(fluxio_font(8.5, True))
        shown = f"{value:,.0f}".replace(",", ".") if isinstance(value, (int, float)) and value >= 10 else f"{value:g}"
        p.drawText(QRectF(30 + label_w + bar_w, y, 70, row_h - 6), Qt.AlignmentFlag.AlignVCenter, shown + unit)
    p.end()
    return img


def fluxio_chart_donut(title, items, width=560, height=250, subtitle=""):
    """items = [(oznaka, vrednost, boja|None)] — prsten sa legendom."""
    items = [(l, v, c) for l, v, c in items if v][:9]
    img, p = fluxio_canvas(width, height)
    fluxio_title(p, title, width, subtitle)
    total = sum(v for _, v, _ in items)
    size = height - 70
    rect = QRectF(28, 52, size, size)
    if not total:
        p.setPen(QColor(FLUXIO_MUTED))
        p.drawText(QRectF(16, 52, width - 32, 20), Qt.AlignmentFlag.AlignLeft, "Nema podataka")
        p.end()
        return img
    start = 90 * 16
    pen_w = 26
    inner = rect.adjusted(pen_w / 2, pen_w / 2, -pen_w / 2, -pen_w / 2)
    for i, (label, value, color) in enumerate(items):
        span = -int(round(360 * 16 * value / total))
        pen = QPen(QColor(color or FLUXIO_PALETTE[i % len(FLUXIO_PALETTE)]), pen_w)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        p.setPen(pen)
        p.drawArc(inner, start, span)
        start += span
    p.setPen(QColor(FLUXIO_INK))
    p.setFont(fluxio_font(16, True))
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"{total:,}".replace(",", "."))
    lx = 28 + size + 30
    for i, (label, value, color) in enumerate(items):
        y = 56 + i * 20
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color or FLUXIO_PALETTE[i % len(FLUXIO_PALETTE)]))
        p.drawRoundedRect(QRectF(lx, y + 4, 10, 10), 3, 3)
        p.setPen(QColor("#2a303a"))
        p.setFont(fluxio_font(8.5))
        txt = str(label) if len(str(label)) <= 34 else str(label)[:32] + "…"
        p.drawText(QRectF(lx + 18, y, width - lx - 90, 18), Qt.AlignmentFlag.AlignVCenter, txt)
        p.setFont(fluxio_font(8.5, True))
        p.drawText(QRectF(width - 90, y, 74, 18), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                   f"{value} · {round(100 * value / total)}%")
    p.end()
    return img


def fluxio_chart_score(score, grade, label, width=260, height=220):
    """Merač ukupnog skora (0–100)."""
    img, p = fluxio_canvas(width, height)
    color = "#12a06c" if score >= 75 else "#c98400" if score >= 50 else "#e0464c"
    rect = QRectF((width - 160) / 2, 18, 160, 160)
    pen = QPen(QColor("#eef0f3"), 16)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawArc(rect, 225 * 16, -270 * 16)
    pen.setColor(QColor(color))
    p.setPen(pen)
    p.drawArc(rect, 225 * 16, -int(270 * 16 * score / 100))
    p.setPen(QColor(FLUXIO_INK))
    p.setFont(fluxio_font(30, True))
    p.drawText(rect.adjusted(0, -10, 0, -10), Qt.AlignmentFlag.AlignCenter, str(score))
    p.setFont(fluxio_font(9))
    p.setPen(QColor(FLUXIO_MUTED))
    p.drawText(rect.adjusted(0, 50, 0, 0), Qt.AlignmentFlag.AlignCenter, "od 100")
    p.setPen(QColor(color))
    p.setFont(fluxio_font(12, True))
    p.drawText(QRectF(0, 178, width, 24), Qt.AlignmentFlag.AlignCenter, f"{grade} · {label}")
    p.end()
    return img


def fluxio_image_png(img):
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba)


def fluxio_image_data_uri(img):
    return "data:image/png;base64," + base64.b64encode(fluxio_image_png(img)).decode()


def fluxio_chart_line(title, points, width=900, height=260, threshold=None, subtitle=""):
    """points = [(timestamp, vrednost_ms | None, ok)] — vremenska serija odziva sa pragom i greškama (crvene tačke)."""
    import time as _t
    img, p = fluxio_canvas(width, height)
    fluxio_title(p, title, width, subtitle)
    left, right, top, bottom = 56, 18, 48, 30
    pw, ph = width - left - right, height - top - bottom
    vals = [v for _, v, _ in points if v is not None]
    if len(points) < 1:
        p.setPen(QColor(FLUXIO_MUTED))
        p.drawText(QRectF(16, top, width - 32, 20), Qt.AlignmentFlag.AlignLeft, "Nema podataka — pokrenite praćenje.")
        p.end()
        return img
    vmax = max(vals + [threshold or 0, 100]) * 1.15
    t0, t1 = points[0][0], points[-1][0]
    span = max(1.0, t1 - t0)
    x = lambda t: left + pw * (t - t0) / span if len(points) > 1 else left + pw / 2
    y = lambda v: top + ph - ph * v / vmax
    p.setFont(fluxio_font(7.5))
    for k in range(5):
        v = vmax * k / 4
        yy = y(v)
        p.setPen(QPen(QColor("#eef0f3"), 1))
        p.drawLine(int(left), int(yy), int(left + pw), int(yy))
        p.setPen(QColor(FLUXIO_MUTED))
        p.drawText(QRectF(0, yy - 8, left - 8, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{int(v)}")
    fmt = "%H:%M" if span < 86400 * 1.5 else "%d.%m."
    for k in range(5):
        t = t0 + span * k / 4
        p.drawText(QRectF(x(t) - 40, top + ph + 6, 80, 16), Qt.AlignmentFlag.AlignCenter, _t.strftime(fmt, _t.localtime(t)))
    if threshold:
        pen = QPen(QColor("#e0464c"), 1, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.drawLine(int(left), int(y(threshold)), int(left + pw), int(y(threshold)))
        p.drawText(QRectF(left + pw - 140, y(threshold) - 16, 140, 14), Qt.AlignmentFlag.AlignRight, f"prag {threshold} ms")
    pen = QPen(QColor(FLUXIO_PALETTE[0]), 2)
    p.setPen(pen)
    prev = None
    for t, v, ok in points:
        if v is None or not ok:
            prev = None
            continue
        pt = (x(t), y(v))
        if prev:
            p.drawLine(int(prev[0]), int(prev[1]), int(pt[0]), int(pt[1]))
        prev = pt
    for t, v, ok in points:
        p.setPen(Qt.PenStyle.NoPen)
        if not ok:
            p.setBrush(QColor("#e0464c"))
            p.drawEllipse(QRectF(x(t) - 4, top + ph - 8, 8, 8))
        elif v is not None and len(points) <= 120:
            p.setBrush(QColor("#e0464c" if threshold and v > threshold else FLUXIO_PALETTE[0]))
            p.drawEllipse(QRectF(x(t) - 2.5, y(v) - 2.5, 5, 5))
    p.end()
    return img
