"""
fluxIO systems — upravljanje analizom i projektom: start/stop, prijem rezultata, novi/otvori/sačuvaj projekat, Excel izvoz.
"""
import datetime
import gzip
import json
import os
from urllib.parse import urlparse

from PyQt6.QtWidgets import QFileDialog, QMessageBox

import fluxio_core as fc
from fluxio_config import FLUXIO_VERSION
from fluxio_export import fluxio_export_excel
import fluxio_report as fr
from fluxio_project import fluxio_project_merge, fluxio_project_new
from fluxio_shared import (FluxioWorker, fluxio_license, fluxio_pages, fluxio_recent, fluxio_recent_add, fluxio_refresh,
                           fluxio_rows, fluxio_schedule_refresh, fluxio_status, fluxio_upsell, fx)


def fluxio_busy(busy):
    sb = fx["savebar"]
    sb.btnAnalyze.setEnabled(not busy)
    sb.btnStop.setEnabled(busy)
    win = fx["win"]
    win.actStart.setEnabled(not busy)
    win.actStop.setEnabled(busy)
    st = fx.get("startbar")                     # traka „Pokreni analizu“ (Analiza sajta)
    if st:
        st["go"].setEnabled(not busy)
        st["stop"].setEnabled(busy)
        if st.get("again"):
            st["again"].setEnabled(not busy)
    inp = fx["modules"].get("input")
    if inp:
        inp["w"].btnLoadFile.setEnabled(not busy)
    sm = fx["modules"].get("sitemap")
    if sm:
        sm["w"].btnSitemap.setEnabled(not busy)
    fluxio_status(sb.lblStatus.text(), "busy" if busy else "done")


def fluxio_run(job, done, on_item=None, on_progress=None, key="worker"):
    worker = FluxioWorker(job)
    worker.fluxio_log.connect(lambda m: fluxio_status(m))
    worker.fluxio_done.connect(done)
    if on_item:
        worker.fluxio_item.connect(on_item)
    if on_progress:
        worker.fluxio_progress.connect(on_progress)
    fx[key] = worker
    fluxio_busy(True)
    worker.start()
    return worker


def fluxio_input_urls():
    inp = fx["modules"]["input"]["w"]
    return fc.fluxio_normalize_input(inp.txtUrls.toPlainText().splitlines())


def fluxio_clear_results():
    fx["pages"].clear()
    fx["order"].clear()
    fx["robots"].clear()
    fx["site"].clear()
    fx["vitals"].clear()
    fx["selected"] = None
    urls = fx["modules"].get("urls")
    if urls:
        urls["mod"].fluxio_reset(urls["w"])


def fluxio_start():
    urls = fluxio_input_urls()
    if not urls:
        QMessageBox.information(fx["win"], "Nema URL-ova",
                                "Unesite bar jedan URL, učitajte fajl ili pronađite sitemap (modul Ulaz).")
        return
    sb = fx["savebar"]
    threads = sb.spinThreads.value()
    inp = fx["modules"]["input"]["w"]
    ua = fc.FLUXIO_USER_AGENTS.get(inp.cmbUserAgent.currentText())
    lic = fluxio_license()
    project = fx["project"]
    project["scope"]["threads"] = threads
    project["scope"]["user_agent"] = inp.cmbUserAgent.currentText()
    if not project.get("site") and urls:
        project["site"] = fc.fluxio_base(urls[0])
    fx["settings"].setValue("threads", threads)
    fx["settings"].setValue("user_agent", inp.cmbUserAgent.currentText())
    fluxio_clear_results()
    sb.progressBar.setValue(0)

    def job(worker):
        return fc.fluxio_crawl(urls, threads, worker.fluxio_item.emit, worker.fluxio_progress.emit,
                               lambda: worker.stop, worker.fluxio_log.emit, ua, lic["limits"]["urls"], project)

    from dialogs.fluxio_dlg_progress import fluxio_progress_begin, fluxio_progress_dialog
    fx["server_alert"] = None
    fluxio_progress_begin(urls, threads, int(project["scope"].get("delay_ms", 0) or 0))
    worker = fluxio_run(job, fluxio_on_done, fluxio_on_item, fluxio_on_progress)
    worker.fluxio_log.connect(fluxio_progress_dialog().fluxio_log)


