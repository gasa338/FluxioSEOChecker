"""
fluxIO systems — JavaScript renderovanje stranica (Chromium preko QtWebEngine).
Prikuplja: poruke JS konzole (greške/upozorenja), vreme DOMContentLoaded i Load, broj reči i H1 posle renderovanja.
Opciono: zahteva  pip install PyQt6-WebEngine . Radi u GUI niti (stranica po stranica), bez blokiranja prozora.
"""
import json
import time

from PyQt6.QtCore import QTimer, QUrl

try:
    from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
    FLUXIO_HAS_WEBENGINE = True
except ImportError:
    FLUXIO_HAS_WEBENGINE = False
    QWebEnginePage = object

FLUXIO_JS_METRICS = """(function(){
  var n = performance.getEntriesByType('navigation')[0] || {};
  var res = performance.getEntriesByType('resource') || [];
  var txt = document.body ? document.body.innerText : '';
  return JSON.stringify({
    dcl: Math.round(n.domContentLoadedEventEnd || 0), load: Math.round(n.loadEventEnd || 0),
    ttfb: Math.round(n.responseStart || 0), words: (txt.match(/[\\p{L}\\p{N}]+/gu) || []).length,
    h1: document.querySelectorAll('h1').length, title: document.title, resources: res.length,
    transfer: Math.round(res.reduce(function(a, r){ return a + (r.transferSize || 0); }, 0) / 1024),
    failed: res.filter(function(r){ return (r.responseStatus || 0) >= 400; }).map(function(r){ return [r.name, r.responseStatus]; }),
    design: __DESIGN__
  });
})();"""
from fluxio_design import FLUXIO_JS_DESIGN  # noqa: E402  — izračunati stilovi: boje, fontovi, H1–H6, kontrast (WCAG)
FLUXIO_JS_METRICS = FLUXIO_JS_METRICS.replace("__DESIGN__", FLUXIO_JS_DESIGN)

FLUXIO_JS_LEVELS = {0: "Info", 1: "Upozorenje", 2: "Greška"}
fluxio_js_state = {}   # drži reference (profil, stranica, tajmer) dok traje renderovanje


class FluxioJsPage(QWebEnginePage):
    """Jedina klasa: hvata poruke JS konzole."""

    def javaScriptConsoleMessage(self, level, message, line, source):
        fluxio_js_state.setdefault("messages", []).append((FLUXIO_JS_LEVELS.get(int(level.value), str(level)), message, line, source))


def fluxio_js_render(urls, on_item, on_progress, on_done, timeout_ms=30000, settle_ms=1500):
    """Renderuje URL-ove redom. on_item(url, console_rows, render_dict) za svaki."""
    if not FLUXIO_HAS_WEBENGINE:
        on_done({"error": "QtWebEngine nije instaliran. Pokrenite:  pip install PyQt6-WebEngine"})
        return
    profile = QWebEngineProfile()          # privatni profil (bez kolačića i keša na disku)
    page = FluxioJsPage(profile)
    timer = QTimer(singleShot=True)
    st = fluxio_js_state
    st.clear()
    st.update({"profile": profile, "page": page, "timer": timer, "i": -1, "urls": list(urls), "stop": False,
               "messages": [], "t0": 0.0, "done_cb": on_done, "busy": False})

    def nxt():
        if st["stop"] or st["i"] + 1 >= len(st["urls"]):
            finish({"count": st["i"] + 1, "stopped": st["stop"]})
            return
        st["i"] += 1
        st["messages"] = []
        st["busy"] = True
        st["t0"] = time.time()
        timer.start(timeout_ms)
        page.load(QUrl(st["urls"][st["i"]]))

    def loaded(ok):
        if not st.get("busy"):
            return
        timer.stop()
        QTimer.singleShot(settle_ms, lambda: page.runJavaScript(FLUXIO_JS_METRICS, lambda res: collect(ok, res)))

    def timeout():
        page.triggerAction(QWebEnginePage.WebAction.Stop)
        st["messages"].append(("Greška", f"Stranica nije učitana za {timeout_ms // 1000} s (timeout)", 0, ""))
        collect(False, None)

    def collect(ok, res):
        if not st.get("busy"):
            return
        st["busy"] = False
        url = st["urls"][st["i"]]
        try:
            data = json.loads(res) if res else {}
        except (TypeError, ValueError):
            data = {}
        data["ok"] = bool(ok)
        data["wall"] = int((time.time() - st["t0"]) * 1000)
        rows = [{"URL": url, "Nivo": lvl, "Poruka": msg, "Izvor": src, "Linija": line} for lvl, msg, line, src in st["messages"]]
        rows += [{"URL": url, "Nivo": "Greška", "Poruka": f"Resurs nije učitan (HTTP {code})", "Izvor": name, "Linija": ""}
                 for name, code in data.get("failed", [])]
        if not ok:
            rows.append({"URL": url, "Nivo": "Greška", "Poruka": "Stranica nije uspešno učitana u pregledaču", "Izvor": url, "Linija": ""})
        on_item(url, rows, data)
        on_progress(st["i"] + 1, len(st["urls"]), url)
        QTimer.singleShot(0, nxt)

    def finish(result):
        timer.stop()
        cb = st.get("done_cb")
        page.deleteLater()
        profile.deleteLater()
        st.clear()
        if cb:
            cb(result)

    page.loadFinished.connect(loaded)
    timer.timeout.connect(timeout)
    nxt()


def fluxio_js_stop():
    if fluxio_js_state:
        fluxio_js_state["stop"] = True


def fluxio_js_running():
    return bool(fluxio_js_state)
