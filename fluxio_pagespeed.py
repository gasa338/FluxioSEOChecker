"""
fluxIO systems — Google PageSpeed Insights API (Lighthouse + Chrome UX Report). Bez GUI-ja.

Jedan test = jedna stranica × jedan uređaj (mobilni/desktop). Test izvršavaju Google serveri (15–60 s), ne ovaj
računar — zato se pokreće POSEBNO od osnovne analize (kontrolna tabla „PageSpeed“) i samo za izabrane stranice.

Red rezultata (fx["vitals"]) — vidljive kolone su u fluxio_core.FLUXIO_COLUMNS["vitals"], a skrivena polja (_…) koriste
kontrolna tabla i izveštaji:
  Performanse / Pristupačnost / Najbolje prakse / SEO (Lighthouse) 0–100, LCP/CLS/TBT/FCP/Speed Index (lab),
  LCP/CLS/INP/FID (stvarni korisnici, CrUX), CWV ocena (Prolazi / Ne prolazi / Nema podataka),
  _opps   [{id, title, desc, ms, kb, score}]   — preporuke sa procenom uštede (sortirano po uštedi)
  _fails  {kategorija: [{id, title}]}         — neispunjene provere pristupačnosti / najboljih praksi / SEO
  _metrics {LCP, CLS, TBT, FCP, SI} (sirove vrednosti), _field {LCP, CLS, INP} (p75), _shot (JPEG data URI),
  _lcp_el (HTML LCP elementa), _lh (verzija Lighthouse-a), _tested (ISO vreme)
"""
import datetime
import re
import time

import requests

FLUXIO_PSI_URL = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
FLUXIO_PSI_KEY_URL = "https://developers.google.com/speed/docs/insights/v5/get-started#APIKey"
FLUXIO_PSI_CATS = {"performance": "Performanse", "accessibility": "Pristupačnost",
                   "best-practices": "Najbolje prakse", "seo": "SEO (Lighthouse)"}
FLUXIO_PSI_LOCALE = "sr-Latn"          # naslovi preporuka na srpskom (latinica)

# (dobro_do, loše_od, jedinica)
FLUXIO_VITAL_LIMITS = {
    "LCP": (2500, 4000, "ms"), "FCP": (1800, 3000, "ms"), "TBT": (200, 600, "ms"), "SI": (3400, 5800, "ms"),
    "INP": (200, 500, "ms"), "FID": (100, 300, "ms"), "CLS": (0.1, 0.25, ""),
}
FLUXIO_RETRY_CODES = {429, 500, 502, 503, 504}


def fluxio_vital(name, value):
    if value is None:
        return ""
    good, poor, unit = FLUXIO_VITAL_LIMITS[name]
    label = "Dobro" if value <= good else "Potrebno poboljšanje" if value <= poor else "Loše"
    if unit == "ms":
        shown = f"{value / 1000:.2f} s" if name in ("LCP", "FCP", "SI") else f"{int(value)} ms"
    else:
        shown = f"{value:.3f}"
    return f"{label} · {shown}"


def fluxio_vital_level(name, value):
    """'good' / 'ni' / 'poor' / None."""
    if value is None:
        return None
    good, poor, _ = FLUXIO_VITAL_LIMITS[name]
    return "good" if value <= good else "ni" if value <= poor else "poor"


def fluxio_clean(text):
    """Lighthouse opisi su u markdown-u: [tekst](link) → tekst; `kod` → kod."""
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text or "")
    return text.replace("`", "").strip()


def fluxio_psi_request(url, api_key, strategy, categories, timeout=150, retries=2, stop=lambda: False):
    params = [("url", url), ("strategy", strategy), ("locale", FLUXIO_PSI_LOCALE)]
    params += [("category", c) for c in categories]
    if api_key:
        params.append(("key", api_key))
    last = None
    for attempt in range(retries + 1):
        r = requests.get(FLUXIO_PSI_URL, params=params, timeout=timeout)
        if r.status_code not in FLUXIO_RETRY_CODES or attempt == retries:
            return r
        if r.status_code == 429 and ("per day" in r.text or not api_key):
            return r                                            # dnevna kvota / bez ključa — čekanje ne pomaže
        last = r
        wait = (10, 30)[min(attempt, 1)]                        # Google ograničenje (kvota) ili privremena greška
        for _ in range(wait * 2):
            if stop():
                return last
            time.sleep(0.5)
    return last


