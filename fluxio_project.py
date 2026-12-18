"""
fluxIO systems — model PROJEKTA (bez GUI-ja).
Projekat određuje: šta se analizira (obim), šta je NAMERNO (ne računa se kao greška), koje provere važe i sa kojim
prioritetom, i pragove (dužine, KB, ms). Čuva se u .fxseo fajlu zajedno sa rezultatima; podešavanja se mogu sačuvati
i kao šablon (.fxprofile) za druge projekte.
"""
import copy
import fnmatch
import json
import re
from urllib.parse import urlparse

FLUXIO_LIMITS_DEFAULT = {
    "title_min": 30, "title_max": 60, "desc_min": 70, "desc_max": 155, "h1_max": 70,
    "img_warn_kb": 150, "img_crit_kb": 300, "slow_ms": 1500, "thin_words": 300, "heavy_page_kb": 3072,
}
FLUXIO_LIMIT_LABELS = {
    "title_min": "Title — najmanje karaktera", "title_max": "Title — najviše karaktera",
    "desc_min": "Meta description — najmanje", "desc_max": "Meta description — najviše",
    "h1_max": "H1 — najviše karaktera", "img_warn_kb": "Slika — upozorenje iznad (KB)",
    "img_crit_kb": "Slika — kritično iznad (KB)", "slow_ms": "Spor odziv servera iznad (ms)",
    "thin_words": "Malo sadržaja ispod (reči)", "heavy_page_kb": "Teška stranica iznad (KB)",
}

FLUXIO_PROJECT_DEFAULT = {
    "version": 1,
    "name": "", "client": "", "site": "", "notes": "",
    "scope": {
        "include": [],            # analiziraj samo URL-ove koji odgovaraju (prazno = sve)
        "exclude": [],            # nikad ne analiziraj (npr. /wp-admin/*, */tag/*, re:\?page=\d+)
        "ignore_params": False,   # preskoči URL-ove sa ?parametrima
        "respect_robots": False,  # preskoči stranice koje robots.txt blokira za Googlebot
        "max_urls": 0,            # 0 = bez ograničenja (osim licence)
        "user_agent": "Chrome (desktop)",
        "threads": 4,             # najviše istovremenih zahteva prema jednom sajtu
        "delay_ms": 0,            # pauza između zahteva istom sajtu (ms); robots.txt Crawl-delay ako se poštuje robots
    },
    "intent": {
        "noindex_patterns": [],          # stranice koje su NAMERNO van indeksa (noindex / robots / canonical)
        "all_noindex_intentional": False,  # svaki noindex smatraj namernim
        "skip_content_for_intentional": True,  # namerno isključene ne ocenjuj za title/opis/H1/sadržaj
    },
    "checks": {},                 # { id_provere: {"enabled": bool, "sev": "Kritično"/"Upozorenje"/"Info"} }
    "limits": dict(FLUXIO_LIMITS_DEFAULT),
}


def fluxio_project_new(**kw):
    p = copy.deepcopy(FLUXIO_PROJECT_DEFAULT)
    p.update({k: v for k, v in kw.items() if k in p})
    return p


def fluxio_project_merge(data):
    """Dopunjava stariji/nepotpun projekat podrazumevanim vrednostima."""
    p = fluxio_project_new()
    for k, v in (data or {}).items():
        if isinstance(v, dict) and isinstance(p.get(k), dict):
            p[k].update(v)
        else:
            p[k] = v
    return p


def fluxio_lines(text):
    return [x.strip() for x in str(text).splitlines() if x.strip() and not x.strip().startswith("#")]


def fluxio_match(pattern, url):
    """Šablon: 're:<regex>' · sa * je džoker (putanja ili ceo URL) · inače 'sadrži'."""
    p = pattern.strip()
    if not p:
        return False
    if p.startswith("re:"):
        try:
            return re.search(p[3:], url) is not None
        except re.error:
            return False
    path = urlparse(url).path or "/"
    if urlparse(url).query:
        path += "?" + urlparse(url).query
    if "*" in p or "?" in p and not p.startswith("?"):
        return fnmatch.fnmatch(path, p) or fnmatch.fnmatch(url, p)
    return p.lower() in url.lower()


