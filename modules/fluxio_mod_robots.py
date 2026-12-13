"""
fluxIO modul: Robots.txt
Status robots.txt po domenu, Googlebot i AI botovi, blokirani resursi + školski primer šta popraviti.
Izgled: ui/modules/robots.ui
"""
import html

import fluxio_core as fc
from fluxio_shared import fluxio_pages, fluxio_table_render, fluxio_table_setup, fluxio_th, fx

KEY = "robots"
TITLE = "Robots.txt"
AREA = "right"


def fluxio_setup(w):
    fluxio_table_setup(w, KEY)
    w.splitRobots.setSizes([240, 440])
    w.splitRobotsText.setSizes([720, 420])


def fluxio_render(w):
    fluxio_table_render(w, KEY)
    url = fx["selected"]
    domains = [fc.fluxio_base(url)] if url else list(fx["robots"].keys())
    parts, raws = [], []
    for dom in domains:
        rinfo = fx["robots"].get(dom)
        if not rinfo:
            continue
        rows = [p["robots"][0] for p in fluxio_pages() if p.get("robots") and p["robots"][0].get("Domen") == dom]
        tips, example = fc.fluxio_robots_advice(rinfo, rows)
        parts.append(f"<h2 style='color:#12151a;margin:0 0 4px'>{html.escape(dom)}</h2>"
                     f"<p style='color:#677080;margin:0 0 14px'>{html.escape(fc.fluxio_robots_status_text(rinfo))} · "
                     f"{len(rows)} analiziranih stranica</p>")
        for i, (title, why, how, ex) in enumerate(tips, 1):
            parts.append(
                f"<h3 style='color:#12151a;margin:14px 0 4px'><span style='color:#ff6a3d'>{i}.</span> {html.escape(title)}</h3>"
                f"<p style='margin:2px 0'><b>Zašto je bitno:</b> {html.escape(why)}</p>"
                f"<p style='margin:2px 0'><b>Kako popraviti:</b> {html.escape(how)}</p>"
                + (f"<pre style='background:#f3f1ec;padding:8px;font-family:Consolas,monospace;font-size:12px'>{html.escape(ex)}</pre>" if ex else ""))
        parts.append("<h3 style='color:#12151a;margin:18px 0 4px'>Primer ispravljenog robots.txt</h3>"
                     f"<pre style='background:#12151a;color:#e4e7ec;padding:10px;font-family:Consolas,monospace;font-size:12px'>{html.escape(example)}</pre><hr>")
        raws.append(f"# {rinfo['url']}  →  {rinfo['status']}\n{rinfo['text'] or '(prazno / ne postoji)'}")
    w.txtRobotsFix.setHtml(fluxio_th("".join(parts) or "<p style='color:#677080'>Pokrenite analizu da biste videli preporuke za robots.txt.</p>"))
    w.txtRobotsRaw.setPlainText("\n\n".join(raws))