def fluxio_on_item(obj):
    from dialogs.fluxio_dlg_progress import fluxio_progress_dialog
    dlg = fluxio_progress_dialog(create=False)
    if obj.get("kind") == "robots":
        fx["robots"].update(obj["data"])
        fx["skipped"] = obj.get("skipped", [])
        fx["savebar"].progressBar.setMaximum(max(1, len(obj["urls"])))
        if dlg:
            dlg.fluxio_set_total(len(obj["urls"]))
        return
    if obj.get("kind") == "site":
        fx["site"].update(obj["data"])
        return
    if obj.get("kind") == "server_load":                    # ponašanje servera tokom analize → nalazi i izveštaji
        for base, ld in obj["data"].items():
            fx["site"].setdefault(base, {"base": base})["load"] = ld
        return
    url = obj["url"]
    if dlg:
        dlg.fluxio_page(obj)
    fx["pages"][url] = obj
    fx["order"].append(url)
    urls = fx["modules"].get("urls")
    if urls:
        urls["mod"].fluxio_add_page(urls["w"], obj)
    fluxio_schedule_refresh()


def fluxio_on_progress(i, n, url):
    sb = fx["savebar"]
    sb.progressBar.setMaximum(n)
    sb.progressBar.setValue(i)
    from dialogs.fluxio_dlg_progress import fluxio_progress_dialog, fluxio_server_prefix
    dlg = fluxio_progress_dialog(create=False)
    if dlg:
        dlg.fluxio_progress(i, n)
    fluxio_status(f"{fluxio_server_prefix()}Analizirano {i} / {n} — {url}")


def fluxio_on_done(result):
    fluxio_busy(False)
    if result.get("error"):
        QMessageBox.warning(fx["win"], "Greška", result["error"])
    fc.fluxio_postprocess(fluxio_pages())
    stopped = (fx["worker"].stop if fx["worker"] else False) or bool(result.get("blocked"))
    sb = fx["savebar"]
    sb.progressBar.setValue(sb.progressBar.maximum())
    from dialogs.fluxio_dlg_progress import fluxio_header_alert, fluxio_progress_dialog
    dlg = fluxio_progress_dialog(create=False)
    if dlg:
        dlg.fluxio_end(result, stopped)
    fluxio_header_alert(None)
    fluxio_status(f"{'Zaustavljeno' if stopped else 'Gotovo'} — analizirano {len(fx['order'])} URL-ova."
                  + fluxio_overload_notice(result), "done")
    urls = fx["modules"].get("urls")
    if urls:
        urls["mod"].fluxio_rebuild(urls["w"])
    if len(fx["order"]) == 1:
        from fluxio_shared import fluxio_select_url
        fluxio_select_url(fx["order"][0])
    fluxio_refresh()


def fluxio_overload_notice(result):
    """Dodatak statusu na kraju analize kad je server javljao preopterećenje (detalji: prozor napretka)."""
    over, blocked = result.get("overload") or {}, result.get("blocked") or []
    if not over:
        return ""
    if blocked:
        from dialogs.fluxio_dlg_progress import fluxio_progress_show
        fluxio_progress_show()
        return " ⚠ Server je preopterećen — analiza je zaustavljena (klik za detalje)."
    n = sum(over.values())
    return f" ⚠ Server je {n}× javio opterećenje — analiza je bila usporena (klik za detalje)."


def fluxio_stop():
    from fluxio_render_js import fluxio_js_stop
    fluxio_js_stop()
    for key in ("worker", "vworker"):
        if fx[key] and fx[key].isRunning():
            fx[key].stop = True
    fluxio_status("Zaustavljam… (završavaju se stranice koje su već u obradi)")


# ---------------------------------------------------------------------------
# Projekat (.fxseo = gzip JSON)
# ---------------------------------------------------------------------------

def fluxio_title():
    name = fx["project"].get("name") or (os.path.basename(fx["project_path"]) if fx["project_path"] else "Novi projekat")
    fx["win"].setWindowTitle(f"{name} — fluxIO systems Technical SEO Checker")