def fluxio_scope_filter(project, urls):
    """Primeni obim analize na listu URL-ova. Vraća (dozvoljeni, preskočeni)."""
    sc = (project or {}).get("scope", {})
    inc, exc = sc.get("include", []), sc.get("exclude", [])
    keep, skipped = [], []
    for u in urls:
        if exc and any(fluxio_match(p, u) for p in exc):
            skipped.append(u)
        elif inc and not any(fluxio_match(p, u) for p in inc):
            skipped.append(u)
        elif sc.get("ignore_params") and urlparse(u).query and not u.lower().split("?")[0].endswith((".xml", ".xml.gz")):
            skipped.append(u)
        else:
            keep.append(u)
    if sc.get("max_urls"):
        skipped += keep[sc["max_urls"]:]
        keep = keep[:sc["max_urls"]]
    return keep, skipped


def fluxio_is_intentional(project, meta):
    """Da li je stranica NAMERNO van indeksa (pa njena ne-indeksabilnost nije greška)."""
    it = (project or {}).get("intent", {})
    url = meta.get("URL", "")
    if any(fluxio_match(p, url) for p in it.get("noindex_patterns", [])):
        return True
    if it.get("all_noindex_intentional") and "noindex" in str(meta.get("Indeksabilnost", "")):
        return True
    return False


def fluxio_check_setting(project, cid, default_sev):
    """(uključena, prioritet) za proveru — iz projekta ili podrazumevano."""
    c = (project or {}).get("checks", {}).get(cid, {})
    return c.get("enabled", True), c.get("sev", default_sev)


def fluxio_limits(project):
    lim = dict(FLUXIO_LIMITS_DEFAULT)
    lim.update((project or {}).get("limits", {}))
    return lim


def fluxio_template_save(path, project):
    data = {k: project[k] for k in ("scope", "intent", "checks", "limits")}
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"fluxio_template": 1, **data}, f, ensure_ascii=False, indent=2)


def fluxio_template_load(path, project):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    p = copy.deepcopy(project)
    for k in ("scope", "intent", "checks", "limits"):
        if k in data:
            p[k] = data[k] if not isinstance(p.get(k), dict) else {**p[k], **data[k]}
    return p


def fluxio_project_summary(project):
    """Kratak opis podešavanja za izveštaj (šta je isključeno i zašto)."""
    out = []
    sc, it = project.get("scope", {}), project.get("intent", {})
    if sc.get("exclude"):
        out.append(f"Iz analize su isključeni URL-ovi: {', '.join(sc['exclude'][:6])}{' …' if len(sc['exclude']) > 6 else ''}")
    if sc.get("include"):
        out.append(f"Analizirani su samo URL-ovi: {', '.join(sc['include'][:6])}")
    if sc.get("ignore_params"):
        out.append("URL-ovi sa parametrima (?…) nisu analizirani.")
    if sc.get("respect_robots"):
        out.append("Stranice blokirane u robots.txt nisu analizirane.")
    if it.get("noindex_patterns"):
        out.append(f"Namerno van indeksa (ne računa se kao greška): {', '.join(it['noindex_patterns'][:6])}")
    if it.get("all_noindex_intentional"):
        out.append("Sve stranice sa noindex oznakom smatraju se namerno isključenim.")
    off = [cid for cid, c in project.get("checks", {}).items() if c.get("enabled") is False]
    if off:
        out.append(f"Isključenih provera: {len(off)} (po dogovoru sa klijentom).")
    changed = [k for k, v in project.get("limits", {}).items() if FLUXIO_LIMITS_DEFAULT.get(k) != v]
    if changed:
        out.append("Prilagođeni pragovi: " + ", ".join(f"{FLUXIO_LIMIT_LABELS[k]} = {project['limits'][k]}" for k in changed))
    return out
