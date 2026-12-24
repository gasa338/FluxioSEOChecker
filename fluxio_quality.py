"""
fluxIO systems — KVALITET IZRADE SAJTA (tehnička revizija realizacije). Bez GUI-ja.

Ocenjuje kako je sajt tehnički urađen, prema javnim standardima i alatima koje koristi struka:
  • Bezbednost          — OWASP Secure Headers Project, OWASP Top 10 (A02, A05, A06), Mozilla Observatory, RFC 6797, RFC 6265
  • Server i HTTPS      — TLS, HTTP/2 (RFC 9113), preusmerenja, statusni kodovi (RFC 9110), Google Search Central
  • Brzina i performanse — Google Lighthouse, Core Web Vitals (web.dev), HTTP keširanje (RFC 9111)
  • Pristupačnost       — WCAG 2.1 nivo AA (EN 301 549, Evropski akt o pristupačnosti 2025)
  • Kvalitet koda       — W3C / WHATWG HTML Living Standard, Lighthouse Best Practices
  • Mobilni prikaz      — Google mobile-first indeksiranje, Lighthouse, WCAG 1.4.4 / 1.4.10
  • Tehnički SEO        — postojeća SEO ocena aplikacije (fluxio_report)

Sirove mere skuplja fluxio_core (p["quality"] po stranici, fx["site"] po domenu; redovi asseta sadrže keš i kompresiju).
Svaka provera: ID (stabilan), oblast, naslov, težina (Kritično / Upozorenje / Info), standard, zašto, preporuka, funkcija.
Rezultat provere: pass / warn / fail / na  +  udeo uspeha 0–1  +  zahvaćene stranice i primeri.
"""
import datetime
import time
from urllib.parse import urlparse

import fluxio_report as fr
from fluxio_config import FLUXIO_COMPANY

# (id, naziv, težina u ukupnoj oceni)
FLUXIO_Q_CATEGORIES = [
    ("security", "Bezbednost", 18),
    ("server", "Server i HTTPS", 14),
    ("performance", "Brzina i performanse", 18),
    ("a11y", "Pristupačnost (WCAG 2.1)", 16),
    ("code", "Kvalitet koda i standardi", 12),
    ("mobile", "Mobilni prikaz", 10),
    ("design", "Dizajn i kod", 10),
    ("seo", "Tehnički SEO", 12),
]
FLUXIO_Q_CAT_NAME = {k: n for k, n, _ in FLUXIO_Q_CATEGORIES}
FLUXIO_Q_SEV_WEIGHT = {"Kritično": 10, "Upozorenje": 5, "Info": 2}
FLUXIO_Q_STATUS = {"pass": "Prošlo", "warn": "Delimično", "fail": "Nije prošlo", "na": "Nije primenljivo"}
FLUXIO_Q_STATUS_LEVEL = {"pass": "success", "warn": "warning", "fail": "error", "na": None}
FLUXIO_Q_COLUMNS = ["Rezultat", "Oblast", "Provera", "Težina", "Nalaz", "Stranica", "Uspeh %", "Standard"]

DAY = 86400


# ---------------------------------------------------------------------------
# Pomoćne funkcije za proveru
# ---------------------------------------------------------------------------

class FluxioQCtx:
    def __init__(self, pages, site, vitals):
        self.all = pages
        self.pages = [p for p in pages if p.get("quality")]          # HTML stranice sa merama
        self.site = site or {}
        self.vitals = vitals or []
        bases = {fr.fc.fluxio_base(p["url"]) for p in pages}
        self.probes = [v for k, v in self.site.items() if k in bases] or list(self.site.values())


def fluxio_r(status, value="", urls=None, score=None, examples=None):
    if score is None:
        score = {"pass": 1.0, "warn": 0.5, "fail": 0.0, "na": None}[status]
    return {"status": status, "value": value, "urls": list(urls or []), "score": score, "examples": list(examples or [])}


def fluxio_per_page(ctx, test, unit="stranica"):
    """test(page, q) → None (u redu) | ('warn' | 'fail', napomena). Udeo uspeha = 1 − (fail + ½·warn) / n."""
    if not ctx.pages:
        return fluxio_r("na", "Nema HTML stranica sa merama — pokrenite analizu ponovo.")
    warn, fail, urls, ex = 0, 0, [], []
    for p in ctx.pages:
        res = test(p, p["quality"])
        if not res:
            continue
        level, note = res
        if level == "fail":
            fail += 1
        else:
            warn += 1
        urls.append(p["url"])
        if note and len(ex) < 6:
            ex.append(f"{p['url']} — {note}")
    n = len(ctx.pages)
    if not urls:
        return fluxio_r("pass", f"U redu na svih {n} {unit}", score=1.0)
    score = max(0.0, 1 - (fail + 0.5 * warn) / n)
    status = "fail" if fail else "warn"
    return fluxio_r(status, f"{len(urls)} od {n} {unit}", urls, score, ex)


def fluxio_site_check(ctx, test):
    """test(probe) → None | ('warn'|'fail', napomena) | ('na', napomena) — za svaki domen."""
    if not ctx.probes:
        return fluxio_r("na", "Provera servera nije rađena — pokrenite analizu ponovo.")
    worst, notes, ok_notes, scores = "pass", [], [], []
    order = {"pass": 0, "na": 0, "warn": 1, "fail": 2}
    for pr in ctx.probes:
        res = test(pr)
        if res is None:
            scores.append(1.0)
            continue
        level, note = res
        if level == "pass":
            scores.append(1.0)
            ok_notes.append(f"{pr['host']}: {note}")
            continue
        if level == "na":
            notes.append(f"{pr['host']}: {note}")
            continue
        scores.append(0.5 if level == "warn" else 0.0)
        notes.append(f"{pr['host']}: {note}")
        if order[level] > order[worst]:
            worst = level
    if not scores:
        return fluxio_r("na", "; ".join(notes))
    score = sum(scores) / len(scores)
    return fluxio_r(worst, "; ".join(notes) if worst != "pass" else ("; ".join(ok_notes) or "U redu"),
                    [pr["base"] for pr in ctx.probes] if worst != "pass" else [], score)


def fluxio_assets(ctx, pred):
    """Jedinstveni asseti (po URL-u) koji zadovoljavaju pred(row)."""
    seen = {}
    for p in ctx.pages:
        for a in p.get("assets", []):
            if a.get("Asset") and a["Asset"] not in seen and pred(a):
                seen[a["Asset"]] = (a, p["url"])
    return seen


def fluxio_meta(p):
    return p["meta"][0] if p.get("meta") else {}


def fluxio_secs(sec):
    return f"{sec // DAY} dana" if sec >= DAY else f"{sec // 3600} h" if sec >= 3600 else f"{sec} s"


# ---------------------------------------------------------------------------
# Provere — Bezbednost
# ---------------------------------------------------------------------------

def q_https(ctx):
    return fluxio_per_page(ctx, lambda p, q: None if q.get("https") else ("fail", "stranica se učitava preko http://"))


def q_mixed(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("fail", f"{q['mixed']}× http resurs, npr. {q['mixed_ex'][0]}") if q.get("mixed") else None)


def q_hsts(ctx):
    def t(p, q):
        if not q.get("https"):
            return None
        v = q.get("hsts", "").lower()
        if not v:
            return ("fail", "nema Strict-Transport-Security")
        import re
        m = re.search(r"max-age\s*=\s*(\d+)", v)
        age = int(m.group(1)) if m else 0
        if age < 15552000:
            return ("warn", f"max-age={age} (preporuka ≥ 31536000 = 1 godina)")
        return None
    return fluxio_per_page(ctx, t)


def q_csp(ctx):
    def t(p, q):
        if q.get("csp"):
            return None
        return ("warn", "samo Report-Only režim" if q.get("csp_ro") else "nema Content-Security-Policy")
    return fluxio_per_page(ctx, t)


def q_xcto(ctx):
    return fluxio_per_page(ctx, lambda p, q: None if "nosniff" in q.get("xcto", "").lower() else ("warn", "nema X-Content-Type-Options: nosniff"))


def q_clickjack(ctx):
    def t(p, q):
        if q.get("xfo", "").lower() in ("deny", "sameorigin") or "frame-ancestors" in q.get("csp", "").lower():
            return None
        return ("warn", "nema X-Frame-Options ni CSP frame-ancestors")
    return fluxio_per_page(ctx, t)


def q_referrer(ctx):
    return fluxio_per_page(ctx, lambda p, q: None if q.get("referrer") else ("warn", "nema Referrer-Policy"))


def q_permissions(ctx):
    return fluxio_per_page(ctx, lambda p, q: None if q.get("permissions") else ("warn", "nema Permissions-Policy"))


def q_disclosure(ctx):
    import re

    def t(p, q):
        leaks = []
        if re.search(r"\d", q.get("server", "")):
            leaks.append(f"Server: {q['server']}")
        if q.get("powered"):
            leaks.append(f"X-Powered-By: {q['powered']}")
        if re.search(r"\d", q.get("generator", "")):
            leaks.append(f"generator: {q['generator']}")
        return ("warn", "; ".join(leaks)) if leaks else None
    return fluxio_per_page(ctx, t)


def q_cookies(ctx):
    def t(p, q):
        bad = []
        for c in q.get("cookies", []):
            miss = [n for n, ok in (("Secure", c["secure"] or not q.get("https")), ("HttpOnly", c["httponly"]),
                                    ("SameSite", c["samesite"])) if not ok]
            if miss:
                bad.append(f"{c['name']} (nema {', '.join(miss)})")
        return ("warn", "; ".join(bad[:3])) if bad else None
    if not any(p["quality"].get("cookies") for p in ctx.pages):
        return fluxio_r("pass", "Sajt ne postavlja kolačiće pri prvom učitavanju")
    return fluxio_per_page(ctx, t)


def q_libs(ctx):
    def t(p, q):
        old = [v for v in q.get("jquery", []) if fr.fc.fluxio_version_tuple(v) and fr.fc.fluxio_version_tuple(v) < (3, 5, 0)]
        return ("fail", f"jQuery {', '.join(old)} (ranjivosti CVE-2020-11022/11023)") if old else None
    if not any(p["quality"].get("jquery") for p in ctx.pages):
        return fluxio_r("pass", "Nije pronađena zastarela biblioteka jQuery (proverava se verzija iz URL-a skripte)")
    return fluxio_per_page(ctx, t)


def q_securitytxt(ctx):
    return fluxio_site_check(ctx, lambda pr: None if pr.get("security_txt") else ("warn", "nema /.well-known/security.txt"))


def q_blank(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("warn", f"{q['blank_no_noopener']} linkova target=_blank bez rel=noopener")
                           if q.get("blank_no_noopener") else None)


# ---------------------------------------------------------------------------
# Provere — Server i HTTPS
# ---------------------------------------------------------------------------

