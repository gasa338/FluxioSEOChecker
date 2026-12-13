"""fluxIO systems — Google PageSpeed Insights API (Web Vitals: lab + field data)."""
import requests

FLUXIO_PSI_URL = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"

# (dobro_do, loše_od, jedinica)
FLUXIO_VITAL_LIMITS = {
    "LCP": (2500, 4000, "ms"), "FCP": (1800, 3000, "ms"), "TBT": (200, 600, "ms"),
    "INP": (200, 500, "ms"), "FID": (100, 300, "ms"), "CLS": (0.1, 0.25, ""),
}


def fluxio_vital(name, value):
    if value is None:
        return ""
    good, poor, unit = FLUXIO_VITAL_LIMITS[name]
    label = "Dobro" if value <= good else "Potrebno poboljšanje" if value <= poor else "Loše"
    if unit == "ms":
        shown = f"{value / 1000:.2f} s" if name in ("LCP", "FCP") else f"{int(value)} ms"
    else:
        shown = f"{value:.3f}"
    return f"{label} · {shown}"


def fluxio_pagespeed(url, api_key="", strategy="mobile"):
    row = {"URL": url, "Strategija": "Mobilni" if strategy == "mobile" else "Desktop"}
    params = {"url": url, "strategy": strategy, "category": "performance"}
    if api_key:
        params["key"] = api_key
    try:
        r = requests.get(FLUXIO_PSI_URL, params=params, timeout=150)
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        row["Status"] = f"Greška: {e.__class__.__name__}"
        return row
    if "error" in data:
        row["Status"] = "Greška: " + str(data["error"].get("message", ""))[:200]
        return row
    lh = data.get("lighthouseResult", {})
    audits = lh.get("audits", {})
    score = lh.get("categories", {}).get("performance", {}).get("score")
    row["Performanse"] = round(score * 100) if score is not None else ""
    for col, audit, name in (("LCP (lab)", "largest-contentful-paint", "LCP"), ("CLS (lab)", "cumulative-layout-shift", "CLS"),
                             ("TBT (lab)", "total-blocking-time", "TBT"), ("FCP (lab)", "first-contentful-paint", "FCP")):
        row[col] = fluxio_vital(name, audits.get(audit, {}).get("numericValue"))
    metrics = data.get("loadingExperience", {}).get("metrics")
    source = "URL (stvarni korisnici)"
    if not metrics:
        metrics = data.get("originLoadingExperience", {}).get("metrics")
        source = "Ceo domen (origin)"
    if not metrics:
        row["Field izvor"] = "Nema CrUX podataka (premalo poseta)"
    else:
        row["Field izvor"] = source
        for col, key, name, div in (("LCP (field)", "LARGEST_CONTENTFUL_PAINT_MS", "LCP", 1),
                                    ("CLS (field)", "CUMULATIVE_LAYOUT_SHIFT_SCORE", "CLS", 100),
                                    ("INP (field)", "INTERACTION_TO_NEXT_PAINT", "INP", 1),
                                    ("FID (field)", "FIRST_INPUT_DELAY_MS", "FID", 1)):
            p = metrics.get(key, {}).get("percentile")
            row[col] = fluxio_vital(name, p / div) if p is not None else "—"
    row["Status"] = "OK"
    return row