def fluxio_pagespeed(url, api_key="", strategy="mobile", categories=tuple(FLUXIO_PSI_CATS), stop=lambda: False):
    row = {"URL": url, "Strategija": "Mobilni" if strategy == "mobile" else "Desktop",
           "_tested": datetime.datetime.now().isoformat(timespec="seconds")}
    cats = [c for c in categories if c in FLUXIO_PSI_CATS] or ["performance"]
    if "performance" not in cats:
        cats.insert(0, "performance")
    try:
        r = fluxio_psi_request(url, api_key, strategy, cats, stop=stop)
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        row["Status"] = f"Greška: {e.__class__.__name__}"
        return row
    if "error" in data:
        msg = str(data["error"].get("message", ""))
        code = data["error"].get("code")
        key_problem = fluxio_key_error(data["error"])
        if key_problem:
            msg = key_problem
        elif code == 429 or "quota" in msg.lower():
            msg = "Google je ograničio broj testova (kvota). Unesite besplatan API ključ ili smanjite broj paralelnih testova."
        elif "FAILED_DOCUMENT_REQUEST" in msg or "ERRORED_DOCUMENT_REQUEST" in msg:
            msg = "Google nije uspeo da učita stranicu (sajt blokira Google/Lighthouse, greška servera ili istek vremena)."
        row["Status"] = "Greška: " + msg[:220]
        return row
    return fluxio_psi_parse(data, row)


def fluxio_key_error(err):
    """Greška vezana za API ključ → poruka za korisnika (None ako nije problem sa ključem)."""
    msg = str(err.get("message", "")).lower()
    reasons = " ".join(str(d.get("reason", "")) for d in err.get("details", []) if isinstance(d, dict)).upper()
    if "api key not valid" in msg or "API_KEY_INVALID" in reasons:
        return "Ključ nije ispravan — kopirajte ga ponovo iz Google Cloud Console (Uputstvo, korak 4)."
    if "has not been used" in msg or "is disabled" in msg or "SERVICE_DISABLED" in reasons:
        return ("PageSpeed Insights API nije uključen u Google projektu ovog ključa — uključite ga (Uputstvo, korak 3) "
                "i sačekajte 1–2 minuta.")
    if "blocked" in msg or "API_KEY_SERVICE_BLOCKED" in reasons or "API_KEY_HTTP_REFERRER_BLOCKED" in reasons \
            or "API_KEY_IP_ADDRESS_BLOCKED" in reasons:
        return ("Ključ nije dozvoljen za PageSpeed Insights API — u ograničenjima ključa označite PageSpeed Insights API, "
                "a „Application restrictions“ postavite na None (Uputstvo, korak 5).")
    return None


def fluxio_psi_check_key(api_key, timeout=25):
    """Brza provera ključa bez pravog testa: zahtev sa namerno neispravnim URL-om. Google odmah odbije neispravan ključ /
    neuključen API; ispravan ključ dobija grešku samo za URL. Vraća (ok: bool|None, poruka)."""
    api_key = (api_key or "").strip()
    if not api_key:
        return False, "Unesite API ključ."
    try:
        r = requests.get(FLUXIO_PSI_URL, params={"url": "fluxio-provera-kljuca", "key": api_key}, timeout=timeout)
        data = r.json()
    except requests.Timeout:
        return True, "Ključ je prihvaćen (Google je počeo obradu)."
    except (requests.RequestException, ValueError) as e:
        return None, f"Provera nije uspela (mreža): {e.__class__.__name__}. Proverite internet vezu."
    err = data.get("error") if isinstance(data, dict) else None
    if not err:
        return True, "Ključ je ispravan."
    problem = fluxio_key_error(err)
    if problem:
        return False, problem
    if err.get("code") == 429:
        if "per day" in str(err.get("message", "")):
            return True, "Ključ je ispravan, ali je današnji limit testova potrošen — obnavlja se sutra."
        return True, "Ključ je ispravan (trenutno previše zahteva — sačekajte minut pre testa)."
    return True, "Ključ je ispravan i PageSpeed Insights API je uključen."


