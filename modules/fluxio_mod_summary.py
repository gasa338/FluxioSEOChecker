"""
fluxIO modul: Zbirni pregled
Kumulativni pregledi za ceo sajt: problemi (zbir), sve jedinstvene slike, svi asseti, vreme odziva,
svi linkovi i JavaScript konzola (renderovanje u Chromium-u). Izgled: ui/modules/summary.ui
"""
from PyQt6.QtWidgets import QMessageBox

import fluxio_core as fc
from fluxio_render_js import FLUXIO_HAS_WEBENGINE, fluxio_js_render, fluxio_js_running
from fluxio_shared import fluxio_license, fluxio_pages, fluxio_status, fluxio_table_bind, fluxio_table_refresh, fluxio_th, fx
from fluxio_summary import FLUXIO_SUM_COLUMNS, FLUXIO_SUM_TABS, fluxio_speed_stats, fluxio_summary

KEY = "summary"
TITLE = "Zbirni pregled"
AREA = "right"


def fluxio_site_pages():
    pages = fluxio_pages()
    if fx["selected"]:
        dom = fc.fluxio_base(fx["selected"])
        pages = [p for p in pages if fc.fluxio_base(p["url"]) == dom]
    return pages


def fluxio_setup(w):
    for key, _ in FLUXIO_SUM_TABS:
        fluxio_table_bind(getattr(w, f"tbl_{key}"), FLUXIO_SUM_COLUMNS[key],
                          lambda k=key: fluxio_summary(k, fluxio_site_pages(), fx["robots"], fx["vitals"]),
                          getattr(w, f"txtFilter_{key}"), getattr(w, f"chkIssues_{key}"), getattr(w, f"btnCsv_{key}"),
                          getattr(w, f"lblCount_{key}"), getattr(w, f"chkWrap_{key}"), f"zbirno-{key}")
    w.tabsSummary.currentChanged.connect(lambda _: fluxio_render(w))
    w.btnJsRender.clicked.connect(lambda: fluxio_run_js(w))
    if not FLUXIO_HAS_WEBENGINE:
        w.lblJsInfo.setText("Za JS konzolu instalirajte Chromium komponentu:  pip install PyQt6-WebEngine  (pa ponovo pokrenite aplikaciju).")


def fluxio_render(w):
    key = FLUXIO_SUM_TABS[w.tabsSummary.currentIndex()][0]
    fluxio_table_refresh(getattr(w, f"tbl_{key}"))
    if key == "speed":
        s = fluxio_speed_stats(fluxio_site_pages())
        w.lblSpeedStats.setText(fluxio_th(
            "Nema podataka." if not s else
            f"Stranica: <b>{s['n']}</b> · TTFB prosek <b>{s['ttfb_avg']} ms</b> (p90 {s['ttfb_p90']} ms) · "
            f"Ukupno: min <b>{s['min']}</b> · prosek <b>{s['avg']}</b> · medijana <b>{s['median']}</b> · "
            f"p90 <b>{s['p90']}</b> · max <b>{s['max']} ms</b> · sporih (&gt;1,5 s): <b style='color:#e0464c'>{s['slow']}</b>"))
    if key == "console":
        rendered = sum(1 for p in fluxio_site_pages() if p.get("render"))
        if FLUXIO_HAS_WEBENGINE and not fluxio_js_running():
            w.lblJsInfo.setText(f"Renderovano stranica: {rendered} / {len(fluxio_site_pages())}. "
                                "Stranice se otvaraju u Chromium-u i beleže se greške i upozorenja iz konzole i neučitani resursi.")


def fluxio_run_js(w):
    if not FLUXIO_HAS_WEBENGINE:
        QMessageBox.information(fx["win"], "JS konzola", "Instalirajte:  pip install PyQt6-WebEngine")
        return
    if fluxio_js_running():
        return
    targets = [fx["selected"]] if fx["selected"] in fx["pages"] else [p["url"] for p in fluxio_site_pages()
                                                                         if p.get("meta") and p["meta"][0].get("Status") == 200]
    if not targets:
        QMessageBox.information(fx["win"], "JS konzola", "Nema stranica za renderovanje — prvo pokrenite analizu.")
        return
    cap = fluxio_license()["limits"]["js_pages"]
    if cap and len(targets) > cap:
        targets = targets[:cap]
        fluxio_status(f"Vaša verzija renderuje do {cap} stranica po pokretanju (Pro: bez ograničenja).")
    if len(targets) > 30 and QMessageBox.question(
            fx["win"], "JS konzola", f"Renderovati {len(targets)} stranica? Traje oko 2–5 s po stranici.") != QMessageBox.StandardButton.Yes:
        return
    sb = fx["savebar"]
    sb.progressBar.setMaximum(len(targets))
    sb.progressBar.setValue(0)
    w.btnJsRender.setEnabled(False)

    def item(url, rows, data):
        page = fx["pages"].get(url)
        if page is not None:
            page["console"] = rows
            page["render"] = data

    def progress(i, n, url):
        sb.progressBar.setValue(i)
        fluxio_status(f"JS render {i} / {n} — {url}", "busy")

    def done(result):
        w.btnJsRender.setEnabled(True)
        if result.get("error"):
            QMessageBox.warning(fx["win"], "JS konzola", result["error"])
        errors = sum(1 for p in fluxio_pages() for c in p.get("console", []) if c["Nivo"] == "Greška")
        fluxio_status(f"JS render gotov — {result.get('count', 0)} stranica, {errors} grešaka u konzoli.", "done")
        from fluxio_shared import fluxio_refresh
        fluxio_refresh()

    fluxio_js_render(targets, item, progress, done)
