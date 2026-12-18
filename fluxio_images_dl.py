"""
fluxIO systems — PREUZIMANJE SLIKA sa sajta (backup). Bez GUI-ja.

Dva rasporeda:
  "pages" — po stranicama: <folder>/<001-naziv-stranice>/<slika>   (ista slika na više stranica → u svakom folderu)
  "flat"  — sve u jedan folder: <folder>/<slika>                    (svaka slika samo jednom)
Uvek se upisuje i <folder>/slike.csv: fajl, URL slike, stranica(e), tip, ALT, veličina, status preuzimanja.

Izvor: redovi modula Slike (p["images"]) — <img>, <picture>/srcset, pozadinske slike (CSS, inline, data-*), poster…
Inline data: URI slike se upisuju kao fajl (dekodiraju se), bez mrežnog zahteva.
"""
import base64
import csv
import hashlib
import mimetypes
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import unquote, urlparse

import requests

FLUXIO_IMG_EXT = {"image/jpeg": ".jpg", "image/jpg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/avif": ".avif",
                  "image/gif": ".gif", "image/svg+xml": ".svg", "image/x-icon": ".ico", "image/vnd.microsoft.icon": ".ico",
                  "image/bmp": ".bmp", "image/tiff": ".tif"}
FLUXIO_KNOWN_EXT = {".jpg", ".jpeg", ".png", ".webp", ".avif", ".gif", ".svg", ".ico", ".bmp", ".tif", ".tiff"}
FLUXIO_MAX_IMG = 60 * 1024 * 1024          # zaštita: ne preuzimaj fajlove veće od 60 MB


def fluxio_slug(text, maxlen=60):
    text = unquote(text).lower()
    text = re.sub(r"[čć]", "c", text)
    text = text.replace("š", "s").replace("ž", "z").replace("đ", "dj")
    text = re.sub(r"[^a-z0-9._-]+", "-", text).strip("-.")
    return text[:maxlen].strip("-.") or "slika"


def fluxio_page_folder(url, index):
    p = urlparse(url)
    path = p.path.strip("/") or "pocetna"
    name = fluxio_slug(path.replace("/", "-") + (("-" + p.query) if p.query else ""), 70)
    return f"{index:03d}-{name}"


def fluxio_file_name(img_url):
    """Ime fajla iz URL-a (bez parametara); ekstenzija se dopuni posle preuzimanja ako je nema."""
    if img_url.startswith("data:"):
        mime = img_url[5:].split(";")[0].split(",")[0]
        return "inline-" + hashlib.md5(img_url.encode()).hexdigest()[:10] + FLUXIO_IMG_EXT.get(mime, ".bin")
    base = os.path.basename(urlparse(img_url).path) or "slika"
    stem, ext = os.path.splitext(base)
    return fluxio_slug(stem, 80) + (ext.lower() if ext.lower() in FLUXIO_KNOWN_EXT else "")


def fluxio_unique(name, used):
    """Ime koje se još ne koristi u istom folderu (slika.jpg, slika-2.jpg…)."""
    stem, ext = os.path.splitext(name)
    cand, n = name, 1
    while cand.lower() in used:
        n += 1
        cand = f"{stem}-{n}{ext}"
    used.add(cand.lower())
    return cand


def fluxio_image_rows(pages, include_bg=True, include_icons=True):
    """Sve slike iz analize: [(stranica, url_slike, red)] — bez neispravnih (nema src)."""
    out = []
    for p in pages:
        for r in p.get("images", []):
            u = (r.get("Slika") or "").strip()
            if not u or u.startswith("(") or not (u.startswith(("http://", "https://", "data:image"))):
                continue
            tip = str(r.get("Tip", ""))
            if not include_bg and tip.startswith("Pozadina"):      # Pozadina (inline style / CSS fajl / <style> / data-*)
                continue
            if not include_icons and (str(r.get("Format", "")) in ("ICO", "SVG")):
                continue
            out.append((p["url"], u, r))
    return out