def fluxio_psi_parse(data, row):
    """Odgovor PSI API-ja (ili {"lighthouseResult": lhr}) → red rezultata."""
    lh = data.get("lighthouseResult", {})
    audits = lh.get("audits", {})
    categories_res = lh.get("categories", {})
    row["_lh"] = lh.get("lighthouseVersion", "")
    for cid, col in FLUXIO_PSI_CATS.items():
        score = categories_res.get(cid, {}).get("score")
        row[col] = round(score * 100) if score is not None else ""
    metrics = {}
    for col, audit, name in (("LCP (lab)", "largest-contentful-paint", "LCP"), ("CLS (lab)", "cumulative-layout-shift", "CLS"),
                             ("TBT (lab)", "total-blocking-time", "TBT"), ("FCP (lab)", "first-contentful-paint", "FCP"),
                             ("Speed Index", "speed-index", "SI")):
        v = audits.get(audit, {}).get("numericValue")
        metrics[name] = v
        row[col] = fluxio_vital(name, v)
    row["_metrics"] = metrics

    # Stvarni korisnici (CrUX): prvo URL, pa ceo domen
    field_src = data.get("loadingExperience", {})
    source = "URL (stvarni korisnici)"
    if not field_src.get("metrics"):
        field_src = data.get("originLoadingExperience", {})
        source = "Ceo domen (origin)"
    fm = field_src.get("metrics") or {}
    field = {}
    if not fm:
        row["Field izvor"] = "Nema CrUX podataka (premalo poseta)"
    else:
        row["Field izvor"] = source
        for col, key, name, div in (("LCP (field)", "LARGEST_CONTENTFUL_PAINT_MS", "LCP", 1),
                                    ("CLS (field)", "CUMULATIVE_LAYOUT_SHIFT_SCORE", "CLS", 100),
                                    ("INP (field)", "INTERACTION_TO_NEXT_PAINT", "INP", 1),
                                    ("FID (field)", "FIRST_INPUT_DELAY_MS", "FID", 1)):
            p = fm.get(key, {}).get("percentile")
            field[name] = p / div if p is not None else None
            row[col] = fluxio_vital(name, field[name]) if p is not None else "—"
    row["_field"] = field
    core = [fluxio_vital_level(n, field.get(n)) for n in ("LCP", "CLS", "INP")]
    if not fm or core[0] is None:
        row["CWV ocena"] = "Nema podataka"
    else:
        row["CWV ocena"] = "Prolazi" if all(c in ("good", None) for c in core) and core[0] == "good" else "Ne prolazi"

    # Preporuke (uštede) — klasične „opportunity“ provere i novi Lighthouse „insights“
    perf_ids = [ref["id"] for ref in categories_res.get("performance", {}).get("auditRefs", [])
                if ref.get("group") not in ("metrics", "hidden")]
    opps = []
    for aid in perf_ids:
        au = audits.get(aid) or {}
        score = au.get("score")
        mode = au.get("scoreDisplayMode", "")
        if mode in ("notApplicable", "manual", "error") or (score is not None and score >= 0.9):
            continue
        det = au.get("details") or {}
        items = det.get("items") if isinstance(det.get("items"), list) else []
        ms = det.get("overallSavingsMs") or 0
        saved = det.get("overallSavingsBytes") or (det.get("debugData") or {}).get("wastedBytes") \
            or sum(it.get("wastedBytes") or 0 for it in items if isinstance(it, dict))
        kb = (saved or 0) / 1024
        ms_sav = au.get("metricSavings") if isinstance(au.get("metricSavings"), dict) else {}
        ms = max(ms, max((v for k, v in ms_sav.items() if k != "CLS" and isinstance(v, (int, float))), default=0))
        if score is None and not ms and not kb:
            continue                                            # informativno, bez nalaza
        urls = [it["url"] for it in items if isinstance(it, dict) and isinstance(it.get("url"), str)
                and it["url"].startswith("http")][:5]
        opps.append({"id": aid, "title": fluxio_clean(au.get("title", aid)), "desc": fluxio_clean(au.get("description", ""))[:400],
                     "ms": round(ms), "kb": round(kb), "score": score, "value": fluxio_clean(au.get("displayValue", "")),
                     "urls": urls})
    opps.sort(key=lambda o: (-(o["ms"] or 0), -(o["kb"] or 0), o["score"] if o["score"] is not None else 1))
    row["_opps"] = opps[:25]

    # Neispunjene provere ostalih kategorija (za tehničku specifikaciju)
    fails = {}
    for cid in ("accessibility", "best-practices", "seo"):
        for ref in categories_res.get(cid, {}).get("auditRefs", []):
            au = audits.get(ref["id"]) or {}
            if au.get("scoreDisplayMode") in ("binary", "numeric", "metricSavings") and au.get("score") is not None \
                    and au["score"] < 1 and ref.get("weight", 0) > 0:
                fails.setdefault(cid, []).append({"id": ref["id"], "title": fluxio_clean(au.get("title", ref["id"]))})
    row["_fails"] = fails
    snippet = ""
    for aid in ("lcp-breakdown-insight", "largest-contentful-paint-element"):       # Lighthouse 12+ / starije verzije
        for it in (audits.get(aid, {}).get("details", {}).get("items") or []):
            if not isinstance(it, dict):
                continue
            node = it if it.get("type") == "node" else it.get("node") or ((it.get("items") or [{}])[0] or {}).get("node")
            if isinstance(node, dict) and node.get("snippet"):
                snippet = node["snippet"]
                break
        if snippet:
            break
    row["_lcp_el"] = snippet[:300]
    shot = audits.get("final-screenshot", {}).get("details", {}).get("data", "")
    row["_shot"] = shot if shot.startswith("data:image") and len(shot) < 400_000 else ""
    row["Status"] = "OK"
    return row


