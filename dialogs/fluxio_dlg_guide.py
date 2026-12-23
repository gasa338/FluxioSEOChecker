"""
fluxIO dijalog: UPUTSTVO sa tekstom i videom (opšti — npr. „Kako se podešava PageSpeed API ključ“).

  ┌ Kako se podešava Google PageSpeed API ključ ─────────────────────────────┐
  │ [Korak po korak] [Video]                                                   │
  │  tekst (dialogs/fluxio_help_content.py)  |  plejer (lokalni MP4) ili link   │
  │ [Otvori Google Cloud Console] [Google uputstvo]                  [Zatvori] │
  └────────────────────────────────────────────────────────────────────────────┘

Uputstva: FLUXIO_GUIDES ispod (naslov, HTML, spoljni linkovi). Video: fluxio_config.FLUXIO_GUIDE_VIDEOS[id] —
lokalni fajl (pušta se ovde, QtMultimedia) ima prednost; inače „url“ (YouTube…) u pregledaču; inače „uskoro“.
"""
import os

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QStackedWidget, QStyle, QTabWidget,
                             QTextBrowser, QVBoxLayout, QWidget)

from dialogs.fluxio_help_content import FLUXIO_HELP_CSS, FLUXIO_PSI_KEY_GUIDE
from fluxio_config import FLUXIO_GUIDE_VIDEOS
from fluxio_shared import fluxio_open_url, fluxio_th, fx

FLUXIO_GUIDES = {
    "psi_key": {
        "title": "Kako se podešava Google PageSpeed API ključ",
        "sub": "Jednom podesite ključ (oko 3 minuta) — posle toga PageSpeed testovi rade za sve projekte.",
        "html": FLUXIO_PSI_KEY_GUIDE,
        "links": [("Otvori Google Cloud Console", "https://console.cloud.google.com/apis/library/pagespeedonline.googleapis.com"),
                  ("Google uputstvo (engleski)", "https://developers.google.com/speed/docs/insights/v5/get-started#APIKey")],
    },
}