def fluxio_new_project():
    if fx["order"] and QMessageBox.question(fx["win"], "Novi projekat",
                                            "Obrisati trenutne rezultate i početi novi projekat?") != QMessageBox.StandardButton.Yes:
        return
    fluxio_clear_results()
    fx["modules"]["input"]["w"].txtUrls.clear()
    fx["project_path"] = ""
    fluxio_set_project(fluxio_project_new())
    from dialogs.fluxio_dlg_project import fluxio_dlg_project
    fluxio_dlg_project(fx["win"], "Novi projekat")
    fluxio_apply_project_ui()
    fluxio_title()
    fluxio_refresh()
    fluxio_status("Novi projekat — unesite URL-ove ili pronađite sitemap, pa pokrenite analizu.", "done")


def fluxio_set_project(project):
    fx["project"] = project
    fr.fluxio_set_project(project)
    fr.fluxio_set_site(fx["site"])            # izveštaji čitaju i ponašanje servera tokom analize (fx["site"][domen]["load"])
    if fx.get("startbar"):
        from fluxio_startbar import fluxio_startbar_sync
        fluxio_startbar_sync()


def fluxio_apply_project_ui():
    """Prenosi podešavanja projekta u kontrole (User-Agent, niti, sitemap domen)."""
    p = fx["project"]
    inp = fx["modules"]["input"]["w"]
    inp.cmbUserAgent.setCurrentText(p["scope"].get("user_agent", "Chrome (desktop)"))
    fx["savebar"].spinThreads.setValue(int(p["scope"].get("threads", 4)))
    if p.get("site") and fx["modules"].get("sitemap"):
        fx["modules"]["sitemap"]["w"].txtDomain.setText(p["site"])


def fluxio_save_project(save_as=False):
    path = fx["project_path"]
    if save_as or not path:
        host = urlparse(fx["order"][0]).netloc.replace("www.", "") if fx["order"] else (urlparse(fx["project"].get("site", "")).netloc or "projekat")
        name = (fx["project"].get("name") or host).replace("/", "-").replace("\\", "-")
        path, _ = QFileDialog.getSaveFileName(fx["win"], "Sačuvaj projekat", f"{name}-{datetime.date.today()}.fxseo",
                                              "fluxIO SEO projekat (*.fxseo)")
        if not path:
            return
        if not path.endswith(".fxseo"):
            path += ".fxseo"
    limit = fluxio_license()["limits"]["projects"]
    known = {r["path"] for r in fluxio_recent()}
    if limit and path not in known and len(known) >= limit:
        fluxio_upsell(f"Više od {limit} projekata")
        return
    data = {"app": "fluxio-seo-checker", "version": FLUXIO_VERSION, "saved": datetime.datetime.now().isoformat(),
            "project": fx["project"],
            "input": fx["modules"]["input"]["w"].txtUrls.toPlainText(), "order": fx["order"],
            "pages": [fx["pages"][u] for u in fx["order"]], "robots": fx["robots"], "vitals": fx["vitals"],
            "site": fx["site"]}
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    fx["project_path"] = path
    fx["settings"].setValue("last_project", path)
    issues = fr.fluxio_site_issues(fluxio_pages(), fx["robots"], fx["vitals"])
    score, _ = fr.fluxio_scores(issues, len(fx["order"]))
    fluxio_recent_add(path, fx["project"], score)
    fluxio_title()
    fluxio_refresh(["home"])
    fluxio_status(f"Projekat sačuvan: {path}", "done")