# ---------------------------------------------------------------------------
# Izbor stranica za test
# ---------------------------------------------------------------------------

def fluxio_psi_candidates(pages):
    """Stranice pogodne za PageSpeed: HTML, status 200 (indeksabilne prvo). pages = lista p (fx['pages'] vrednosti)."""
    out = []
    for p in pages:
        m = (p.get("meta") or [{}])[0]
        if m.get("Status") == 200 and m.get("Platforma"):
            out.append({"url": p["url"], "inlinks": m.get("Inlinkovi") or 0, "title": m.get("Title") or "",
                        "indexable": m.get("Indeksabilnost") == "Indeksabilna"})
    return out


def fluxio_psi_section(url):
    from urllib.parse import urlparse
    parts = [x for x in urlparse(url).path.split("/") if x]
    return parts[0].lower() if parts else ""


def fluxio_psi_pick(pages, n, mode="auto"):
    """mode 'auto' — najvažnije: početna, pa po jedna najpovezanija stranica iz svake sekcije sajta (/blog, /proizvodi…
    — obično isti šablon), pa najpovezanije ostale; 'first' — prvih N redom analize."""
    cands = fluxio_psi_candidates(pages)
    if mode == "first":
        return [c["url"] for c in cands[:n]]
    from urllib.parse import urlparse
    cands.sort(key=lambda c: (not c["indexable"], -c["inlinks"], urlparse(c["url"]).path.count("/"), len(c["url"])))
    picked, seen_sections = [], set()
    for c in cands:                                             # početna
        if urlparse(c["url"]).path in ("", "/") and c["url"] not in picked:
            picked.append(c["url"])
    for c in cands:                                             # po jedna iz svake sekcije
        sec = fluxio_psi_section(c["url"])
        if sec and sec not in seen_sections and c["url"] not in picked:
            seen_sections.add(sec)
            picked.append(c["url"])
    for c in cands:                                             # ostatak po povezanosti
        if c["url"] not in picked:
            picked.append(c["url"])
    return picked[:n]