def fluxio_app_dir():
    import fluxio_shared
    return getattr(fluxio_shared, "FLUXIO_DIR", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def fluxio_guide_video(guide_id):
    """('file', apsolutna putanja) / ('url', link) / (None, '')."""
    cfg = FLUXIO_GUIDE_VIDEOS.get(guide_id) or {}
    f = cfg.get("file") or ""
    if f:
        path = f if os.path.isabs(f) else os.path.join(fluxio_app_dir(), f)
        if os.path.isfile(path):
            return "file", path
    if cfg.get("url"):
        return "url", cfg["url"]
    return None, ""


def fluxio_fmt(ms):
    s = max(0, int(ms // 1000))
    return f"{s // 60}:{s % 60:02d}"


class FluxioVideo(QWidget):
    """Mali plejer: video, ▶/❚❚, traka pozicije, vreme, zvuk, otvaranje u spoljnom plejeru."""

    def __init__(self, path, parent=None):
        super().__init__(parent)
        from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
        from PyQt6.QtMultimediaWidgets import QVideoWidget
        self.path = path
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.video = QVideoWidget()
        self.video.setMinimumHeight(320)
        self.video.setStyleSheet("background: #000;")
        v.addWidget(self.video, 1)
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(0.8)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoOutput(self.video)
        bar = QHBoxLayout()
        self.btnPlay = QPushButton()
        self.btnPlay.setProperty("fxSize", "sm")
        self.btnPlay.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay))
        self.btnPlay.clicked.connect(self.toggle)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.sliderMoved.connect(self.player.setPosition)
        self.lblTime = QLabel("0:00 / 0:00")
        self.lblTime.setProperty("fxRole", "muted")
        self.btnMute = QPushButton("Zvuk")
        self.btnMute.setProperty("fxVariant", "ghost")
        self.btnMute.setProperty("fxSize", "sm")
        self.btnMute.setCheckable(True)
        self.btnMute.toggled.connect(lambda on: (self.audio.setMuted(on), self.btnMute.setText("Bez zvuka" if on else "Zvuk")))
        ext = QPushButton("Spoljni plejer")
        ext.setProperty("fxVariant", "ghost")
        ext.setProperty("fxSize", "sm")
        ext.setToolTip("Otvori video u podrazumevanom Windows plejeru (preko celog ekrana).")
        ext.clicked.connect(lambda: (self.player.pause(), os.startfile(self.path)) if hasattr(os, "startfile") else None)
        for wdg, st in ((self.btnPlay, 0), (self.slider, 1), (self.lblTime, 0), (self.btnMute, 0), (ext, 0)):
            bar.addWidget(wdg, st)
        v.addLayout(bar)
        self.lblErr = QLabel("")
        self.lblErr.setProperty("fxRole", "muted")
        self.lblErr.setWordWrap(True)
        self.lblErr.hide()
        v.addWidget(self.lblErr)
        self.player.positionChanged.connect(self.on_pos)
        self.player.durationChanged.connect(lambda d: (self.slider.setRange(0, d), self.on_pos(self.player.position())))
        self.player.playbackStateChanged.connect(self.on_state)
        self.player.errorOccurred.connect(self.on_error)
        self.player.setSource(QUrl.fromLocalFile(path))

    def toggle(self):
        from PyQt6.QtMultimedia import QMediaPlayer
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def on_pos(self, pos):
        if not self.slider.isSliderDown():
            self.slider.setValue(pos)
        self.lblTime.setText(f"{fluxio_fmt(pos)} / {fluxio_fmt(self.player.duration())}")

    def on_state(self, state):
        from PyQt6.QtMultimedia import QMediaPlayer
        icon = QStyle.StandardPixmap.SP_MediaPause if state == QMediaPlayer.PlaybackState.PlayingState else QStyle.StandardPixmap.SP_MediaPlay
        self.btnPlay.setIcon(self.style().standardIcon(icon))

    def on_error(self, *_):
        self.lblErr.setText(f"Video ne može da se pusti u aplikaciji ({self.player.errorString() or 'nepoznat format'}). "
                            "Kliknite „Spoljni plejer“. Preporučen format: MP4 (H.264 + AAC).")
        self.lblErr.show()

    def stop(self):
        self.player.stop()


def fluxio_dlg_guide(guide_id="psi_key", parent=None, tab="text"):
    g = FLUXIO_GUIDES[guide_id]
    d = QDialog(parent or fx["win"])
    d.setWindowTitle(g["title"])
    d.resize(860, 680)
    v = QVBoxLayout(d)
    v.setContentsMargins(22, 18, 22, 16)
    v.setSpacing(8)
    t = QLabel(g["title"])
    t.setProperty("fxRole", "panelTitle")
    s = QLabel(g.get("sub", ""))
    s.setProperty("fxRole", "muted")
    s.setWordWrap(True)
    v.addWidget(t)
    v.addWidget(s)

    tabs = QTabWidget()
    txt = QTextBrowser()
    txt.setOpenExternalLinks(True)
    txt.setHtml(fluxio_th(FLUXIO_HELP_CSS + g["html"]))
    tabs.addTab(txt, "Korak po korak")

    kind, src = fluxio_guide_video(guide_id)
    page = QWidget()
    pv = QVBoxLayout(page)
    pv.setContentsMargins(12, 12, 12, 12)
    d.player = None
    if kind == "file":
        try:
            d.player = FluxioVideo(src, page)
            pv.addWidget(d.player, 1)
        except Exception as e:                                   # QtMultimedia nije dostupan u ovoj instalaciji
            kind, err = "error", f"{e.__class__.__name__}: {e}"
    if kind != "file":
        msg = QLabel()
        msg.setWordWrap(True)
        msg.setTextFormat(Qt.TextFormat.RichText)
        msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if kind == "url":
            msg.setText("<p style='font-size:15px'><b>Video uputstvo</b></p><p>Video se otvara u pregledaču.</p>")
            pv.addStretch(1)
            pv.addWidget(msg)
            b = QPushButton("▶ Pogledaj video")
            b.setProperty("fxVariant", "accent")
            b.clicked.connect(lambda: fluxio_open_url(src))
            row = QHBoxLayout()
            row.addStretch(1)
            row.addWidget(b)
            row.addStretch(1)
            pv.addLayout(row)
            pv.addStretch(1)
        else:
            extra = f"<br><br><span style='font-size:11px'>({err})</span>" if kind == "error" else ""
            msg.setText("<p style='font-size:15px'><b>Video uputstvo uskoro</b></p>"
                        "<p>Do tada pratite uputstvo „Korak po korak“ — ima sve korake.</p>" + extra)
            msg.setProperty("fxRole", "muted")
            pv.addStretch(1)
            pv.addWidget(msg)
            pv.addStretch(1)
    tabs.addTab(page, "Video" if kind in ("file", "url") else "Video (uskoro)")
    v.addWidget(tabs, 1)
    if tab == "video":
        tabs.setCurrentIndex(1)

    bottom = QHBoxLayout()
    for label, url in g.get("links", []):
        b = QPushButton(label)
        b.setProperty("fxVariant", "ghost")
        b.setProperty("fxSize", "sm")
        b.clicked.connect(lambda _=False, u=url: fluxio_open_url(u))
        bottom.addWidget(b)
    bottom.addStretch(1)
    close = QPushButton("Zatvori")
    close.setProperty("fxVariant", "accent")
    close.clicked.connect(d.accept)
    bottom.addWidget(close)
    v.addLayout(bottom)
    d.finished.connect(lambda _: d.player.stop() if d.player else None)
    tabs.currentChanged.connect(lambda i: d.player.stop() if d.player and i == 0 else None)
    d.tabs = tabs
    d.exec()
    return d