def fluxio_plan(rows, mode, root):
    """Plan preuzimanja: [{url, files:[apsolutne putanje], pages:[...], row}] — jedno preuzimanje po URL-u slike."""
    plan, by_url = [], {}
    used = {}
    page_idx = {}
    for page, url, row in rows:
        if mode == "pages":
            if page not in page_idx:
                page_idx[page] = fluxio_page_folder(page, len(page_idx) + 1)
            folder = os.path.join(root, page_idx[page])
        else:
            folder = root
        item = by_url.get(url)
        if item is None:
            item = {"url": url, "files": [], "pages": [], "row": row}
            by_url[url] = item
            plan.append(item)
        if page not in item["pages"]:
            item["pages"].append(page)
        if mode == "flat" and item["files"]:
            continue                               # u jednom folderu svaka slika samo jednom
        if mode == "pages" and any(os.path.dirname(f) == folder for f in item["files"]):
            continue
        names = used.setdefault(folder, set())
        item["files"].append(os.path.join(folder, fluxio_unique(fluxio_file_name(url), names)))
    return plan


def fluxio_fetch(session, url, page=""):
    """(bytes, content-type) — data: URI se dekodira lokalno. page = stranica na kojoj je slika (Referer — bez njega
    sajtovi sa zaštitom od hotlinkovanja vraćaju 403; vidi fluxio_core.fluxio_get_asset)."""
    if url.startswith("data:"):
        head, _, data = url.partition(",")
        mime = head[5:].split(";")[0]
        raw = base64.b64decode(data) if ";base64" in head else unquote(data).encode("utf-8")
        return raw, mime
    from fluxio_core import fluxio_get_asset
    r = fluxio_get_asset(session, url, page, True, timeout=30, stream=True)
    r.raise_for_status()
    chunks, size = [], 0
    for chunk in r.iter_content(65536):
        size += len(chunk)
        if size > FLUXIO_MAX_IMG:
            r.close()
            raise ValueError("fajl veći od 60 MB")
        chunks.append(chunk)
    return b"".join(chunks), r.headers.get("Content-Type", "").split(";")[0].strip().lower()


def fluxio_download(plan, root, session, threads=6, on_progress=lambda i, n, u: None, stop=lambda: False):
    """Preuzima plan (paralelno). Vraća {'ok', 'failed', 'bytes', 'csv', 'root'} i upisuje slike.csv."""
    os.makedirs(root, exist_ok=True)
    lock = threading.Lock()
    results, done = [], [0]

    def one(item):
        if stop():
            return item, "zaustavljeno", 0, []
        try:
            data, ctype = fluxio_fetch(session, item["url"], item["pages"][0] if item["pages"] else "")
        except (requests.RequestException, ValueError, OSError) as e:
            code = getattr(getattr(e, "response", None), "status_code", None)
            return item, f"Greška: {code or e.__class__.__name__}", 0, []
        written = []
        for path in item["files"]:
            if not os.path.splitext(path)[1]:
                path += FLUXIO_IMG_EXT.get(ctype) or mimetypes.guess_extension(ctype or "") or ".bin"
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
            written.append(path)
        return item, "OK", len(data), written

    with ThreadPoolExecutor(max_workers=max(1, threads)) as ex:
        futures = [ex.submit(one, it) for it in plan]
        for fut in as_completed(futures):
            item, status, size, written = fut.result()
            with lock:
                done[0] += 1
                results.append((item, status, size, written))
            on_progress(done[0], len(plan), item["url"])
    csv_path = os.path.join(root, "slike.csv")
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Fajl", "URL slike", "Stranice", "Tip", "ALT", "Veličina (KB)", "Status"])
        for item, status, size, written in sorted(results, key=lambda x: x[0]["url"]):
            files = written or item["files"]
            for path in files:
                w.writerow([os.path.relpath(path, root), item["url"][:500], " | ".join(item["pages"]),
                            item["row"].get("Tip", ""), item["row"].get("ALT", ""), round(size / 1024, 1) if size else "", status])
    ok = sum(1 for _, s, _, _ in results if s == "OK")
    return {"ok": ok, "failed": sum(1 for _, s, _, _ in results if s.startswith("Greška")), "stopped": stop(),
            "bytes": sum(sz for _, _, sz, _ in results), "csv": csv_path, "root": root, "total": len(plan)}