def q_http_redirect(ctx):
    def t(pr):
        if pr.get("scheme") != "https":
            return ("fail", "sajt ne radi preko HTTPS")
        if pr.get("http_error"):
            return ("na", f"http:// verzija ne odgovara ({pr['http_error']})")
        if not pr.get("http_to_https"):
            return ("fail", f"http:// ne preusmerava na https:// (završava na {pr.get('http_final', '')})")
        first = (pr.get("http_codes") or [0])[0]
        if first in (302, 303, 307):
            return ("warn", f"preusmerenje je privremeno ({first}) — treba 301 ili 308")
        if len(pr.get("http_codes", [])) > 3:
            return ("warn", f"lanac od {len(pr['http_codes']) - 1} preusmerenja")
        return ("pass", f"http → https ({first})")
    return fluxio_site_check(ctx, t)


def q_tls(ctx):
    def t(pr):
        if pr.get("scheme") != "https":
            return ("fail", "nema HTTPS")
        if pr.get("tls_error"):
            return ("fail", pr["tls_error"])
        if "cert_expires" not in pr:
            return ("na", "sertifikat nije proveren")
        days = int((pr["cert_expires"] - time.time()) // DAY)
        ver = pr.get("tls_version", "")
        if days < 0:
            return ("fail", "sertifikat je ISTEKAO")
        if ver in ("TLSv1", "TLSv1.1", "SSLv3"):
            return ("fail", f"zastareo protokol {ver}")
        if days < 14:
            return ("fail", f"sertifikat ističe za {days} dana")
        if days < 30:
            return ("warn", f"sertifikat ističe za {days} dana")
        return ("pass", f"{ver}, sertifikat važi još {days} dana ({pr.get('cert_issuer', '')})")
    return fluxio_site_check(ctx, t)


def q_http2(ctx):
    def t(pr):
        if pr.get("scheme") != "https" or "alpn" not in pr:
            return ("na", "nije provereno (potreban HTTPS)")
        return ("pass", "HTTP/2 podržan") if pr["alpn"] == "h2" else ("warn", "server nudi samo HTTP/1.1")
    return fluxio_site_check(ctx, t)


def q_host_variant(ctx):
    def t(pr):
        if pr.get("alt_error"):
            return ("pass", f"{pr['alt_host']} ne postoji (nema duplikata)")
        if pr.get("alt_final_host") == pr["host"] and pr.get("alt_codes", [0])[0] in (301, 308):
            return ("pass", f"{pr['alt_host']} → {pr['host']} (301)")
        if pr.get("alt_final_host") == pr["host"]:
            return ("warn", f"{pr['alt_host']} preusmerava privremeno ({pr.get('alt_codes', [0])[0]}) — treba 301")
        if pr.get("alt_status") == 200:
            return ("fail", f"isti sajt odgovara i na {pr['alt_host']} bez preusmerenja (duplikat celog sajta)")
        return ("warn", f"{pr['alt_host']} vraća {pr.get('alt_status')}")
    return fluxio_site_check(ctx, t)


def q_404(ctx):
    def t(pr):
        st = pr.get("notfound_status")
        if st is None:
            return ("na", "nije provereno")
        if st in (404, 410):
            return ("pass", f"nepostojeća stranica vraća {st}")
        if st == 200:
            return ("fail", "nepostojeća stranica vraća 200 (soft 404)" +
                    (" — preusmerava na početnu" if pr.get("notfound_final", "").rstrip("/") == pr["base"].rstrip("/") else ""))
        return ("warn", f"nepostojeća stranica vraća {st}")
    return fluxio_site_check(ctx, t)


def q_status(ctx):
    def t(p, q):
        st = fluxio_meta(p).get("Status")
        return ("fail", f"HTTP {st}") if not isinstance(st, int) or st >= 400 else None
    if not ctx.all:
        return fluxio_r("na")
    warn = [p for p in ctx.all if not isinstance(fluxio_meta(p).get("Status"), int) or fluxio_meta(p)["Status"] >= 400]
    n = len(ctx.all)
    if not warn:
        return fluxio_r("pass", f"Sve analizirane stranice ({n}) odgovaraju bez greške")
    return fluxio_r("fail", f"{len(warn)} od {n} URL-ova vraća grešku", [p["url"] for p in warn], 1 - len(warn) / n,
                    [f"{p['url']} — {fluxio_meta(p).get('Status')}" for p in warn[:6]])


def q_redirects(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("warn", f"{q['redirects']} preusmerenja do stranice") if q.get("redirects", 0) > 1 else None)


def q_ttfb(ctx):
    def t(p, q):
        ms = q.get("ttfb_ms") or 0
        return ("fail", f"TTFB {ms} ms") if ms > 1800 else ("warn", f"TTFB {ms} ms") if ms > 800 else None
    return fluxio_per_page(ctx, t)


def q_server_load(ctx):
    def t(pr):
        ld = pr.get("load")
        if not ld:
            return ("na", "nije mereno (ponovite analizu)")
        text = fr.fc.fluxio_server_load_text(ld)
        if ld.get("blocked") or ld.get("overloads", 0) >= 5:
            return ("fail", text)
        if ld.get("overloads") or ld.get("slow"):
            return ("warn", text)
        return ("pass", text)
    return fluxio_site_check(ctx, t)


def q_compress_html(ctx):
    return fluxio_per_page(ctx, lambda p, q: None if q.get("enc") else ("fail", "HTML se šalje bez gzip/Brotli kompresije"))


def q_brotli(ctx):
    def t(pr):
        enc = pr.get("home_encoding")
        if enc is None:
            return ("na", "nije provereno")
        return ("pass", "Brotli (br)") if "br" in enc else ("warn", f"koristi {enc or 'bez kompresije'} umesto Brotli")
    return fluxio_site_check(ctx, t)


def q_favicon(ctx):
    def t(pr):
        has_link = any(p["quality"].get("icon_link") for p in ctx.pages if fr.fc.fluxio_base(p["url"]) == pr["base"])
        ok_file = pr.get("favicon_status") == 200 and "html" not in pr.get("favicon_type", "")
        if has_link or ok_file:
            return None
        return ("warn", "nema favicon ikonice (ni <link rel=icon> ni /favicon.ico)")
    return fluxio_site_check(ctx, t)


# ---------------------------------------------------------------------------
# Provere — Brzina i performanse
# ---------------------------------------------------------------------------

def q_vitals(ctx):
    rows = [r for r in ctx.vitals if any(str(r.get(c, "")).startswith(("Dobro", "Potrebno", "Loše"))
                                         for c in ("LCP (field)", "CLS (field)", "INP (field)", "LCP (lab)", "CLS (lab)"))]
    if not rows:
        return fluxio_r("na", "Web Vitals nisu mereni — modul „Web Vitals“ (Google PageSpeed) daje LCP, CLS, INP")
    bad, warn, urls, ex = 0, 0, [], []
    for r in rows:
        cols = ("LCP (field)", "CLS (field)", "INP (field)") if r.get("LCP (field)") else ("LCP (lab)", "CLS (lab)", "TBT (lab)")
        vals = [str(r.get(c, "")) for c in cols]
        if any(v.startswith("Loše") for v in vals):
            bad += 1
        elif any(v.startswith("Potrebno") for v in vals):
            warn += 1
        else:
            continue
        urls.append(r["URL"])
        ex.append(f"{r['URL']} ({r.get('Strategija', '')}) — " + ", ".join(f"{c.split(' ')[0]} {v.split('·')[-1].strip()}" for c, v in zip(cols, vals) if v))
    n = len(rows)
    if not urls:
        return fluxio_r("pass", f"Svih {n} merenja u zelenoj zoni")
    return fluxio_r("fail" if bad else "warn", f"{len(urls)} od {n} merenja ispod praga", urls, 1 - (bad + 0.5 * warn) / n, ex[:6])


def q_weight(ctx):
    lim = fr.fc.FLUXIO_LIMITS.get("heavy_page_kb", 3072)

    def t(p, q):
        kb = fluxio_meta(p).get("Težina stranice (KB)") or 0
        return ("fail", f"{kb:,.0f} KB".replace(",", ".")) if kb > lim * 1.6 else ("warn", f"{kb:,.0f} KB".replace(",", ".")) if kb > lim else None
    return fluxio_per_page(ctx, t)


def q_requests(ctx):
    def t(p, q):
        n = fluxio_meta(p).get("Broj zahteva") or 0
        return ("fail", f"{n} zahteva") if n > 150 else ("warn", f"{n} zahteva") if n > 80 else None
    return fluxio_per_page(ctx, t)


def q_render_blocking(ctx):
    def t(p, q):
        n = sum(1 for a in p.get("assets", []) if a.get("Učitavanje") == "Blokira renderovanje")
        return ("fail", f"{n} resursa blokira prikaz") if n > 6 else ("warn", f"{n} resursa blokira prikaz") if n else None
    return fluxio_per_page(ctx, t)


def q_cache(ctx):
    rows = fluxio_assets(ctx, lambda a: a.get("_static") and a.get("_internal"))
    if not rows:
        return fluxio_r("na", "Nema sopstvenih statičkih fajlova sa podacima o kešu — pokrenite analizu ponovo")
    short = {u: v for u, v in rows.items() if v[0].get("_ttl") is None or v[0]["_ttl"] < 30 * DAY}
    none = sum(1 for a, _ in short.values() if not a.get("_ttl"))
    n = len(rows)
    if not short:
        return fluxio_r("pass", f"Svih {n} statičkih fajlova se kešira ≥ 30 dana")
    ex = [f"{u} — {a.get('Keširanje', '')}" for u, (a, _) in list(short.items())[:6]]
    return fluxio_r("fail" if none > n / 2 else "warn", f"{len(short)} od {n} statičkih fajlova (bez keša: {none})",
                    sorted({pu for _, pu in short.values()}), 1 - len(short) / n, ex)


def q_compress_assets(ctx):
    rows = fluxio_assets(ctx, lambda a: a.get("_static") and a.get("_textual") and a.get("_internal"))
    if not rows:
        return fluxio_r("na", "Nema sopstvenih CSS/JS fajlova sa podacima — pokrenite analizu ponovo")
    bad = {u: v for u, v in rows.items() if not v[0].get("_enc")}
    n = len(rows)
    if not bad:
        return fluxio_r("pass", f"Svih {n} CSS/JS fajlova se šalje kompresovano")
    return fluxio_r("fail" if len(bad) > n / 2 else "warn", f"{len(bad)} od {n} CSS/JS fajlova bez kompresije",
                    sorted({pu for _, pu in bad.values()}), 1 - len(bad) / n, list(bad)[:6])


def q_img_format(ctx):
    def t(p, q):
        n = sum(1 for i in p.get("images", []) if str(i.get("Optimizovan", "")).startswith("Ne"))
        tot = sum(1 for i in p.get("images", []) if i.get("Optimizovan"))
        return ("warn", f"{n} od {tot} slika nije WebP/AVIF") if n else None
    return fluxio_per_page(ctx, t)


def q_img_size(ctx):
    def t(p, q):
        crit = sum(1 for i in p.get("images", []) if str(i.get("Veličina status", "")).startswith("Kritično"))
        warn = sum(1 for i in p.get("images", []) if str(i.get("Veličina status", "")).startswith("Upozorenje"))
        resized = sum(1 for i in p.get("images", []) if "smanjiti" in str(i.get("Napomena", "")))
        if crit:
            return ("fail", f"{crit} preteških slika" + (f", {resized} većih od prikaza" if resized else ""))
        if warn or resized:
            return ("warn", f"{warn} teških slika, {resized} većih od prikaza")
        return None
    return fluxio_per_page(ctx, t)


def q_img_dims(ctx):
    def t(p, q):
        n = sum(1 for i in p.get("images", []) if str(i.get("Width/Height atributi", "")).startswith("Nema"))
        return ("warn", f"{n} slika bez width/height") if n else None
    return fluxio_per_page(ctx, t)


def q_lazy(ctx):
    def t(p, q):
        if q.get("first_img_lazy"):
            return ("warn", "prva (verovatno LCP) slika ima loading=lazy — usporava prikaz")
        if q.get("img_total", 0) > 5 and not q.get("img_lazy"):
            return ("warn", f"{q['img_total']} slika, nijedna sa odloženim učitavanjem")
        return None
    return fluxio_per_page(ctx, t)


def q_fonts(ctx):
    if not any(p["quality"].get("font_faces") for p in ctx.pages):
        return fluxio_r("pass", "Sopstveni web fontovi nisu pronađeni (ili se učitavaju preko servisa)")
    return fluxio_per_page(ctx, lambda p, q: ("warn", f"{q['font_no_display']} od {q['font_faces']} @font-face bez font-display")
                           if q.get("font_no_display") else None)


def q_third_party(ctx):
    def t(p, q):
        n = len(q.get("third_party", []))
        return ("warn", f"{n} spoljnih domena skripti: {', '.join(q['third_party'][:5])}…") if n > 8 else None
    return fluxio_per_page(ctx, t)


def q_minify(ctx):
    bad = {}
    for p in ctx.pages:
        for u in p["quality"].get("css_unminified", []):
            bad.setdefault(u, p["url"])
    if not any("css_files" in p["quality"] for p in ctx.pages):
        return fluxio_r("na", "Nema podataka — pokrenite analizu ponovo")
    if not bad:
        return fluxio_r("pass", "CSS fajlovi su minifikovani")
    return fluxio_r("warn", f"{len(bad)} CSS fajlova nije minifikovano", sorted(set(bad.values())), 0.5, list(bad)[:6])


def q_dom(ctx):
    def t(p, q):
        n, d = q.get("dom_nodes", 0), q.get("dom_depth", 0)
        if n > 1400:
            return ("fail", f"{n} DOM elemenata, dubina {d}")
        if n > 800 or d > 32:
            return ("warn", f"{n} DOM elemenata, dubina {d}")
        return None
    return fluxio_per_page(ctx, t)


# ---------------------------------------------------------------------------
# Provere — Pristupačnost (WCAG 2.1)
# ---------------------------------------------------------------------------

def q_alt(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("fail", f"{q['img_no_alt']} od {q['img_total']} <img> bez alt, npr. {(q.get('img_no_alt_ex') or [''])[0]}")
                           if q.get("img_no_alt") else None)


def q_labels(ctx):
    if not any(p["quality"].get("form_fields") for p in ctx.pages):
        return fluxio_r("pass", "Nema formulara na analiziranim stranicama")
    return fluxio_per_page(ctx, lambda p, q: ("fail", f"{q['unlabeled']} polja bez labele: {', '.join(q['unlabeled_ex'][:2])}")
                           if q.get("unlabeled") else None)


def q_buttons(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("fail", f"{q['btn_no_name']} dugmadi bez teksta/aria-label") if q.get("btn_no_name") else None)


def q_links_name(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("warn", f"{q['link_no_name']} linkova bez teksta, npr. {(q.get('link_no_name_ex') or [''])[0]}")
                           if q.get("link_no_name") else None)


def q_lang(ctx):
    def t(p, q):
        lang = q.get("lang", "")
        if not lang:
            return ("fail", "<html> nema lang atribut")
        if not fr.fc.FLUXIO_LANG_RE.match(lang):
            return ("warn", f"neispravan lang=\"{lang}\"")
        return None
    return fluxio_per_page(ctx, t)


def q_page_title(ctx):
    return fluxio_per_page(ctx, lambda p, q: None if fluxio_meta(p).get("Title") else ("fail", "nema <title>"))


def q_zoom(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("fail", f"viewport blokira uvećanje: {q.get('viewport')}") if q.get("zoom_blocked") else None)


def q_iframes(ctx):
    if not any(p["quality"].get("iframes") for p in ctx.pages):
        return fluxio_r("pass", "Nema <iframe> elemenata")
    return fluxio_per_page(ctx, lambda p, q: ("warn", f"{q['iframe_no_title']} iframe-ova bez title") if q.get("iframe_no_title") else None)


def q_headings(ctx):
    def t(p, q):
        skips = sum(1 for h in p.get("headings", []) if "preskočen nivo" in str(h.get("Status", "")))
        empty = sum(1 for h in p.get("headings", []) if "prazan" in str(h.get("Status", "")))
        if empty:
            return ("warn", f"{empty} praznih naslova" + (f", {skips} preskočenih nivoa" if skips else ""))
        return ("warn", f"{skips} preskočenih nivoa naslova") if skips else None
    return fluxio_per_page(ctx, t)


def q_landmarks(ctx):
    def t(p, q):
        miss = [x for x, ok in (("<main>", q.get("has_main")), ("link „preskoči na sadržaj“", q.get("skip_link"))) if not ok]
        return ("warn", "nema " + " ni ".join(miss)) if miss else None
    return fluxio_per_page(ctx, t)


def q_tabindex(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("warn", f"{q['tabindex_pos']} elemenata sa tabindex > 0") if q.get("tabindex_pos") else None)


def q_autoplay(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("warn", f"{q['autoplay']} video/audio sa autoplay i zvukom") if q.get("autoplay") else None)


# ---------------------------------------------------------------------------
# Provere — Kvalitet koda i standardi
# ---------------------------------------------------------------------------

def q_doctype(ctx):
    def t(p, q):
        d = q.get("doctype")
        return None if d == "html5" else ("warn", "stari DOCTYPE") if d else ("fail", "nema <!DOCTYPE html> (quirks mode)")
    return fluxio_per_page(ctx, t)


def q_charset(ctx):
    def t(p, q):
        if not fluxio_meta(p).get("Charset"):
            return ("fail", "kodna strana nije navedena")
        return None if q.get("charset_early") else ("warn", "<meta charset> nije u prvih 1024 bajta")
    return fluxio_per_page(ctx, t)


def q_dup_ids(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("warn", f"{q['dup_ids']} dupliranih id: {', '.join(q['dup_ids_ex'][:3])}") if q.get("dup_ids") else None)


def q_deprecated(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("warn", ", ".join(f"<{k}>×{v}" for k, v in q["deprecated"].items())) if q.get("deprecated") else None)


def q_inline(ctx):
    def t(p, q):
        parts = []
        if q.get("inline_style_attr", 0) > 60:
            parts.append(f"{q['inline_style_attr']} style=\"…\" atributa")
        if q.get("event_handlers", 0) > 10:
            parts.append(f"{q['event_handlers']} onclick/on… atributa")
        if q.get("inline_js_kb", 0) > 60:
            parts.append(f"{q['inline_js_kb']} KB JavaScript-a u HTML-u")
        return ("warn", ", ".join(parts)) if parts else None
    return fluxio_per_page(ctx, t)


def q_docwrite(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("warn", "koristi document.write()") if q.get("document_write") else None)


def q_broken_assets(ctx):
    def t(p, q):
        bad = [a for a in p.get("assets", []) if str(a.get("Status", "")).startswith("Greška") and "mixed" not in str(a.get("Status"))]
        return ("fail", f"{len(bad)} resursa se ne učitava, npr. {bad[0]['Asset'][:100]}") if bad else None
    return fluxio_per_page(ctx, t)


def q_broken_links(ctx):
    status = {fr.fc.fluxio_url_key(p["url"]): fluxio_meta(p).get("Status") for p in ctx.all}

    def t(p, q):
        bad = set()
        for l in p.get("links", []):
            if l.get("Tip") == "Interni" and l.get("Href"):
                st = status.get(fr.fc.fluxio_url_key(l["Href"]))
                if st is not None and (not isinstance(st, int) or st >= 400):
                    bad.add(f"{l['Href']} ({st})")
        return ("fail", f"{len(bad)} linkova ka stranicama sa greškom: {next(iter(bad))}") if bad else None
    res = fluxio_per_page(ctx, t)
    if res["status"] == "pass":
        res["value"] += " (proverene su veze ka analiziranim stranicama)"
    return res


def q_console(ctx):
    rendered = [p for p in ctx.pages if p.get("render")]
    if not rendered:
        return fluxio_r("na", "JS konzola nije proverena — Zbirni pregled → JS konzola (Chromium)")
    bad = [p for p in rendered if any(c.get("Nivo") == "Greška" for c in p.get("console", []))]
    if not bad:
        return fluxio_r("pass", f"Bez JavaScript grešaka na {len(rendered)} stranica")
    ex = []
    for p in bad[:6]:
        msg = next(c.get("Poruka", "") for c in p.get("console", []) if c.get("Nivo") == "Greška")
        ex.append(f"{p['url']} — {str(msg)[:140]}")
    return fluxio_r("fail", f"{len(bad)} od {len(rendered)} stranica ima JS greške", [p["url"] for p in bad], 1 - len(bad) / len(rendered), ex)


# ---------------------------------------------------------------------------
# Provere — Mobilni prikaz
# ---------------------------------------------------------------------------

def q_viewport(ctx):
    def t(p, q):
        vp = q.get("viewport", "")
        if not vp:
            return ("fail", "nema <meta name=viewport>")
        if "width=device-width" not in vp:
            return ("warn", f"viewport bez width=device-width ({vp})")
        return None
    return fluxio_per_page(ctx, t)


def q_plugins(ctx):
    return fluxio_per_page(ctx, lambda p, q: ("fail", f"{q['plugins']} Flash/Java/Silverlight elemenata") if q.get("plugins") else None)


def q_touch_icon(ctx):
    return fluxio_per_page(ctx, lambda p, q: None if q.get("apple_icon") else ("warn", "nema apple-touch-icon"))


def q_pwa(ctx):
    def t(p, q):
        miss = [x for x, ok in (("manifest", q.get("manifest")), ("theme-color", q.get("theme_color"))) if not ok]
        return ("warn", "nema " + ", ".join(miss)) if miss else None
    return fluxio_per_page(ctx, t)


# ---------------------------------------------------------------------------
# Provere — Dizajn i kod (fluxio_design: p["design"]; posle JS rendera p["render"]["design"])
# ---------------------------------------------------------------------------

def fluxio_rd(p):
    rd = (p.get("render") or {}).get("design") or {}
    return rd if rd.get("text_els") is not None and not rd.get("error") else {}


def fluxio_dpages(ctx):
    return [p for p in ctx.pages if p.get("design")]


def fluxio_per_design(ctx, test):
    sub = FluxioQCtx.__new__(FluxioQCtx)
    sub.__dict__.update(ctx.__dict__)
    sub.pages = fluxio_dpages(ctx)
    if not sub.pages:
        return fluxio_r("na", "Nema podataka o dizajnu — pokrenite analizu ponovo.")
    return fluxio_per_page(sub, lambda p, q: test(p, p["design"], fluxio_rd(p)))


def q_text_ratio(ctx):
    def t(p, d, rd):
        r = d.get("text_ratio", 0)
        return ("warn", f"tekst je {r}% HTML-a ({d.get('text_kb')} od {d.get('html_kb')} KB)") if r < 10 else None
    return fluxio_per_design(ctx, t)


def q_unused_css(ctx):
    def t(p, d, rd):
        u = d.get("unused_css")
        if u is None:
            return None
        return ("fail", f"~{u}% CSS pravila se ne koristi") if u > 85 else ("warn", f"~{u}% CSS pravila se ne koristi") if u > 60 else None
    return fluxio_per_design(ctx, t)


def q_palette(ctx):
    def t(p, d, rd):
        n = rd.get("ncolors") if rd else d.get("ncolors", 0)
        lim = (12, 24) if rd else (60, 120)
        src = "na stranici" if rd else "u CSS-u"
        return ("fail", f"{n} boja {src}") if n > lim[1] else ("warn", f"{n} boja {src}") if n > lim[0] else None
    return fluxio_per_design(ctx, t)


def q_fonts_count(ctx):
    def t(p, d, rd):
        fams = [f for f, _ in (rd.get("fonts") if rd else d.get("families", []))]
        n = len(fams)
        return ("fail", f"{n} familija: {', '.join(fams[:6])}") if n > 4 else ("warn", f"{n} familije: {', '.join(fams)}") if n > 3 else None
    return fluxio_per_design(ctx, t)


def q_type_scale(ctx):
    def t(p, d, rd):
        n = rd.get("nsizes") if rd else d.get("nsizes", 0)
        lim = (10, 16) if rd else (30, 50)
        return ("warn", f"{n} različitih veličina teksta" + ("" if rd else " u CSS-u")) if n > lim[0] else None
    return fluxio_per_design(ctx, t)


def q_hierarchy(ctx):
    def t(p, d, rd):
        if rd.get("h"):
            s = {k: v["size"] for k, v in rd["h"].items()}
        else:
            s = {k: v[1] for k, v in (d.get("headings") or {}).items() if v[1]}
        bad = [f"{a.upper()} {s[a]:g}px ≤ {b.upper()} {s[b]:g}px" for a, b in (("h1", "h2"), ("h2", "h3"), ("h3", "h4"))
               if a in s and b in s and s[a] < s[b]]
        return ("warn", "; ".join(bad)) if bad else None
    return fluxio_per_design(ctx, t)


def q_body_size(ctx):
    def t(p, d, rd):
        px = (rd.get("p") or rd.get("body")) if rd else ((d.get("body") or [None, None])[1])
        if not px:
            return None
        return ("fail", f"osnovni tekst {px:g}px") if px < 14 else ("warn", f"osnovni tekst {px:g}px (preporuka ≥ 16px)") if px < 16 else None
    return fluxio_per_design(ctx, t)


def q_contrast(ctx):
    pages = [p for p in fluxio_dpages(ctx) if fluxio_rd(p).get("checked")]
    if not pages:
        return fluxio_r("na", "Kontrast se meri u pregledaču — Zbirni pregled → JS konzola (ili „Izmeri u pregledaču“ u modulu Dizajn i kod)")
    sub = FluxioQCtx.__new__(FluxioQCtx)
    sub.__dict__.update(ctx.__dict__)
    sub.pages = pages

    def t(p, q):
        rd = fluxio_rd(p)
        f, c = rd.get("fails", 0), rd.get("checked", 0)
        if not f:
            return None
        ex = rd["ex"][0] if rd.get("ex") else None
        note = f"{f} od {c} tekstova ispod praga" + (f", npr. „{ex[0][:30]}“ {ex[1]}:1 ({ex[2]} na {ex[3]})" if ex else "")
        return ("fail" if f / max(1, c) > 0.1 else "warn", note)
    return fluxio_per_page(sub, t)


def q_small_text(ctx):
    def t(p, d, rd):
        if not rd or not rd.get("text_els"):
            return None
        share = rd.get("small", 0) / rd["text_els"]
        return ("warn", f"{rd['small']} tekstova manjih od 12px ({share:.0%})") if share > 0.05 else None
    return fluxio_per_design(ctx, t)


def q_important(ctx):
    return fluxio_per_design(ctx, lambda p, d, rd: ("warn", f"{d['important']} × !important") if d.get("important", 0) > 300 else None)


def q_multi_fw(ctx):
    def t(p, d, rd):
        stack = [f["name"] for f in d.get("frameworks", [])] + [b for b in d.get("builders", []) if b != "Gutenberg (blok editor)"]
        return ("warn", " + ".join(stack)) if len(stack) > 1 else None
    return fluxio_per_design(ctx, t)


def q_tracking_consent(ctx):
    def t(p, d, rd):
        tr = [x for x in d.get("trackers", []) if not x.startswith("Cookie")]
        if tr and not any(x.startswith("Cookie") for x in d.get("trackers", [])):
            return ("warn", f"{', '.join(tr)} bez prepoznatog kolačić-banera")
        if any(x.startswith("Universal Analytics") for x in tr):
            return ("warn", "Universal Analytics je ugašen — prebaciti na GA4")
        return None
    return fluxio_per_design(ctx, t)


# ---------------------------------------------------------------------------
# Registar provera: id → (oblast, težina, naslov, standard, zašto, preporuka, funkcija)
# ---------------------------------------------------------------------------

FLUXIO_Q_CHECKS = {
    # Bezbednost
    "sec.https": ("security", "Kritično", "Sve stranice preko HTTPS", "OWASP Top 10 A02:2021 · Google HTTPS signal",
                  "Bez HTTPS-a podaci (formulari, lozinke, kolačići) putuju nešifrovano, a pregledači sajt označavaju kao „Nije bezbedno“.",
                  "Instalirati TLS sertifikat (npr. Let's Encrypt) i sve stranice služiti preko https://.", q_https),
    "sec.mixed": ("security", "Kritično", "Bez mešanog sadržaja (http resursi na https stranici)", "W3C Mixed Content · OWASP A02:2021",
                  "Pregledač blokira skripte/stilove sa http:// adresa na https stranici, a slike prikazuje uz upozorenje — delovi sajta ne rade.",
                  "Sve adrese resursa prebaciti na https:// (pretraga i zamena u bazi, CDN, tema).", q_mixed),
    "sec.hsts": ("security", "Upozorenje", "HSTS (Strict-Transport-Security)", "RFC 6797 · OWASP Secure Headers",
                 "Bez HSTS-a prvi zahtev može ići preko http:// i biti presretnut (SSL stripping).",
                 "Dodati zaglavlje Strict-Transport-Security: max-age=31536000; includeSubDomains.", q_hsts),
    "sec.csp": ("security", "Upozorenje", "Content-Security-Policy", "OWASP Secure Headers · OWASP A03:2021 (XSS)",
                "CSP ograničava odakle se smeju učitati skripte i značajno smanjuje posledice XSS napada.",
                "Definisati CSP zaglavlje (početi sa Report-Only, pa preći na primenu).", q_csp),
    "sec.xcto": ("security", "Upozorenje", "X-Content-Type-Options: nosniff", "OWASP Secure Headers · Mozilla Observatory",
                 "Sprečava pregledač da „pogađa“ tip fajla i izvrši fajl kao skriptu.",
                 "Dodati zaglavlje X-Content-Type-Options: nosniff.", q_xcto),
    "sec.frame": ("security", "Upozorenje", "Zaštita od clickjacking-a", "OWASP Clickjacking Defense · RFC 7034",
                  "Bez zaštite, sajt može biti učitan u nevidljivom okviru tuđeg sajta i korisnik prevaren da klikne.",
                  "Dodati X-Frame-Options: SAMEORIGIN ili CSP frame-ancestors 'self'.", q_clickjack),
    "sec.referrer": ("security", "Info", "Referrer-Policy", "OWASP Secure Headers · W3C Referrer Policy",
                     "Kontroliše koliko adrese se šalje drugim sajtovima (privatnost korisnika, GDPR).",
                     "Dodati Referrer-Policy: strict-origin-when-cross-origin.", q_referrer),
    "sec.permissions": ("security", "Info", "Permissions-Policy", "OWASP Secure Headers · W3C Permissions Policy",
                        "Isključuje pristup kameri, mikrofonu, lokaciji… koji sajtu nisu potrebni.",
                        "Dodati Permissions-Policy (npr. camera=(), microphone=(), geolocation=()).", q_permissions),
    "sec.disclosure": ("security", "Upozorenje", "Server ne otkriva verzije softvera", "OWASP A05:2021 Security Misconfiguration",
                       "Prikazana verzija servera, PHP-a ili CMS-a olakšava napadaču da pronađe poznate ranjivosti.",
                       "Isključiti verziju u Server zaglavlju (ServerTokens Prod / server_tokens off), ukloniti X-Powered-By i generator meta.", q_disclosure),
    "sec.cookies": ("security", "Upozorenje", "Kolačići sa Secure, HttpOnly i SameSite", "RFC 6265bis · OWASP Session Management",
                    "Kolačić bez HttpOnly može ukrasti skripta (XSS), bez Secure se šalje nešifrovano, bez SameSite omogućava CSRF.",
                    "Postaviti Secure; HttpOnly; SameSite=Lax (ili Strict) za sve kolačiće sesije.", q_cookies),
    "sec.libs": ("security", "Upozorenje", "Bez zastarelih JavaScript biblioteka", "OWASP A06:2021 Vulnerable and Outdated Components · Lighthouse",
                 "Stare verzije jQuery-ja (< 3.5) imaju javno poznate XSS ranjivosti.",
                 "Ažurirati jQuery i dodatke koji ga koriste na aktuelnu verziju.", q_libs),
    "sec.blank": ("security", "Info", "Linkovi target=_blank sa rel=noopener", "Lighthouse Best Practices · OWASP Reverse Tabnabbing",
                  "Stariji pregledači dozvoljavaju otvorenoj stranici da preusmeri originalnu karticu (tabnabbing).",
                  "Linkovima koji se otvaraju u novom prozoru dodati rel=\"noopener\".", q_blank),
    "sec.securitytxt": ("security", "Info", "security.txt kontakt za bezbednost", "RFC 9116",
                        "Istraživači koji pronađu propust znaju kome da ga prijave.",
                        "Dodati /.well-known/security.txt sa Contact: i Expires: poljima.", q_securitytxt),
    # Server i HTTPS
    "srv.status": ("server", "Kritično", "Stranice odgovaraju bez greške (bez 4xx/5xx)", "RFC 9110 HTTP Semantics",
                   "Stranice koje vraćaju grešku posetioci i Google vide kao pokvarene.",
                   "Ispraviti ili preusmeriti (301) stranice koje vraćaju 4xx/5xx.", q_status),
    "srv.redirect": ("server", "Kritično", "http:// trajno preusmerava na https://", "Google Search Central · RFC 9110 (301/308)",
                     "Bez preusmerenja postoje dve verzije sajta, a deo posetilaca ostaje na nešifrovanoj.",
                     "Podesiti 301 preusmerenje sa http:// na https:// na nivou servera.", q_http_redirect),
    "srv.tls": ("server", "Kritično", "Ispravan TLS sertifikat i savremen protokol", "Mozilla Server Side TLS · NIST SP 800-52r2",
                "Istekao ili neispravan sertifikat potpuno blokira pristup sajtu u pregledaču.",
                "Uključiti automatsko obnavljanje sertifikata i isključiti TLS 1.0/1.1.", q_tls),
    "srv.http2": ("server", "Upozorenje", "HTTP/2 podrška", "RFC 9113 · Lighthouse",
                  "HTTP/2 učitava više fajlova istovremeno preko jedne veze — brže učitavanje.",
                  "Uključiti HTTP/2 (ili HTTP/3) na serveru / CDN-u.", q_http2),
    "srv.host": ("server", "Upozorenje", "Jedna verzija domena (www ili bez www)", "Google Search Central — kanonizacija",
                 "Ako sajt radi i na www i bez www, pretraživač vidi dva sajta sa istim sadržajem.",
                 "Izabrati jednu verziju i drugu trajno (301) preusmeriti na nju.", q_host_variant),
    "srv.404": ("server", "Upozorenje", "Nepostojeće stranice vraćaju 404", "RFC 9110 · Google Search Central (soft 404)",
                "Ako nepostojeća adresa vraća 200, Google indeksira prazne/duplirane stranice (soft 404).",
                "Server/CMS treba da vrati status 404 sa korisnom stranicom greške.", q_404),
    "srv.redirects": ("server", "Upozorenje", "Bez lanaca preusmerenja", "Lighthouse „Avoid multiple page redirects“",
                      "Svako preusmerenje dodaje ceo krug do servera pre prikaza stranice.",
                      "Linkove i preusmerenja usmeriti direktno na krajnju adresu.", q_redirects),
    "srv.ttfb": ("server", "Upozorenje", "Brz odziv servera (TTFB ≤ 0,8 s)", "web.dev TTFB (dobro ≤ 800 ms, loše > 1800 ms)",
                 "Spor server odlaže sve ostalo — prikaz, LCP i iskustvo korisnika.",
                 "Uključiti keširanje stranica, bolji hosting / PHP verziju, CDN, optimizovati bazu.", q_ttfb),
    "srv.load": ("server", "Kritično", "Server podnosi opterećenje (bez odbijanja zahteva)",
                 "Hosting resursi (CloudLinux LVE / EP, CPU, memorija) · HTTP 429/503/508 (RFC 6585, RFC 9110)",
                 "Ako server pod malim opterećenjem odbija zahteve, sajt pada kada ga istovremeno poseti više ljudi ili Google bot.",
                 "Keširanje stranica, CDN, manje teških plugin-ova; po potrebi jači hosting paket ili VPS.", q_server_load),
    "srv.gzip": ("server", "Upozorenje", "HTML se šalje kompresovano", "Lighthouse „Enable text compression“ · RFC 9110",
                 "Kompresija smanjuje HTML 60–80% i ubrzava učitavanje.", "Uključiti gzip ili Brotli na serveru.", q_compress_html),
    "srv.brotli": ("server", "Info", "Brotli kompresija", "RFC 7932 · web.dev",
                   "Brotli je 15–20% efikasniji od gzip-a za tekstualne fajlove.", "Uključiti Brotli na serveru ili CDN-u.", q_brotli),
    "srv.favicon": ("server", "Info", "Favicon ikonica", "WHATWG HTML · Google Search Central (favicon u rezultatima)",
                    "Ikonica se prikazuje u karticama, obeleživačima i u Google rezultatima pretrage.",
                    "Dodati favicon (48×48 ili veći) i <link rel=\"icon\">.", q_favicon),
    # Brzina i performanse
    "perf.vitals": ("performance", "Kritično", "Core Web Vitals (LCP, CLS, INP)", "web.dev Core Web Vitals · Google Page Experience",
                    "Ovo su zvanične Google metrike korisničkog iskustva (brzina prikaza, stabilnost, odziv na klik).",
                    "Rešiti stavke iz PageSpeed izveštaja: slike, render-blocking, JavaScript, server.", q_vitals),
    "perf.weight": ("performance", "Upozorenje", "Ukupna težina stranice", "Lighthouse „Avoid enormous network payloads“",
                    "Teške stranice se sporo učitavaju na mobilnoj mreži i troše korisnikov paket.",
                    "Optimizovati slike, ukloniti nekorišćene skripte i stilove.", q_weight),
    "perf.requests": ("performance", "Info", "Broj zahteva po stranici", "Lighthouse „Keep request counts low“",
                      "Svaki fajl je poseban zahtev — mnogo zahteva usporava učitavanje.",
                      "Spojiti/ukloniti nepotrebne skripte, stilove i ikonice; koristiti SVG sprite.", q_requests),
    "perf.blocking": ("performance", "Upozorenje", "Resursi koji blokiraju prikaz", "Lighthouse „Eliminate render-blocking resources“",
                      "CSS i JS u <head> bez async/defer zaustavljaju prikaz dok se ne preuzmu.",
                      "Skriptama dodati defer/async, kritični CSS ugraditi, ostalo učitati odloženo.", q_render_blocking),
    "perf.cache": ("performance", "Upozorenje", "Keširanje statičkih fajlova (≥ 30 dana)", "Lighthouse „Efficient cache policy“ · RFC 9111",
                   "Bez keša pregledač ponovo preuzima iste slike, CSS i JS pri svakoj poseti.",
                   "Postaviti Cache-Control: public, max-age=31536000 za verzionisane CSS/JS/slike/fontove.", q_cache),
    "perf.compress": ("performance", "Upozorenje", "Kompresija CSS i JS fajlova", "Lighthouse „Enable text compression“",
                      "Nekompresovani CSS/JS su 3–5× veći nego što treba.", "Uključiti gzip/Brotli i za statičke fajlove.", q_compress_assets),
    "perf.imgformat": ("performance", "Upozorenje", "Slike u modernim formatima (WebP/AVIF)", "Lighthouse „Serve images in next-gen formats“",
                       "WebP/AVIF su 25–50% manji od JPEG/PNG uz isti kvalitet.",
                       "Konvertovati slike u WebP/AVIF (dodatak za optimizaciju ili CDN).", q_img_format),
    "perf.imgsize": ("performance", "Upozorenje", "Optimizovana veličina slika", "Lighthouse „Properly size images“ / „Efficiently encode images“",
                     "Preteške i prevelike slike su najčešći uzrok sporog sajta.",
                     "Smanjiti dimenzije na stvarnu veličinu prikaza, kompresovati, koristiti srcset.", q_img_size),
    "perf.imgdims": ("performance", "Upozorenje", "Slike imaju width i height (stabilan raspored)", "web.dev CLS · Lighthouse „Unsized images“",
                     "Bez dimenzija stranica „skače“ dok se slike učitavaju (loš CLS).",
                     "Svakoj <img> dodati width i height atribute (ili CSS aspect-ratio).", q_img_dims),
    "perf.lazy": ("performance", "Info", "Pravilno odloženo učitavanje slika", "web.dev lazy loading · Lighthouse LCP",
                  "Slike ispod prvog ekrana treba učitati kasnije, a glavnu (prvu) sliku odmah.",
                  "loading=\"lazy\" za slike ispod prvog ekrana; ukloniti ga sa prve/hero slike.", q_lazy),
    "perf.fonts": ("performance", "Info", "font-display za web fontove", "Lighthouse „Ensure text remains visible during webfont load“",
                   "Bez font-display tekst je nevidljiv dok se font ne preuzme (FOIT).",
                   "U @font-face dodati font-display: swap.", q_fonts),
    "perf.thirdparty": ("performance", "Info", "Umeren broj spoljnih skripti", "Lighthouse „Reduce the impact of third-party code“",
                        "Svaki spoljni servis (analitika, chat, pikseli) dodaje vreme i rizik.",
                        "Ukloniti servise koji se ne koriste; ostale učitati odloženo.", q_third_party),
    "perf.minify": ("performance", "Info", "Minifikovan CSS", "Lighthouse „Minify CSS“",
                    "Neminifikovan CSS sadrži razmake i komentare koji nepotrebno povećavaju fajl.",
                    "Uključiti minifikaciju u build procesu ili dodatku za keširanje.", q_minify),
    "perf.dom": ("performance", "Upozorenje", "Veličina DOM-a (≤ 800 elemenata)", "Lighthouse „Avoid an excessive DOM size“ (upozorenje > 800, greška > 1400)",
                 "Veliki DOM usporava prikaz, rad sa stranicom i troši memoriju telefona.",
                 "Pojednostaviti strukturu (page builder sekcije, ugnježdeni div-ovi, skriveni meniji).", q_dom),
    # Pristupačnost
    "a11y.alt": ("a11y", "Kritično", "Alternativni tekst slika", "WCAG 2.1 — 1.1.1 Netekstualni sadržaj (A)",
                 "Čitač ekrana ne može da opiše sliku bez alt atributa; Google takođe koristi alt.",
                 "Svakoj <img> dodati alt (opis ili alt=\"\" za dekorativne slike).", q_alt),
    "a11y.labels": ("a11y", "Kritično", "Polja formulara imaju labelu", "WCAG 2.1 — 1.3.1 (A), 3.3.2 (A), 4.1.2 (A)",
                    "Bez labele slepi korisnik ne zna šta da upiše; placeholder nije zamena za labelu.",
                    "Svakom polju dodati <label for=…> ili aria-label.", q_labels),
    "a11y.buttons": ("a11y", "Kritično", "Dugmad imaju pristupačan naziv", "WCAG 2.1 — 4.1.2 Ime, uloga, vrednost (A)",
                     "Dugme samo sa ikonicom čitač ekrana izgovara kao „dugme“ bez značenja.",
                     "Dodati vidljiv tekst ili aria-label (npr. „Otvori meni“).", q_buttons),
    "a11y.links": ("a11y", "Upozorenje", "Linkovi imaju tekst", "WCAG 2.1 — 2.4.4 Svrha linka (A)",
                   "Link samo sa ikonicom (društvene mreže, logo) nema značenje za čitač ekrana.",
                   "Dodati aria-label ili skriven tekst (npr. „Facebook stranica“).", q_links_name),
    "a11y.lang": ("a11y", "Upozorenje", "Jezik stranice (html lang)", "WCAG 2.1 — 3.1.1 Jezik stranice (A)",
                  "Čitač ekrana bez lang atributa čita tekst pogrešnim izgovorom.", "Dodati <html lang=\"sr\"> (ili odgovarajući jezik).", q_lang),
    "a11y.title": ("a11y", "Kritično", "Svaka stranica ima naslov", "WCAG 2.1 — 2.4.2 Naslov stranice (A)",
                   "Naslov je prvo što čitač ekrana i kartica pregledača prikazuju.", "Dodati jedinstven <title> svakoj stranici.", q_page_title),
    "a11y.zoom": ("a11y", "Upozorenje", "Uvećanje (zoom) nije blokirano", "WCAG 2.1 — 1.4.4 Promena veličine teksta (AA)",
                  "user-scalable=no / maximum-scale=1 sprečava slabovide da uvećaju sadržaj na telefonu.",
                  "Iz viewport-a ukloniti user-scalable=no i maximum-scale.", q_zoom),
    "a11y.iframe": ("a11y", "Upozorenje", "Iframe elementi imaju title", "WCAG 2.1 — 4.1.2 (A)",
                    "Mapa ili video u iframe-u bez naslova je „nepoznat okvir“ za čitač ekrana.",
                    "Dodati title (npr. title=\"Mapa lokacije\").", q_iframes),
    "a11y.headings": ("a11y", "Info", "Logičan redosled naslova", "WCAG 2.1 — 1.3.1 Informacije i odnosi (A), 2.4.6 (AA)",
                      "Korisnici čitača ekrana se kreću po naslovima; preskočeni nivoi i prazni naslovi zbunjuju.",
                      "Naslove ređati H1 → H2 → H3 bez preskakanja, bez praznih naslova.", q_headings),
    "a11y.landmarks": ("a11y", "Info", "Glavni sadržaj i preskakanje navigacije", "WCAG 2.1 — 2.4.1 Zaobilaženje blokova (A), 1.3.1",
                       "Korisnici tastature i čitača ekrana treba da mogu da preskoče meni do sadržaja.",
                       "Sadržaj obuhvatiti u <main>, dodati link „Preskoči na sadržaj“ na početak stranice.", q_landmarks),
    "a11y.tabindex": ("a11y", "Upozorenje", "Prirodan redosled fokusa (bez tabindex > 0)", "WCAG 2.1 — 2.4.3 Redosled fokusa (A)",
                      "Pozitivan tabindex remeti redosled kretanja tasterom Tab.", "Ukloniti tabindex vrednosti veće od 0.", q_tabindex),
    "a11y.autoplay": ("a11y", "Upozorenje", "Bez automatskog zvuka", "WCAG 2.1 — 1.4.2 Kontrola zvuka (A)",
                      "Zvuk koji sam krene ometa čitač ekrana i posetioce.", "Video sa autoplay mora imati muted ili kontrole.", q_autoplay),
    # Kvalitet koda
    "code.doctype": ("code", "Upozorenje", "HTML5 DOCTYPE", "WHATWG HTML Living Standard — 13.1.1",
                     "Bez <!DOCTYPE html> pregledač radi u „quirks“ režimu i prikaz se razlikuje između pregledača.",
                     "Prva linija dokumenta: <!DOCTYPE html>.", q_doctype),
    "code.charset": ("code", "Upozorenje", "Kodna strana (UTF-8) na početku dokumenta", "WHATWG HTML — 4.2.5.4 · Lighthouse",
                     "Bez charset-a ili kada je kasno navedena, slova (č, ć, š, ž) mogu da se prikažu pogrešno.",
                     "<meta charset=\"utf-8\"> kao prvi element u <head>.", q_charset),
    "code.ids": ("code", "Upozorenje", "Jedinstveni id atributi", "WHATWG HTML — id mora biti jedinstven · WCAG 2.0 4.1.1",
                 "Duplirani id kvari JavaScript, labele formulara i aria reference.", "Ispraviti šablone tako da svaki id bude jedinstven.", q_dup_ids),
    "code.deprecated": ("code", "Upozorenje", "Bez zastarelih HTML elemenata", "WHATWG HTML — Obsolete features (16)",
                        "<font>, <center>, <marquee>… nisu deo standarda i ukazuju na zastareo kod.",
                        "Zameniti CSS-om i savremenim elementima.", q_deprecated),
    "code.inline": ("code", "Info", "Odvojen kod (bez mnogo inline stilova i skripti)", "Lighthouse Best Practices · CSP kompatibilnost",
                    "Mnogo inline stilova i onclick atributa otežava održavanje i onemogućava strogu CSP politiku.",
                    "Stilove prebaciti u CSS fajlove, događaje u JavaScript fajlove.", q_inline),
    "code.docwrite": ("code", "Upozorenje", "Bez document.write()", "Lighthouse „Avoid document.write()“",
                      "document.write blokira parsiranje; Chrome ga blokira na sporoj mreži.", "Zameniti savremenim učitavanjem skripti.", q_docwrite),
    "code.assets": ("code", "Kritično", "Svi resursi se učitavaju (bez 404 CSS/JS/slika)", "Lighthouse „No browser errors“",
                    "Fajlovi koji nedostaju kvare izgled ili funkcije i usporavaju stranicu.",
                    "Ispraviti ili ukloniti putanje ka fajlovima koji vraćaju grešku.", q_broken_assets),
    "code.links": ("code", "Upozorenje", "Interni linkovi bez grešaka", "Google Search Central · ISO 25010 (funkcionalna ispravnost)",
                   "Pokvareni linkovi frustriraju posetioce i troše budžet indeksiranja.",
                   "Ispraviti linkove ili preusmeriti stare adrese (301).", q_broken_links),
    "code.console": ("code", "Upozorenje", "Bez JavaScript grešaka u konzoli", "Lighthouse „Browser errors were logged to the console“",
                     "JS greške često znače da neka funkcija (meni, forma, slajder, korpa) ne radi.",
                     "Ispraviti greške iz konzole (zastareli dodaci, konflikti skripti).", q_console),
    # Mobilni
    "mob.viewport": ("mobile", "Kritično", "Viewport za mobilne uređaje", "Google mobile-first · Lighthouse „Has a viewport meta tag“",
                     "Bez viewport-a telefon prikazuje umanjenu desktop verziju sajta.",
                     "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">.", q_viewport),
    "mob.plugins": ("mobile", "Kritično", "Bez Flash/Java dodataka", "Google Search Central · Lighthouse",
                    "Mobilni i savremeni pregledači ne podržavaju ove dodatke — sadržaj se ne vidi.", "Zameniti HTML5 sadržajem.", q_plugins),
    "mob.touchicon": ("mobile", "Info", "Ikonica za početni ekran (apple-touch-icon)", "Apple Web App · Lighthouse PWA",
                      "Prikazuje se kada korisnik sačuva sajt na početni ekran telefona.",
                      "Dodati <link rel=\"apple-touch-icon\" href=\"…180×180.png\">.", q_touch_icon),
    "mob.pwa": ("mobile", "Info", "Web manifest i boja teme", "W3C Web App Manifest · Lighthouse PWA",
                "Boja trake pregledača i instalacija sajta kao aplikacije na telefonu.",
                "Dodati manifest.json i <meta name=\"theme-color\">.", q_pwa),
    # Dizajn i kod
    "dsg.contrast": ("design", "Kritično", "Kontrast teksta i pozadine", "WCAG 2.1 — 1.4.3 Kontrast (AA): 4,5:1, veliki tekst 3:1",
                     "Slab kontrast čini tekst nečitljivim slabovidima, na suncu i na lošim ekranima.",
                     "Potamneti tekst ili posvetliti pozadinu dok odnos ne bude ≥ 4,5:1 (alat: WebAIM Contrast Checker).", q_contrast),
    "dsg.body": ("design", "Upozorenje", "Čitljiva veličina osnovnog teksta (≥ 16px)", "Lighthouse „Legible font sizes“ · WCAG 1.4.4 · Material Design",
                 "Sitan tekst se teško čita na telefonu i tera korisnika da uvećava stranicu.",
                 "Osnovni tekst 16–18px, prored 1,5–1,7.", q_body_size),
    "dsg.small": ("design", "Info", "Bez previše sitnog teksta (< 12px)", "Lighthouse „Legible font sizes“ (≥ 60% teksta ≥ 12px)",
                  "Tekst manji od 12px (fusnote, meni, cene) često je nečitljiv na mobilnom.", "Podići minimalnu veličinu na 12–13px.", q_small_text),
    "dsg.hierarchy": ("design", "Upozorenje", "Vizuelna hijerarhija naslova (H1 > H2 > H3)", "WCAG 1.3.1 · dizajn sistem (tipografska skala)",
                      "Ako je H2 veći od H1, struktura koju vidi korisnik ne odgovara strukturi koju čita Google i čitač ekrana.",
                      "Uskladiti veličine: H1 najveći, svaki sledeći nivo manji (npr. skala 1,25).", q_hierarchy),
    "dsg.fonts": ("design", "Upozorenje", "Ograničen broj familija fontova (≤ 3)", "Dizajn sistem · Lighthouse (težina web fontova)",
                  "Svaka familija je dodatno preuzimanje i narušava doslednost izgleda.", "Svesti na 1–2 familije (naslovi + tekst).", q_fonts_count),
    "dsg.palette": ("design", "Info", "Dosledna paleta boja", "Dizajn sistem (design tokens) · Material Design color system",
                    "Mnogo nijansi koje se malo razlikuju odaje nedoslednu izradu i otežava održavanje.",
                    "Definisati paletu kao CSS promenljive (1–2 glavne, akcenat, 4–6 neutralnih) i koristiti samo nju.", q_palette),
    "dsg.scale": ("design", "Info", "Tipografska skala (malo veličina teksta)", "Dizajn sistem — modularna skala",
                  "Previše različitih veličina teksta znači da nema sistema u dizajnu.", "Koristiti 6–8 veličina iz jedne skale.", q_type_scale),
    "dsg.textratio": ("design", "Info", "Odnos teksta i HTML koda (≥ 10%)", "SEO praksa (text-to-HTML) · Lighthouse DOM size",
                      "Mnogo koda a malo teksta znači težu i sporiju stranicu sa malo sadržaja za pretraživače.",
                      "Ukloniti suvišne omotače, inline SVG/JSON i nekorišćene sekcije page builder-a; dodati sadržaj.", q_text_ratio),
    "dsg.unused": ("design", "Upozorenje", "Neiskorišćen CSS (procena)", "Lighthouse „Reduce unused CSS“",
                   "Pregledač preuzima i obrađuje pravila koja stranica ne koristi — sporije prvo prikazivanje.",
                   "Ukloniti nekorišćene stilove (PurgeCSS, učitavanje CSS-a po stranici, isključiti nekorišćene module teme/builder-a).", q_unused_css),
    "dsg.important": ("design", "Info", "Umerena upotreba !important", "CSS najbolje prakse (specifičnost, održavanje)",
                      "Mnogo !important pravila znači da se stilovi „bore“ — teško održavanje i greške pri izmenama.",
                      "Srediti specifičnost selektora umesto !important.", q_important),
    "dsg.stack": ("design", "Info", "Jedan CSS framework / page builder", "Lighthouse (nekorišćen kod) · održavanje",
                  "Više framework-a ili builder-a na istoj stranici duplira CSS/JS i otežava održavanje.",
                  "Zadržati jedan sistem (npr. samo blok editor ili samo jedan framework).", q_multi_fw),
    "dsg.tracking": ("design", "Upozorenje", "Analitika uz saglasnost za kolačiće", "GDPR · ePrivacy · ZZPL (Srbija)",
                     "Analitika i pikseli bez kolačić-banera krše propise o privatnosti; Universal Analytics više ne radi.",
                     "Dodati CMP (kolačić-baner sa izborom) i učitavati pratioce tek posle saglasnosti; preći na GA4.", q_tracking_consent),
}

# Šta automatski alat ne može pouzdano da proveri — ide u izveštaj kao kontrolna lista
FLUXIO_Q_MANUAL = [
    ("Pristupačnost", "Kontrast teksta i pozadine najmanje 4,5:1 (veliki tekst 3:1)", "WCAG 1.4.3 (AA)"),
    ("Pristupačnost", "Ceo sajt se koristi samo tastaturom (meni, forme, slajderi, kolačić-baner)", "WCAG 2.1.1 (A)"),
    ("Pristupačnost", "Fokus je vidljiv na svakom linku i dugmetu", "WCAG 2.4.7 (AA)"),
    ("Pristupačnost", "Sadržaj se prelama na 320 px širine bez horizontalnog skrola", "WCAG 1.4.10 (AA)"),
    ("Pristupačnost", "Greške u formularu su opisane tekstom, ne samo bojom", "WCAG 1.4.1 (A), 3.3.1 (A)"),
    ("Mobilni prikaz", "Dugmad i linkovi najmanje 24×24 px (preporuka 48×48 px) sa razmakom", "WCAG 2.5.8 (AA) · Lighthouse tap targets"),
    ("Mobilni prikaz", "Tekst čitljiv bez uvećanja (osnovni font ≥ 16 px)", "Lighthouse „Legible font sizes“"),
    ("Mobilni prikaz", "Meni, forme i korpa rade na telefonu i tabletu (iOS Safari, Android Chrome)", "Ručno testiranje"),
    ("Dizajn i UX", "Dosledan izgled: fontovi, boje, razmaci i dugmad isti na svim stranicama", "Dizajn sistem / stil vodič"),
    ("Dizajn i UX", "Glavna poruka i poziv na akciju vidljivi na prvom ekranu", "UX dobra praksa"),
    ("Funkcionalnost", "Kontakt forma šalje poruku i prikazuje potvrdu; stiže na pravu adresu", "Ručno testiranje"),
    ("Funkcionalnost", "Prikaz u Chrome, Firefox, Safari i Edge bez razlika", "Cross-browser testiranje"),
    ("Pravno", "Politika privatnosti, kolačić-baner sa izborom (pre postavljanja kolačića)", "GDPR / ZZPL (Srbija), ePrivacy"),
    ("Održavanje", "Ažurni CMS, tema i dodaci; redovne rezervne kopije", "OWASP A06:2021"),
]

FLUXIO_Q_STANDARDS = [
    ("WCAG 2.1 (W3C)", "Smernice za pristupačnost web sadržaja — nivoi A i AA; osnova standarda EN 301 549 i Evropskog akta o pristupačnosti (primena od 28.06.2025)."),
    ("Google Lighthouse", "Otvoreni alat Google-a za performanse, pristupačnost i dobre prakse; pragovi za DOM, keš, kompresiju, slike."),
    ("Core Web Vitals (web.dev)", "LCP ≤ 2,5 s, CLS ≤ 0,1, INP ≤ 200 ms; TTFB ≤ 0,8 s — zvanični Google pragovi za dobro korisničko iskustvo."),
    ("OWASP Top 10 (2021) i Secure Headers Project", "Najčešći bezbednosni rizici web aplikacija i preporučena bezbednosna HTTP zaglavlja."),
    ("Mozilla Observatory / Server Side TLS", "Preporuke za HTTPS, HSTS, CSP i TLS konfiguraciju servera."),
    ("WHATWG HTML Living Standard (W3C)", "Važeći HTML standard: DOCTYPE, kodna strana, jedinstveni id, zastareli elementi."),
    ("IETF RFC", "RFC 9110/9111 (HTTP semantika i keš), RFC 9113 (HTTP/2), RFC 6797 (HSTS), RFC 6265 (kolačići), RFC 9116 (security.txt)."),
    ("Google Search Central", "Smernice za indeksiranje: HTTPS, kanonizacija domena, statusni kodovi, mobile-first."),
]


# ---------------------------------------------------------------------------
# Izračunavanje
# ---------------------------------------------------------------------------

def fluxio_quality(pages, site, vitals, robots=None):
    """Vraća {'checks': [rezultati], 'cats': {id: ocena|None}, 'overall': int, 'has_data': bool, 'pages': n}."""
    ctx = FluxioQCtx(pages, site, vitals)
    results = []
    for cid, (cat, sev, title, std, why, fix, fn) in FLUXIO_Q_CHECKS.items():
        try:
            res = fn(ctx)
        except Exception as e:                                   # jedna provera nikad ne ruši ceo izveštaj
            fr.fc.fluxio_log.exception("Provera kvaliteta %s", cid)
            res = fluxio_r("na", f"Greška pri proveri: {e.__class__.__name__}")
        res.update(id=cid, cat=cat, sev=sev, title=title, std=std, why=why, fix=fix)
        results.append(res)
    cats = {}
    for cat, _, _ in FLUXIO_Q_CATEGORIES:
        if cat == "seo":
            continue
        rows = [r for r in results if r["cat"] == cat and r["score"] is not None]
        wsum = sum(FLUXIO_Q_SEV_WEIGHT[r["sev"]] for r in rows)
        cats[cat] = round(100 * sum(FLUXIO_Q_SEV_WEIGHT[r["sev"]] * r["score"] for r in rows) / wsum) if wsum else None
    seo_issues = fr.fluxio_site_issues(pages, robots or {}, vitals) if pages else []
    cats["seo"] = fr.fluxio_scores(seo_issues, len(pages))[0] if pages else None
    tot = [(cats[k], w) for k, _, w in FLUXIO_Q_CATEGORIES if cats.get(k) is not None]
    overall = round(sum(s * w for s, w in tot) / sum(w for _, w in tot)) if tot else 0
    order = {"fail": 0, "warn": 1, "pass": 2, "na": 3}
    sev_order = {"Kritično": 0, "Upozorenje": 1, "Info": 2}
    results.sort(key=lambda r: (order[r["status"]], sev_order[r["sev"]], [c for c, _, _ in FLUXIO_Q_CATEGORIES].index(r["cat"])))
    return {"checks": results, "cats": cats, "overall": overall, "has_data": bool(ctx.pages), "pages": len(ctx.pages),
            "probes": ctx.probes}


def fluxio_quality_rows(q):
    """Redovi za tabelu modula „Kvalitet izrade“."""
    rows = []
    for r in q["checks"]:
        rows.append({"Rezultat": FLUXIO_Q_STATUS[r["status"]] if r["status"] != "fail" else f"Nije prošlo ({r['sev'].lower()})",
                     "Oblast": FLUXIO_Q_CAT_NAME[r["cat"]], "Provera": r["title"], "Težina": r["sev"], "Nalaz": r["value"],
                     "Stranica": len(r["urls"]) or "", "Uspeh %": round(100 * r["score"]) if r["score"] is not None else "",
                     "Standard": r["std"], "_id": r["id"], "_status": r["status"]})
    return rows


def fluxio_quality_level(status):
    return FLUXIO_Q_STATUS_LEVEL.get(status)


# ---------------------------------------------------------------------------
# HTML izveštaj — „Tehnički izveštaj izrade sajta“
# ---------------------------------------------------------------------------

FLUXIO_Q_STATUS_COLORS = {"pass": ("#12a06c", "#e6f6ef"), "warn": ("#c98400", "#fdf3df"), "fail": ("#e0464c", "#fdecec"),
                          "na": ("#677080", "#eef0f3")}


def fluxio_q_color(score):
    return "#677080" if score is None else "#12a06c" if score >= 80 else "#c98400" if score >= 55 else "#e0464c"


def fluxio_quality_html(domain, pages, site, vitals, robots, client="", author="", note="", img_src=lambda k: "", pdf=False, opts=None):
    """opts: passed (prikaži i ispravne provere), examples (primeri URL-ova), manual (kontrolna lista), method (metodologija)."""
    opts = opts or {}
    e = fr.fluxio_e
    pages = fr.fluxio_domain_pages(pages, domain)
    q = fluxio_quality(pages, site, vitals, robots)
    overall = q["overall"]
    grade, glabel = fr.fluxio_grade(overall)
    host = urlparse(domain).netloc if domain else "više domena"
    today = datetime.date.today().strftime("%d.%m.%Y.")
    checks = q["checks"]
    fails = [r for r in checks if r["status"] == "fail"]
    warns = [r for r in checks if r["status"] == "warn"]
    passes = [r for r in checks if r["status"] == "pass"]
    nas = [r for r in checks if r["status"] == "na"]
    stats = fr.fluxio_site_stats(pages, robots or {}, vitals)
    h = []
    a = h.append
    a(fr.fluxio_report_head(f"Tehnički izveštaj izrade sajta — {host}", pdf))

    # --- naslovna
    a(f"""<table width="100%" cellspacing="0" cellpadding="0"><tr>
<td valign="middle"><span class="eyebrow">{e(FLUXIO_COMPANY.upper())} · TEHNIČKI IZVEŠTAJ IZRADE SAJTA</span>
<h1>{e(host)}</h1>
<p class="muted">{('Klijent: <b>' + e(client) + '</b> · ') if client else ''}Datum: {today} · Analizirano stranica: {q['pages']}
{(' · Pripremio: ' + e(author)) if author else ''}</p>
<p class="muted">Platforma: {e(stats['platform'])} · Revizija prema: WCAG 2.1 AA, Google Lighthouse i Core Web Vitals, OWASP, W3C HTML, IETF RFC</p></td>
<td width="270" align="right" valign="middle"><img src="{img_src('score')}" width="260" height="220"></td></tr></table>""")
    if note:
        a(f"<p class='note'>{e(note)}</p>")
    if not q["has_data"]:
        a("<p class='note'>Stranice su analizirane starijom verzijom programa — pokrenite analizu ponovo da bi se dobile mere kvaliteta izrade.</p>")

    # --- rezime
    a("<h2>Rezime</h2>")
    a(f"<p>Ukupna ocena kvaliteta tehničke izrade je <b>{overall}/100 ({grade} — {glabel})</b>. Od {len(checks) - len(nas)} automatskih provera "
      f"<b style='color:#12a06c'>{len(passes)} je ispunjeno</b>, <b style='color:#c98400'>{len(warns)} delimično</b>, a "
      f"<b style='color:#e0464c'>{len(fails)} nije ispunjeno</b>"
      + (f" ({sum(1 for r in fails if r['sev'] == 'Kritično')} kritičnih)" if fails else "") + ". "
      "Ocena je ponderisani prosek oblasti; u svakoj oblasti kritične provere nose 10, upozorenja 5, a preporuke 2 boda, "
      "a provera koja važi po stranici boduje se udelom stranica koje je ispunjavaju.</p>")
    a("<table class='data' width='100%' cellspacing='0' cellpadding='6'>" + fr.fluxio_th(["Oblast", "Ocena", "Stanje", "Ispunjeno", "Udeo u oceni"],
                                                                                       {"Ocena": 80, "Ispunjeno": 90, "Udeo u oceni": 90}))
    wsum = sum(w for k, _, w in FLUXIO_Q_CATEGORIES if q["cats"].get(k) is not None) or 1
    for k, name, w in FLUXIO_Q_CATEGORIES:
        sc = q["cats"].get(k)
        col = fluxio_q_color(sc)
        rows = [r for r in checks if r["cat"] == k and r["status"] != "na"]
        done = f"{sum(1 for r in rows if r['status'] == 'pass')} / {len(rows)}" if k != "seo" else "SEO izveštaj"
        bar = (f"<table cellspacing='0' cellpadding='0' width='100%'><tr><td bgcolor='{col}' width='{max(1, sc)}%' height='8'></td>"
               f"<td bgcolor='#eef0f3' height='8'></td></tr></table>") if sc is not None else "<span class='muted'>nema podataka</span>"
        a(f"<tr><td><b>{e(name)}</b></td><td><b style='color:{col}'>{sc if sc is not None else '—'}{'/100' if sc is not None else ''}</b></td>"
          f"<td>{bar}</td><td>{done}</td><td>{round(100 * w / wsum) if sc is not None else 0}%</td></tr>")
    a("</table>")

    # --- prioriteti
    top = [r for r in fails + warns if r["sev"] in ("Kritično", "Upozorenje")][:8]
    if top:
        a("<h3>Prioriteti za ispravku</h3><ol>")
        for r in top:
            fg = FLUXIO_Q_STATUS_COLORS[r["status"]][0]
            a(f"<li><b>{e(r['title'])}</b> <span style='color:{fg}'>({e(FLUXIO_Q_STATUS[r['status']].lower())} · {e(r['sev'].lower())})</span>"
              f" — {e(r['fix'])}</li>")
        a("</ol>")

    # --- detalji po oblastima
    show_passed = opts.get("passed", True)
    examples = opts.get("examples", True)
    nex = 3 if pdf else 5
    a("<h2>Nalazi po oblastima</h2>")
    for k, name, _ in FLUXIO_Q_CATEGORIES:
        if k == "seo":
            continue
        rows = [r for r in checks if r["cat"] == k and (show_passed or r["status"] in ("fail", "warn"))]
        if not rows:
            continue
        sc = q["cats"].get(k)
        a(f"<h3>{e(name)} — <span style='color:{fluxio_q_color(sc)}'>{sc if sc is not None else '—'}/100</span></h3>")
        a("<table class='data' width='100%' cellspacing='0' cellpadding='6'>" +
          fr.fluxio_th(["Rezultat", "Provera i nalaz", "Preporuka", "Standard"], {"Rezultat": 92, "Standard": "22%", "Preporuka": "30%"}))
        for r in rows:
            fg, bg = FLUXIO_Q_STATUS_COLORS[r["status"]]
            ex = ""
            if examples and r["examples"] and r["status"] in ("fail", "warn"):
                ex = "<br>" + "<br>".join(f"<span class='url'>{e(x)}</span>" for x in r["examples"][:nex])
                more = max(len(r["urls"]), len(r["examples"])) - nex
                ex += f"<br><span class='muted'>… i još {more}</span>" if more > 0 else ""
            why = f"<br><span class='muted'>{e(r['why'])}</span>" if r["status"] in ("fail", "warn") else ""
            fix = e(r["fix"]) if r["status"] in ("fail", "warn") else "<span class='muted'>—</span>"
            a(f"<tr><td bgcolor='{bg}'><span class='sev' style='color:{fg}'>{e(FLUXIO_Q_STATUS[r['status']])}</span><br>"
              f"<span class='muted' style='font-size:8pt'>{e(r['sev'])}</span></td>"
              f"<td><b>{e(r['title'])}</b><br>{e(r['value'])}{why}{ex}</td><td>{fix}</td>"
              f"<td><span class='muted' style='font-size:8pt'>{e(r['std'])}</span></td></tr>")
        a("</table>")
    seo = q["cats"].get("seo")
    if seo is not None:
        a(f"<h3>Tehnički SEO — <span style='color:{fluxio_q_color(seo)}'>{seo}/100</span></h3>"
          "<p>Indeksiranje, meta podaci, naslovi, canonical, sitemap i robots.txt ocenjeni su u posebnom SEO izveštaju "
          "(Izveštaji → Kompletan izveštaj), sa listom problema i pogođenim stranicama.</p>")

    # --- Google PageSpeed / Lighthouse (pokreće se posebno — kontrolna tabla PageSpeed)
    if opts.get("pagespeed", True):
        from fluxio_psi_report import fluxio_psi_html
        psi_html = fluxio_psi_html(fr.fluxio_psi_for(vitals, pages), "technical", pdf)
        if psi_html:
            a(psi_html)
        else:
            a("<h2>Brzina i kvalitet po Google PageSpeed-u (Lighthouse)</h2><p class='muted'>PageSpeed test nije pokrenut za "
              "ovaj sajt. Pokreće se posebno: Brzina i monitoring → PageSpeed (izbor broja i vrste stranica).</p>")

    # --- dizajn sistem i kod (kumulativno + po stranicama)
    if opts.get("design", True):
        from fluxio_design import fluxio_design_html_section, fluxio_design_rows, fluxio_design_site
        ds = fluxio_design_site(pages)
        if ds:
            a("<h2>Dizajn sistem i kod</h2><p>Tehnologije kojima je sajt izrađen, paleta boja, tipografija i odnos koda i sadržaja — "
              "zbirno za ceo sajt i po stranicama. " + ("Boje, fontovi, naslovi i kontrast su izmereni u pregledaču (Chromium)."
                                                       if ds["rendered"] else "Vrednosti boja i veličina su iz CSS-a (deklarisane).") + "</p>")
            a(fluxio_design_html_section(ds, fluxio_design_rows(pages), pdf, 12 if pdf else 20))

    # --- server
    if q["probes"]:
        a("<h3>Podaci o serveru</h3><table class='data' width='100%' cellspacing='0' cellpadding='6'>"
          + fr.fluxio_th(["Domen", "TLS", "Sertifikat važi do", "HTTP/2", "Kompresija", "http → https", "404 test"]))
        for pr in q["probes"]:
            exp = datetime.datetime.fromtimestamp(pr["cert_expires"]).strftime("%d.%m.%Y.") if pr.get("cert_expires") else (pr.get("tls_error", "—")[:60])
            a(f"<tr><td>{e(pr['host'])}</td><td>{e(pr.get('tls_version', '—'))}</td><td>{e(exp)}</td>"
              f"<td>{'da' if pr.get('alpn') == 'h2' else 'ne'}</td><td>{e(pr.get('home_encoding') or '—')}</td>"
              f"<td>{e(' → '.join(str(c) for c in pr.get('http_codes', [])) or pr.get('http_error', '—'))}</td>"
              f"<td>{e(pr.get('notfound_status', '—'))}</td></tr>")
        a("</table>")

    # --- nije primenljivo
    if nas:
        a("<h3>Nije provereno u ovoj analizi</h3><ul>" + "".join(f"<li><b>{e(r['title'])}</b> — {e(r['value'])}</li>" for r in nas) + "</ul>")

    # --- ručne provere
    if opts.get("manual", True):
        a("<h2>Ručna (vizuelna) provera</h2><p>Ove stavke zavise od izgleda i ponašanja sajta i ne mogu se pouzdano izmeriti automatski. "
          "Preporučujemo da se provere pregledom sajta na računaru i telefonu.</p>"
          "<table class='data' width='100%' cellspacing='0' cellpadding='6'>" + fr.fluxio_th(["✓", "Oblast", "Šta proveriti", "Standard"], {"✓": 24, "Oblast": 110}))
        for area, item, std in FLUXIO_Q_MANUAL:
            a(f"<tr><td>☐</td><td>{e(area)}</td><td>{e(item)}</td><td><span class='muted' style='font-size:8pt'>{e(std)}</span></td></tr>")
        a("</table>")

    # --- metodologija
    if opts.get("method", True):
        a("<h2>Metodologija i standardi</h2><p>Analiza je automatska: preuzete su stranice sajta, HTTP zaglavlja, CSS/JS/slike i "
          "konfiguracija servera (TLS, HTTP/2, preusmerenja, odgovor na nepostojeću stranicu). Svaka provera je vezana za javni standard:</p><ul>")
        for name, desc in FLUXIO_Q_STANDARDS:
            a(f"<li><b>{e(name)}</b> — {e(desc)}</li>")
        a("</ul><p class='muted'>Ocene: A ≥ 90, B ≥ 75, C ≥ 60, D ≥ 40, E &lt; 40. Rezultat odražava stanje u trenutku analize; "
          "promene na serveru ili sajtu posle analize nisu obuhvaćene.</p>")

    a(fr.fluxio_cta_html())
    a(f"<p class='foot'>{e(FLUXIO_COMPANY)} · Technical SEO Checker · {today}</p></div></body></html>")
    info = {"overall": overall, "grade": grade, "label": glabel, "issues": fails + warns, "q": q}
    return "".join(h), info
