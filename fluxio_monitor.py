"""
fluxIO systems — praćenje vremena odziva (response time) i dostupnosti stranica.
Istorija se čuva u SQLite bazi (AppData/fluxIO systems/TechnicalSEOChecker/fluxio_monitor.sqlite). Bez GUI-ja.
"""
import os
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor

import requests

import fluxio_core as fc

FLUXIO_MON_DB = ""


def fluxio_mon_init(folder):
    global FLUXIO_MON_DB
    os.makedirs(folder, exist_ok=True)
    FLUXIO_MON_DB = os.path.join(folder, "fluxio_monitor.sqlite")
    with sqlite3.connect(FLUXIO_MON_DB) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS checks (
            ts REAL, url TEXT, status INTEGER, ttfb_ms INTEGER, total_ms INTEGER, kb REAL, error TEXT)""")
        db.execute("CREATE INDEX IF NOT EXISTS idx_checks ON checks(url, ts)")
    return FLUXIO_MON_DB


def fluxio_mon_check(session, url):
    t0 = time.time()
    row = {"ts": t0, "url": url, "status": 0, "ttfb_ms": None, "total_ms": None, "kb": None, "error": ""}
    try:
        r = session.get(url, timeout=30, allow_redirects=True, headers={"Cache-Control": "no-cache"})
        row["status"] = r.status_code
        row["ttfb_ms"] = int(r.elapsed.total_seconds() * 1000)
        row["total_ms"] = int((time.time() - t0) * 1000)
        row["kb"] = round(len(r.content) / 1024, 1)
    except requests.RequestException as e:
        row["error"] = e.__class__.__name__
        row["total_ms"] = int((time.time() - t0) * 1000)
    return row


def fluxio_mon_run(urls, user_agent=None):
    """Proverava sve URL-ove paralelno i upisuje rezultate u bazu. Vraća listu redova."""
    session = fc.fluxio_session(user_agent)
    with ThreadPoolExecutor(max_workers=8) as ex:
        rows = list(ex.map(lambda u: fluxio_mon_check(session, u), urls))
    with sqlite3.connect(FLUXIO_MON_DB) as db:
        db.executemany("INSERT INTO checks VALUES (:ts, :url, :status, :ttfb_ms, :total_ms, :kb, :error)", rows)
    return rows


def fluxio_mon_history(url, hours):
    since = time.time() - hours * 3600
    with sqlite3.connect(FLUXIO_MON_DB) as db:
        return db.execute("SELECT ts, status, ttfb_ms, total_ms, error FROM checks WHERE url=? AND ts>=? ORDER BY ts",
                          (url, since)).fetchall()


def fluxio_mon_stats(urls, hours):
    """Po URL-u: broj provera, dostupnost %, prosek/p90/max odziva, broj grešaka, poslednja provera."""
    since = time.time() - hours * 3600
    out = {}
    with sqlite3.connect(FLUXIO_MON_DB) as db:
        for u in urls:
            rows = db.execute("SELECT ts, status, ttfb_ms, total_ms, error FROM checks WHERE url=? AND ts>=? ORDER BY ts",
                              (u, since)).fetchall()
            if not rows:
                continue
            ok = [r for r in rows if r[1] and r[1] < 400]
            times = sorted(r[3] for r in ok if r[3] is not None)
            ttfb = [r[2] for r in ok if r[2] is not None]
            last = rows[-1]
            out[u] = {"checks": len(rows), "uptime": round(100 * len(ok) / len(rows), 1),
                      "avg": round(sum(times) / len(times)) if times else None,
                      "p90": times[min(len(times) - 1, int(0.9 * (len(times) - 1)))] if times else None,
                      "max": times[-1] if times else None,
                      "ttfb_avg": round(sum(ttfb) / len(ttfb)) if ttfb else None,
                      "errors": len(rows) - len(ok), "last": last}
    return out


def fluxio_mon_export(path, urls, hours):
    import csv
    since = time.time() - hours * 3600
    with sqlite3.connect(FLUXIO_MON_DB) as db, open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Vreme", "URL", "Status", "TTFB (ms)", "Ukupno (ms)", "KB", "Greška"])
        q = "SELECT ts, url, status, ttfb_ms, total_ms, kb, error FROM checks WHERE ts>=?"
        args = [since]
        if urls:
            q += " AND url IN (%s)" % ",".join("?" * len(urls))
            args += list(urls)
        for ts, u, st, tt, tot, kb, err in db.execute(q + " ORDER BY ts", args):
            w.writerow([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts)), u, st, tt, tot, kb, err])


def fluxio_mon_clear(urls=None):
    with sqlite3.connect(FLUXIO_MON_DB) as db:
        if urls:
            db.execute("DELETE FROM checks WHERE url IN (%s)" % ",".join("?" * len(urls)), list(urls))
        else:
            db.execute("DELETE FROM checks")
