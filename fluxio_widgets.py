"""
fluxIO systems — grafički elementi kontrolne table (QPainter, bez dodatnih biblioteka), u bojama aktivne teme.
  FluxioBars  — mini stubići u KPI karticama
  FluxioArea  — glatka površinska kriva sa drugom (isprekidanom) serijom i oznakom vrha
  fluxio_card — kartica sa zaobljenim uglovima i blagom senkom
"""
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QFrame, QGraphicsDropShadowEffect, QSizePolicy, QWidget

from fluxio_icons import fluxio_resolve_color
from fluxio_theme import fluxio_is_dark


def fluxio_card(name=None, shadow=True, kind="card"):
    card = QFrame()
    card.setProperty("fxDash", kind)
    if name:
        card.setObjectName(name)
    if shadow:
        eff = QGraphicsDropShadowEffect(card)
        eff.setBlurRadius(28)
        eff.setOffset(0, 6)
        eff.setColor(QColor(17, 24, 39, 18))
        card.setGraphicsEffect(eff)
    return card


def fluxio_alpha(color, a):
    c = QColor(fluxio_resolve_color(color))
    c.setAlpha(a)
    return c


class FluxioBars(QWidget):
    """Mini stubići: vrednosti (0..max), boja iz teme; najveći stubić je najjači."""

    def __init__(self, color="accent", height=64, parent=None):
        super().__init__(parent)
        self.values, self.color, self.max, self.tips = [], color, None, []
        self.setMinimumHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(height)

    def set_values(self, values, color=None, maximum=None, tips=None):
        self.values = [max(0.0, float(v or 0)) for v in values]
        self.color = color or self.color
        self.max = maximum
        self.tips = tips or []
        self.setToolTip("\n".join(self.tips))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        vals = self.values or [0.25, 0.45, 0.3, 0.6, 0.4, 0.75, 0.5]
        empty = not self.values
        top = self.max or max(vals) or 1
        n = len(vals)
        gap = 8 if n <= 8 else 4
        w = (self.width() - gap * (n - 1)) / n
        H = self.height()
        peak = max(range(n), key=lambda i: vals[i])
        for i, v in enumerate(vals):
            h = max(6.0, (H - 2) * min(1.0, v / top))
            r = QRectF(i * (w + gap), H - h, w, h)
            g = QLinearGradient(r.topLeft(), r.bottomLeft())
            strong = 230 if i == peak else 150
            if empty:
                strong = 40
            g.setColorAt(0, fluxio_alpha(self.color, strong))
            g.setColorAt(1, fluxio_alpha(self.color, int(strong * 0.35)))
            path = QPainterPath()
            rad = min(6.0, w / 3)
            path.addRoundedRect(r.adjusted(0, 0, 0, rad), rad, rad)
            p.setClipRect(QRectF(0, 0, self.width(), H))
            p.fillPath(path, g)
        p.end()


def fluxio_smooth(points):
    """Catmull-Rom → kubne Bezier krive (glatka linija kroz sve tačke)."""
    path = QPainterPath(points[0])
    for i in range(len(points) - 1):
        p0 = points[i - 1] if i > 0 else points[i]
        p1, p2 = points[i], points[i + 1]
        p3 = points[i + 2] if i + 2 < len(points) else p2
        c1 = QPointF(p1.x() + (p2.x() - p0.x()) / 6, p1.y() + (p2.y() - p0.y()) / 6)
        c2 = QPointF(p2.x() - (p3.x() - p1.x()) / 6, p2.y() - (p3.y() - p1.y()) / 6)
        path.cubicTo(c1, c2, p2)
    return path


class FluxioArea(QWidget):
    """Površinska kriva: main (puna, sa gradijentom) + second (isprekidana) + oznaka najveće vrednosti."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.main, self.second, self.labels, self.peak_fmt, self.empty_text = [], [], [], "{}", ""
        self.setMinimumHeight(240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_series(self, main, second=None, labels=None, peak_fmt="{}", empty_text="Pokrenite analizu da biste videli grafikon"):
        self.main = [float(v or 0) for v in main]
        self.second = [float(v or 0) for v in (second or [])]
        self.labels = labels or []
        self.peak_fmt = peak_fmt
        self.empty_text = empty_text
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        L, T, R, B = 8, 46, 8, 26
        W, H = self.width() - L - R, self.height() - T - B
        main = self.main if len(self.main) >= 2 else [30, 34, 31, 40, 52, 78, 64, 42, 36, 48, 70]
        empty = len(self.main) < 2
        second = self.second if len(self.second) == len(self.main) and not empty else []
        top = max(main + second) * 1.12 or 1
        step = W / (len(main) - 1)
        pts = [QPointF(L + i * step, T + H - H * v / top) for i, v in enumerate(main)]
        line = fluxio_smooth(pts)
        area = QPainterPath(line)
        area.lineTo(pts[-1].x(), T + H)
        area.lineTo(pts[0].x(), T + H)
        area.closeSubpath()
        g = QLinearGradient(0, T, 0, T + H)
        g.setColorAt(0, fluxio_alpha("accent", 30 if empty else 110))
        g.setColorAt(1, fluxio_alpha("accent", 4))
        p.fillPath(area, g)
        p.setPen(QPen(fluxio_alpha("accent", 70 if empty else 255), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(line)
        if second:
            pts2 = [QPointF(L + i * step, T + H - H * v / top) for i, v in enumerate(second)]
            pen = QPen(QColor(fluxio_resolve_color("success")), 2, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap)
            pen.setDashPattern([4, 3])
            p.setPen(pen)
            p.drawPath(fluxio_smooth(pts2))
        f = QFont(self.font())
        f.setPixelSize(10)
        p.setFont(f)
        p.setPen(QColor(fluxio_resolve_color("faint")))
        if self.labels and not empty:
            ticks = min(5, len(self.labels))
            for k in range(ticks):
                i = round(k * (len(self.labels) - 1) / max(1, ticks - 1))
                x = L + i * step
                p.drawText(QRectF(x - 40, T + H + 6, 80, 16), Qt.AlignmentFlag.AlignHCenter, str(self.labels[i]))
        if empty:
            f.setPixelSize(13)
            p.setFont(f)
            p.setPen(QColor(fluxio_resolve_color("muted")))
            p.drawText(QRectF(L, T, W, H), Qt.AlignmentFlag.AlignCenter, self.empty_text)
            p.end()
            return
        i = max(range(len(main)), key=lambda k: main[k])
        pt = pts[i]
        p.setPen(QPen(QColor(fluxio_resolve_color("accent")), 3))
        p.setBrush(QColor(fluxio_resolve_color("surface")))
        p.drawEllipse(pt, 6, 6)
        text = self.peak_fmt.format(main[i])
        f.setPixelSize(11)
        f.setBold(True)
        p.setFont(f)
        tw = p.fontMetrics().horizontalAdvance(text) + 22
        bx = min(max(L, pt.x() - tw / 2), L + W - tw)
        bubble = QRectF(bx, max(4, pt.y() - 38), tw, 24)
        p.setPen(QPen(QColor(fluxio_resolve_color("line")), 1))
        p.setBrush(QColor(fluxio_resolve_color("raised" if fluxio_is_dark() else "accent_soft")))
        p.drawRoundedRect(bubble, 8, 8)
        p.setPen(QColor(fluxio_resolve_color("ink")))
        p.drawText(bubble, Qt.AlignmentFlag.AlignCenter, text)
        p.end()