def fluxio_open_project(path=None):
    if not path:
        path, _ = QFileDialog.getOpenFileName(fx["win"], "Otvori projekat", "", "fluxIO SEO projekat (*.fxseo)")
        if not path:
            return
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        QMessageBox.warning(fx["win"], "Otvori projekat", f"Fajl nije moguće pročitati:\n{e}")
        return
    fluxio_clear_results()
    fluxio_set_project(fluxio_project_merge(data.get("project")))
    fluxio_apply_project_ui()
    fx["modules"]["input"]["w"].txtUrls.setPlainText(data.get("input", ""))
    for p in data.get("pages", []):
        fx["pages"][p["url"]] = p
        fx["order"].append(p["url"])
    fx["robots"].update(data.get("robots", {}))
    fx["site"].update(data.get("site", {}))
    fx["vitals"].extend(data.get("vitals", []))
    urls = fx["modules"]["urls"]
    urls["mod"].fluxio_rebuild(urls["w"])
    fx["project_path"] = path
    issues = fr.fluxio_site_issues(fluxio_pages(), fx["robots"], fx["vitals"])
    fluxio_recent_add(path, fx["project"], fr.fluxio_scores(issues, len(fx["order"]))[0])
    fluxio_title()
    fluxio_refresh()
    fluxio_status(f"Otvoren projekat: {os.path.basename(path)} ({len(fx['order'])} stranica, sačuvan {data.get('saved', '')[:16]})", "done")


# ---------------------------------------------------------------------------
# Excel
# ---------------------------------------------------------------------------

def fluxio_export_excel_all():
    win = fx["win"]
    if not fx["order"] and not fx["vitals"]:
        QMessageBox.information(win, "Izvoz", "Nema rezultata za izvoz — prvo pokrenite analizu.")
        return
    host = urlparse(fx["order"][0]).netloc.replace("www.", "") if fx["order"] else "seo"
    path, _ = QFileDialog.getSaveFileName(win, "Izvezi u Excel", f"fluxio-seo-{host}.xlsx", "Excel (*.xlsx)")
    if not path:
        return
    if not path.lower().endswith(".xlsx"):
        path += ".xlsx"
    sheets = [(title, fc.FLUXIO_COLUMNS[key], fluxio_rows(key, url=None)) for key, title in fc.FLUXIO_SHEETS]
    advice = []
    for dom, rinfo in fx["robots"].items():
        rows = [p["robots"][0] for p in fluxio_pages() if p.get("robots") and p["robots"][0].get("Domen") == dom]
        tips, example = fc.fluxio_robots_advice(rinfo, rows)
        for i, (t, why, how, ex) in enumerate(tips, 1):
            advice.append({"Domen": dom, "#": i, "Problem": t, "Zašto je bitno": why, "Kako popraviti": how, "Primer": ex})
        advice.append({"Domen": dom, "#": "", "Problem": "Primer ispravljenog robots.txt", "Primer": example})
    from fluxio_summary import FLUXIO_SUM_COLUMNS, FLUXIO_SUM_TABS, fluxio_summary
    for key, title in FLUXIO_SUM_TABS:
        rows = fluxio_summary(key, fluxio_pages(), fx["robots"], fx["vitals"])
        if rows:
            sheets.append((f"Zbirno - {title}"[:31], FLUXIO_SUM_COLUMNS[key], rows))
    sheets.append(("Robots preporuke", ["Domen", "#", "Problem", "Zašto je bitno", "Kako popraviti", "Primer"], advice))
    if fluxio_pages():                                   # kvalitet izrade: sve provere sa nalazom, preporukom i standardom
        import fluxio_quality as fq
        q = fq.fluxio_quality(fluxio_pages(), fx["site"], fx["vitals"], fx["robots"])
        qrows = [dict(r, **{"Zašto je bitno": c["why"], "Preporuka": c["fix"], "Primeri": "\n".join(c["examples"][:10])})
                 for r, c in zip(fq.fluxio_quality_rows(q), q["checks"])]
        sheets.append(("Kvalitet izrade", fq.FLUXIO_Q_COLUMNS + ["Zašto je bitno", "Preporuka", "Primeri"], qrows))
        from fluxio_design import FLUXIO_DESIGN_COLUMNS, fluxio_design_rows
        sheets.append(("Dizajn i kod", FLUXIO_DESIGN_COLUMNS, fluxio_design_rows(fluxio_pages())))
    try:
        fluxio_export_excel(path, sheets)
    except PermissionError:
        QMessageBox.warning(win, "Izvoz", "Fajl je verovatno otvoren u Excel-u. Zatvorite ga i pokušajte ponovo.")
        return
    fluxio_status(f"Izvezeno: {path}", "done")
