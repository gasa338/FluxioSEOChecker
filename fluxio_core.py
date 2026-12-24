"""
fluxIO systems — Technical SEO Checker
Jezgro analize: preuzimanje, HEAD/BODY, slike (i pozadinske), asseti, robots.txt, sitemap, Schema.org.
Radi za bilo koju platformu (WordPress, Shopify, Joomla, Drupal, custom, SPA…). Bez GUI-ja.
"""
import gzip
import html as htmlmod
import io
import json
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urldefrag, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from fluxio_config import FLUXIO_VERSION

try:
    from PIL import Image
    FLUXIO_HAS_PIL = True
except ImportError:
    FLUXIO_HAS_PIL = False

try:
    import lxml  # noqa: F401
    FLUXIO_PARSER = "lxml"
except ImportError:
    FLUXIO_PARSER = "html.parser"

fluxio_log = logging.getLogger("fluxio")

FLUXIO_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 FluxioSEOChecker/1.1")
FLUXIO_USER_AGENTS = {
    "Chrome (desktop)": FLUXIO_UA,
    "Googlebot Smartphone": ("Mozilla/5.0 (Linux; Android 6.0.1; Nexus 5X Build/MMB29P) AppleWebKit/537.36 "
                             "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36 "
                             "(compatible; Googlebot/2.1; +http://www.google.com/bot.html)"),
    "Googlebot Desktop": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    "fluxIO bot": f"FluxioSEOChecker/{FLUXIO_VERSION}",
}
FLUXIO_TIMEOUT = 20
FLUXIO_AI_BOTS = ["GPTBot", "PerplexityBot", "ClaudeBot", "anthropic-ai", "CCBot", "Google-Extended"]
FLUXIO_IMG_WARN_KB = 150
FLUXIO_IMG_CRIT_KB = 300
FLUXIO_LIMITS = {"title_min": 30, "title_max": 60, "desc_min": 70, "desc_max": 155, "h1_max": 70,
                 "img_warn_kb": 150, "img_crit_kb": 300, "slow_ms": 1500, "thin_words": 300, "heavy_page_kb": 3072}
FLUXIO_ASSET_LIMITS_KB = {"JS": 250, "CSS": 150, "Font": 150}

# Redosled listova u Excel izvozu: (ključ podataka, naziv)
FLUXIO_SHEETS = [
    ("meta", "Meta pregled"), ("structure", "Struktura stranice"), ("all_meta", "Svi meta tagovi"),
    ("headings", "H tagovi"), ("paragraphs", "Paragrafi"), ("links", "Linkovi"), ("images", "Slike"),
    ("assets", "Asseti"), ("robots", "Robots.txt"), ("schema", "Schema"), ("vitals", "Web Vitals"),
]

FLUXIO_COLUMNS = {
    "meta": ["URL", "Status", "Redirect", "TTFB (ms)", "Vreme (ms)", "Indeksabilnost", "Platforma", "HTTPS", "Kompresija",
             "HTML (KB)", "Težina stranice (KB)", "Broj zahteva", "Inlinkovi",
             "Title", "Title dužina", "Title status", "Meta description", "Description dužina",
             "Description status", "Canonical", "Canonical status", "Robots meta", "X-Robots-Tag", "og:title",
             "og:description", "og:image", "Lang", "Charset", "Viewport", "H1 broj", "Broj reči", "Problemi"],
    "structure": ["URL", "Oblast", "Nivo", "Naslov", "Paragrafa", "Reči ispod"],
    "all_meta": ["URL", "Tag", "Atribut", "Ključ", "Vrednost"],
    "headings": ["URL", "Oblast", "Tag", "Redosled", "Tekst", "Dužina", "Status"],
    "paragraphs": ["URL", "Oblast", "Pod naslovom", "Tekst", "Znakova", "Reči", "Status"],
    "links": ["URL", "Href", "Tip", "Oblast", "Anchor tekst", "Rel", "Nofollow", "Target", "Status"],
    "images": ["URL", "Tip", "Slika", "ALT", "ALT status", "HTTP status", "Veličina (KB)", "Veličina status",
               "Format", "Optimizovan", "Lazy loading", "Width/Height atributi", "Stvarne dimenzije",
               "Izvor", "Napomena"],
    "assets": ["URL", "Tip", "Asset", "Host", "Pozicija", "Učitavanje", "HTTP status", "Veličina (KB)",
               "Content-Type", "Keširanje", "Kompresija", "Status"],
    "robots": ["URL", "Domen", "robots.txt status", "Sitemap URL-ovi", "Googlebot"] + FLUXIO_AI_BOTS + ["Blokirani resursi"],
    "schema": ["URL", "Format", "@type", "Polja", "Nedostaju (obavezna)", "Nedostaju (preporučena)", "Status"],
    "vitals": ["URL", "Strategija", "Performanse", "Pristupačnost", "Najbolje prakse", "SEO (Lighthouse)", "CWV ocena",
               "LCP (lab)", "CLS (lab)", "TBT (lab)", "FCP (lab)", "Speed Index",
               "LCP (field)", "CLS (field)", "INP (field)", "FID (field)", "Field izvor", "Status"],
}

FLUXIO_STATUS_COLS = {
    "Status", "Indeksabilnost", "Title status", "Description status", "Canonical status", "ALT status",
    "HTTP status", "Veličina status", "Optimizovan", "robots.txt status", "Googlebot", "Blokirani resursi",
    "Performanse", "Pristupačnost", "Najbolje prakse", "SEO (Lighthouse)", "CWV ocena", "Speed Index", "LCP (lab)", "CLS (lab)", "TBT (lab)", "FCP (lab)", "LCP (field)", "CLS (field)",
    "INP (field)", "FID (field)", "HTTPS", "Kompresija", "Keširanje", "Rezultat", "Učitavanje", "Prioritet", "Ocena odziva", "Nivo",
    *FLUXIO_AI_BOTS,
}

FLUXIO_LEVEL_KEYS = [
    ("success", ("ok", "da", "self", "dozvoljen", "indeksabilna", "dobro", "gzip", "br", "zstd", "deflate", "async", "defer", "neblokirajuće")),
    ("warning", ("upozorenje", "prazan", "generički", "predugačak", "prekratak", "različit", "delimično",
                 "kratak", "nema canonical", "potrebno poboljšanje", "blokira renderovanje")),
    ("error", ("greška", "nema", "ne-indeksabilna", "blokiran", "kritično", "ne ", "loše")),
    ("info", ("info", "zabranjen", "preko")),
]

FLUXIO_GENERIC_ALT = {"image", "img", "slika", "photo", "foto", "fotografija", "picture", "pic", "logo",
                      "banner", "untitled", "bez naziva", "default", "placeholder", "thumbnail", "icon", "ikona"}
FLUXIO_GENERIC_ANCHOR = {"klikni ovde", "kliknite ovde", "ovde", "više", "saznaj više", "pročitaj više",
                         "detaljnije", "click here", "here", "more", "read more", "learn more", "link", "opširnije"}
FLUXIO_FORMATS = {"image/webp": "WebP", "image/avif": "AVIF", "image/jpeg": "JPEG", "image/jpg": "JPEG",
                  "image/png": "PNG", "image/gif": "GIF", "image/svg+xml": "SVG", "image/x-icon": "ICO",
                  "image/vnd.microsoft.icon": "ICO", "image/bmp": "BMP", "image/tiff": "TIFF"}
FLUXIO_EXT_FORMATS = {"webp": "WebP", "avif": "AVIF", "jpg": "JPEG", "jpeg": "JPEG", "png": "PNG",
                      "gif": "GIF", "svg": "SVG", "ico": "ICO", "bmp": "BMP"}
FLUXIO_IMG_EXT_RE = re.compile(r"\.(jpe?g|png|webp|avif|gif|svg|bmp|ico)(\?|#|$)", re.I)

FLUXIO_SCHEMA_RULES = {
    "Article": (["headline"], ["image", "datePublished", "author", "dateModified"]),
    "Product": (["name"], ["image", "offers", "aggregateRating", "review", "description", "brand"]),
    "Organization": (["name"], ["url", "logo", "sameAs", "contactPoint"]),
    "BreadcrumbList": (["itemListElement"], []),
    "FAQPage": (["mainEntity"], []),
    "Event": (["name", "startDate", "location"], ["endDate", "image", "description", "offers", "eventStatus", "organizer"]),
}
FLUXIO_SCHEMA_ALIAS = {
    "NewsArticle": "Article", "BlogPosting": "Article", "TechArticle": "Article", "Report": "Article",
    "ScholarlyArticle": "Article", "Corporation": "Organization", "LocalBusiness": "Organization",
    "Restaurant": "Organization", "Store": "Organization", "NGO": "Organization",
    "EducationalOrganization": "Organization", "MedicalOrganization": "Organization",
    "MusicEvent": "Event", "BusinessEvent": "Event", "SportsEvent": "Event", "EducationEvent": "Event",
}

FLUXIO_HEADER_TOKENS = {"header", "site-header", "masthead", "main-header", "top-header", "header-wrapper",
                        "elementor-location-header", "navbar", "topbar", "shopify-section-header", "page-header-wrapper"}
FLUXIO_FOOTER_TOKENS = {"footer", "site-footer", "colophon", "main-footer", "footer-wrapper",
                        "elementor-location-footer", "shopify-section-footer"}
FLUXIO_MAIN_TOKENS = {"main", "content", "site-content", "main-content", "primary", "maincontent",
                      "elementor-location-single", "mainwrapper"}

FLUXIO_PLATFORMS = [
    ("WordPress", [r"/wp-content/", r"/wp-includes/", r'content="WordPress']),
    ("Shopify", [r"cdn\.shopify\.com", r"Shopify\.theme", r"myshopify\.com"]),
    ("Wix", [r"static\.wixstatic\.com", r"_wixCssImports", r"wix-bolt"]),
    ("Squarespace", [r"static1\.squarespace\.com", r"Squarespace\.Constants"]),
    ("Webflow", [r"data-wf-page", r"webflow\.js", r"assets\.website-files\.com"]),
    ("Joomla", [r'content="Joomla', r"/media/jui/", r"/media/system/js/"]),
    ("Drupal", [r'content="Drupal', r"/sites/default/files/", r"drupal-settings-json"]),
    ("Magento", [r"Magento_", r"/static/version\d+/", r"mage/cookies"]),
    ("PrestaShop", [r"prestashop", r"/modules/ps_"]),
    ("OpenCart", [r"catalog/view/theme", r"route=common/home"]),
    ("Ghost", [r'content="Ghost']),
    ("HubSpot CMS", [r"hs-scripts\.com", r"hubspot\.net/hub"]),
    ("Next.js", [r"/_next/static/", r'id="__next"']),
    ("Nuxt", [r"/_nuxt/", r'id="__nuxt"']),
    ("Gatsby", [r'id="___gatsby"']),
    ("Angular", [r"ng-version="]),
    ("Laravel", [r"laravel_session"]),
]
FLUXIO_SPA_RE = re.compile(r'<div[^>]+id="(root|app|__next|__nuxt|___gatsby)"[^>]*>\s*</div>', re.I)

FLUXIO_CSS_URL_RE = re.compile(r"url\(\s*['\"]?([^'\")]+?)['\"]?\s*\)", re.I)
FLUXIO_CSS_BG_RE = re.compile(r"background(?:-image)?\s*:([^;}]*)", re.I)
FLUXIO_BG_ATTRS = ("data-bg", "data-background", "data-background-image", "data-bg-src", "data-bgset", "data-image-src")


# ---------------------------------------------------------------------------
# Pomoćne funkcije
# ---------------------------------------------------------------------------

def fluxio_session(user_agent=None):
    """Sesija čiji zahtevi prolaze kroz kapiju domena (fluxio_polite): ograničen broj istovremenih zahteva,
    pauza i automatsko usporavanje kad server javi preopterećenje — analiza ne sme da obori sajt."""
    from fluxio_polite import FluxioSession
    s = FluxioSession()
    s.headers.update({"User-Agent": user_agent or FLUXIO_UA,
                      "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                      "Accept-Language": "sr,en;q=0.8"})
    adapter = requests.adapters.HTTPAdapter(pool_connections=30, pool_maxsize=60, max_retries=1)
    s.mount("http://", adapter)
    s.mount("https://", adapter)
    return s


def fluxio_text(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()


def fluxio_words(text):
    return len(re.findall(r"\w+", text))


def fluxio_base(url):
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"


def fluxio_host(url):
    h = urlparse(url).netloc.lower().split(":")[0]
    return h[4:] if h.startswith("www.") else h


def fluxio_path(url):
    p = urlparse(url)
    return (p.path or "/") + (("?" + p.query) if p.query else "")


def fluxio_url_key(url):
    """Normalizovan ključ URL-a za poređenje (bez fragmenta, bez završne kose crte)."""
    u = urldefrag(url)[0]
    p = urlparse(u)
    return f"{p.scheme}://{p.netloc.lower()}{(p.path or '/').rstrip('/') or '/'}{('?' + p.query) if p.query else ''}"


def fluxio_level(value, col=""):
    """success / warning / error / info / None — koristi i GUI, Excel i izveštaj."""
    s = str(value).strip().lower()
    if not s:
        return None
    if col == "Rezultat":                       # kvalitet izrade: Prošlo / Delimično / Nije prošlo / Nije primenljivo
        return ("success" if s.startswith("prošlo") else "warning" if s.startswith("delimično")
                else "error" if s.startswith("nije prošlo") else None)
    if col == "CWV ocena":
        return "success" if s == "prolazi" else "error" if s == "ne prolazi" else None
    if col in ("Performanse", "Pristupačnost", "Najbolje prakse", "SEO (Lighthouse)") and s.isdigit():
        n = int(s)
        return "success" if n >= 90 else "warning" if n >= 50 else "error"
    if s.isdigit():
        n = int(s)
        return "success" if 200 <= n < 300 else "warning" if 300 <= n < 400 else "error"
    for level, keys in FLUXIO_LEVEL_KEYS:
        if s.startswith(keys):
            return level
    return None


def fluxio_normalize_input(lines):
    out, seen = [], set()
    for line in lines:
        u = str(line).strip().strip('"').strip()
        if not u or u.startswith("#"):
            continue
        if not re.match(r"^https?://", u, re.I):
            if "." not in u or " " in u:
                continue
            u = "https://" + u
        u = urldefrag(u)[0]
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def fluxio_read_url_file(path):
    if path.lower().endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
        found = []
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                for v in row:
                    if isinstance(v, str):
                        found += re.findall(r"https?://[^\s\"'<>,;]+", v)
        return fluxio_normalize_input(found)
    with open(path, "r", encoding="utf-8-sig", errors="ignore") as f:
        text = f.read()
    urls = re.findall(r"https?://[^\s\"'<>,;]+", text)
    return fluxio_normalize_input(urls or text.splitlines())


FLUXIO_BLOCK_TAGS = {"p", "div", "li", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "header",
                     "footer", "main", "nav", "aside", "blockquote", "figcaption", "dt", "dd", "label", "button", "summary",
                     "caption", "form", "ul", "ol", "table", "tr", "figure", "address", "pre", "option", "body"}
FLUXIO_SKIP_TEXT = {"script", "style", "noscript", "template", "svg", "head", "title", "iframe", "object"}
FLUXIO_CONTENT_MAX = 2500           # najviše blokova po stranici
FLUXIO_BLOCK_MAX = 3000             # najviše znakova po bloku


def fluxio_content_blocks(body):
    """Sav vidljiv tekst stranice po blokovima, redom kao u HTML-u: [{tag, area, text}].
    Za ključne reči i pregled sadržaja — obuhvata i tekst van <p> (liste, tabele, dugmad, div-ove page builder-a)."""
    from bs4 import Comment
    blocks, order = {}, []
    for s in body.find_all(string=True):
        if isinstance(s, Comment):
            continue
        par = s.parent
        if par is None or par.name in FLUXIO_SKIP_TEXT or any(p.name in FLUXIO_SKIP_TEXT for p in par.parents if p.name):
            continue
        t = " ".join(s.split())
        if not t:
            continue
        anc = par
        while anc is not None and anc.name not in FLUXIO_BLOCK_TAGS:
            anc = anc.parent
        if anc is None:
            anc = body
        key = id(anc)
        if key not in blocks:
            if len(order) >= FLUXIO_CONTENT_MAX:
                break
            blocks[key] = {"tag": anc.name, "el": anc, "parts": []}
            order.append(key)
        blocks[key]["parts"].append(t)
    out = []
    for k in order:
        b = blocks[k]
        text = " ".join(b["parts"])
        text = re.sub(r"\s+([,.;:!?)])", r"\1", text)[:FLUXIO_BLOCK_MAX]
        if text:
            out.append({"tag": b["tag"], "area": fluxio_area(b["el"]) if b["el"].name != "body" else "Sadržaj", "text": text})
    return out


def fluxio_area(el):
    """Header / Sadržaj / Footer — najbliži orijentir pobeđuje."""
    for a in el.parents:
        name = a.name
        if name in (None, "body", "html", "[document]"):
            break
        tokens = {t.lower() for t in (a.get("class") or [])}
        if a.get("id"):
            tokens.add(a.get("id").lower())
        role = (a.get("role") or "").lower()
        if name in ("main", "article") or role == "main" or tokens & FLUXIO_MAIN_TOKENS:
            return "Sadržaj"
        inside_main = a.find_parent(["main", "article"]) is not None
        if (name == "footer" and not inside_main) or role == "contentinfo" or tokens & FLUXIO_FOOTER_TOKENS:
            return "Footer"
        if (name == "header" and not inside_main) or role == "banner" or tokens & FLUXIO_HEADER_TOKENS:
            return "Header"
    return "Sadržaj"


def fluxio_len_status(n, lo, hi):
    if n == 0:
        return "Greška: nema"
    if n < lo:
        return f"Upozorenje: prekratak (<{lo})"
    if n > hi:
        return f"Upozorenje: predugačak (>{hi})"
    return "OK"


def fluxio_detect_platform(raw, headers):
    head = raw[:400000]
    hdr = " ".join(f"{k}: {v}" for k, v in headers.items())
    found = [name for name, pats in FLUXIO_PLATFORMS if any(re.search(p, head, re.I) or re.search(p, hdr, re.I) for p in pats)]
    if "WordPress" in found and re.search(r"woocommerce", head, re.I):
        found[found.index("WordPress")] = "WordPress + WooCommerce"
    gen = re.search(r'<meta[^>]+name=["\']generator["\'][^>]+content=["\']([^"\']+)', head, re.I)
    if not found and gen:
        found.append(gen.group(1)[:40])
    if not found and FLUXIO_SPA_RE.search(head):
        found.append("JavaScript SPA")
    return ", ".join(found) or "Nepoznato / custom"


# ---------------------------------------------------------------------------
# robots.txt
# ---------------------------------------------------------------------------

def fluxio_robots_parse(text):
    groups, cur, last_agent, sitemaps = [], None, False, []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip().lower(), v.strip()
        if k == "user-agent":
            if cur is None or not last_agent:
                cur = {"agents": [], "names": [], "rules": []}
                groups.append(cur)
            cur["agents"].append(v.lower())
            cur["names"].append(v)
            last_agent = True
            continue
        last_agent = False
        if k in ("allow", "disallow") and cur is not None and v:
            cur["rules"].append((k == "allow", v))
        elif k == "sitemap" and v:
            sitemaps.append(v)
        elif k == "crawl-delay" and cur is not None:
            try:
                cur["delay"] = float(v.replace(",", "."))
            except ValueError:
                pass
    return {"groups": groups, "sitemaps": sitemaps}


def fluxio_robots_crawl_delay(info):
    """Crawl-delay za našu grupu (googlebot) ili * — None ako ga nema."""
    groups = ((info or {}).get("parsed") or {}).get("groups", [])
    for want in ("googlebot", "*"):
        for g in groups:
            if want in g.get("agents", []) and g.get("delay"):
                return g["delay"]
    return None


def fluxio_robots_rules(parsed, agent):
    a = agent.lower()
    exact = [g for g in parsed["groups"] if a in g["agents"]]
    if exact:
        return [tuple(r) for g in exact for r in g["rules"]], True
    star = [g for g in parsed["groups"] if "*" in g["agents"]]
    return [tuple(r) for g in star for r in g["rules"]], False


def fluxio_robots_allowed(rules, path):
    """Google logika: najduže poklapanje pobeđuje, kod izjednačenja Allow."""
    best = None
    for allow, pat in rules:
        end = pat.endswith("$")
        body = pat[:-1] if end else pat
        rx = "^" + ".*".join(re.escape(x) for x in body.split("*")) + ("$" if end else "")
        if re.match(rx, path):
            if best is None or len(pat) > len(best[1]) or (len(pat) == len(best[1]) and allow):
                best = (allow, pat)
    if best is None:
        return True, ""
    return best[0], ("Allow: " if best[0] else "Disallow: ") + best[1]


def fluxio_robots_check(rinfo, agent, path):
    st = rinfo.get("status") if rinfo else None
    if path == "/robots.txt" or not isinstance(st, int):
        return True, ""
    if st >= 500:
        return False, "robots.txt vraća 5xx"
    if st >= 400:
        return True, ""
    rules, _ = fluxio_robots_rules(rinfo["parsed"], agent)
    return fluxio_robots_allowed(rules, path)


def fluxio_robots_fetch(session, base):
    info = {"domain": base, "url": base + "/robots.txt", "status": "", "text": "",
            "parsed": {"groups": [], "sitemaps": []}, "sitemap_status": {}}
    try:
        r = session.get(info["url"], timeout=FLUXIO_TIMEOUT)
        info["status"] = r.status_code
        if r.status_code == 200 and "html" not in r.headers.get("Content-Type", "").lower():
            info["text"] = r.text
            info["parsed"] = fluxio_robots_parse(r.text)
        elif r.status_code == 200:
            info["status"] = "Greška: vraća HTML umesto teksta"
    except requests.RequestException as e:
        info["status"] = f"Greška: {e.__class__.__name__}"
        fluxio_log.warning("robots.txt %s: %s", base, e)
    for sm in info["parsed"]["sitemaps"][:10]:
        try:
            info["sitemap_status"][sm] = session.head(sm, timeout=FLUXIO_TIMEOUT, allow_redirects=True).status_code
        except requests.RequestException:
            info["sitemap_status"][sm] = "greška"
    return info


def fluxio_robots_status_text(rinfo):
    st = rinfo.get("status")
    if st == 200:
        return "OK · 200"
    if isinstance(st, int) and 400 <= st < 500:
        return f"Upozorenje · {st} — fajl ne postoji (sve dozvoljeno)"
    if isinstance(st, int) and st >= 500:
        return f"Greška · {st} — Google tada tretira ceo sajt kao blokiran"
    return f"Greška · {st}"


def fluxio_bot_status(rinfo, bot, path):
    st = rinfo.get("status")
    if not isinstance(st, int) or st >= 400:
        return "Dozvoljen (nema pravila)"
    rules, explicit = fluxio_robots_rules(rinfo["parsed"], bot)
    src = "posebna grupa" if explicit else "preko *"
    site_ok, _ = fluxio_robots_allowed(rules, "/")
    page_ok, _ = fluxio_robots_allowed(rules, path)
    if not site_ok and not page_ok:
        return f"Zabranjen — ceo sajt ({src})"
    if not page_ok:
        return f"Zabranjen — ova stranica ({src})"
    if any(not a for a, _ in rules):
        return f"Delimično — stranica dozvoljena ({src})"
    return f"Dozvoljen ({src})"


def fluxio_robots_row(url, final, rinfo, resources, platform=""):
    row = {"URL": url, "_platform": platform}
    if not rinfo:
        return row
    path = fluxio_path(final)
    sms = rinfo["parsed"]["sitemaps"]
    row["Domen"] = rinfo["domain"]
    row["robots.txt status"] = fluxio_robots_status_text(rinfo)
    row["Sitemap URL-ovi"] = ", ".join(f"{s} ({rinfo['sitemap_status'].get(s, '?')})" for s in sms) or "Nema"
    ok, rule = fluxio_robots_check(rinfo, "googlebot", path)
    row["Googlebot"] = "Dozvoljena" if ok else f"Blokirana ({rule})"
    for bot in FLUXIO_AI_BOTS:
        row[bot] = fluxio_bot_status(rinfo, bot, path)
    blocked, host = [], fluxio_host(final)
    for u in dict.fromkeys(resources):
        if fluxio_host(u) == host:
            r_ok, r_rule = fluxio_robots_check(rinfo, "googlebot", fluxio_path(u))
            if not r_ok:
                blocked.append((u, r_rule))
    row["Blokirani resursi"] = ("OK — nijedan" if not blocked else
                                f"Greška: {len(blocked)} blokirano — " + ", ".join(u for u, _ in blocked[:5]))
    row["_blocked"] = blocked
    row["_page_blocked"] = not ok
    row["_page_rule"] = rule
    return row


def fluxio_robots_advice(rinfo, rows):
    """Školski primer: lista (naslov, zašto, kako, primer) + primer ispravljenog fajla. Prilagođeno platformi."""
    tips = []
    dom = rinfo["domain"]
    st = rinfo.get("status")
    parsed = rinfo["parsed"]
    platform = next((r.get("_platform", "") for r in rows if r.get("_platform")), "")
    is_wp, is_shopify = "WordPress" in platform, "Shopify" in platform
    blocked_pages = [(r["URL"], r.get("_page_rule", "")) for r in rows if r.get("_page_blocked")]
    blocked_res = {}
    for r in rows:
        for u, rule in r.get("_blocked", []):
            blocked_res.setdefault(rule, []).append(u)

    if is_shopify:
        tips.append(("Shopify: kako se menja robots.txt",
                     "Shopify generiše robots.txt automatski; ručni fajl na serveru ne postoji.",
                     "Izmene se rade kroz šablon robots.txt.liquid u temi (Online Store → Themes → Edit code).", ""))
    if not isinstance(st, int):
        tips.append(("robots.txt nije dostupan", "Server nije vratio ispravan tekstualni robots.txt.",
                     "Proverite da li /robots.txt vraća običan tekst (Content-Type: text/plain), a ne HTML stranicu.", ""))
    elif st >= 500:
        tips.append(("robots.txt vraća grešku servera (5xx)",
                     "Kada robots.txt vraća 5xx, Google privremeno prestaje da indeksira CEO sajt.",
                     "Popravite server tako da /robots.txt vraća 200 (ili 404 ako fajl namerno ne postoji).",
                     "Provera:  curl -I " + rinfo["url"]))
    elif st >= 400:
        tips.append(("robots.txt ne postoji",
                     "Bez fajla botovi smeju sve — to nije greška, ali gubite mesto za Sitemap i pravila.",
                     "Napravite /robots.txt u root-u sajta (primer ispod).", ""))

    star_rules, _ = fluxio_robots_rules(parsed, "*")
    if st == 200 and not fluxio_robots_allowed(star_rules, "/")[0]:
        tips.append(("Ceo sajt je blokiran za sve botove",
                     "Pravilo  Disallow: /  pod  User-agent: *  zabranjuje indeksiranje svih stranica. "
                     "Česta greška posle prebacivanja sa test (staging) okruženja.",
                     "Uklonite  Disallow: /  ili ga zamenite konkretnim putanjama koje treba sakriti.",
                     "User-agent: *\nDisallow: /admin/"))

    if blocked_pages:
        ex = "\n".join(f"{u}  ←  {rule}" for u, rule in blocked_pages[:8])
        tips.append((f"{len(blocked_pages)} analiziranih stranica je blokirano za Googlebot",
                     "Blokirana stranica ne može biti pročitana. Ako je ranije indeksirana, može ostati u "
                     "rezultatima bez opisa. robots.txt NIJE način za uklanjanje iz indeksa — za to služi noindex.",
                     "Ako stranica treba da se rangira, uklonite ili suzite pravilo. Ako ne treba — dozvolite je "
                     "u robots.txt i dodajte <meta name=\"robots\" content=\"noindex\">.", ex))

    if blocked_res:
        lines = [f"{rule}   →  blokira npr. {urls[0]}" for rule, urls in blocked_res.items()]
        fix = "Allow: /*.css$\nAllow: /*.js$" + ("\nAllow: /wp-content/uploads/" if is_wp else "")
        tips.append(("CSS / JS / slike su blokirani",
                     "Google renderuje stranicu kao pregledač. Bez CSS-a i JS-a vidi polomljen raspored, "
                     "a blokirane slike ne ulaze u Google Images.",
                     "Obrišite pravila koja blokiraju resurse ili dodajte izričite Allow linije.",
                     "\n".join(lines) + "\n\n# Ispravka:\n" + fix))

    if st == 200 and not parsed["sitemaps"]:
        tips.append(("Sitemap nije naveden u robots.txt",
                     "Botovi (Google, Bing, AI) prvo čitaju robots.txt — tu treba da nađu mapu sajta.",
                     "Dodajte apsolutnu putanju do sitemap-a na kraj fajla.",
                     f"Sitemap: {dom}/sitemap.xml"))
    bad_sm = [s for s, code in rinfo["sitemap_status"].items() if code != 200]
    if bad_sm:
        tips.append(("Sitemap iz robots.txt ne vraća 200",
                     "Navedena mapa sajta ne postoji ili vraća grešku — botovi je ignorišu.",
                     "Ispravite putanju ili ponovo generišite sitemap u CMS-u / build procesu.",
                     "\n".join(f"{s}  →  {rinfo['sitemap_status'][s]}" for s in bad_sm)))

    first = rows[0] if rows else {}
    ai_blocked = [b for b in FLUXIO_AI_BOTS if str(first.get(b, "")).startswith("Zabranjen")]
    ai_allowed = [b for b in FLUXIO_AI_BOTS if b not in ai_blocked]
    tips.append(("AI botovi — pregled politike",
                 f"Dozvoljeni: {', '.join(ai_allowed) or '—'}.  Zabranjeni: {', '.join(ai_blocked) or '—'}. "
                 "GPTBot/ClaudeBot/CCBot prikupljaju sadržaj za treniranje modela; PerplexityBot i slični "
                 "služe AI pretrazi (mogu doneti posete i citiranja). Google-Extended ne utiče na Google pretragu.",
                 "Odlučite svesno: ako želite vidljivost u AI odgovorima — dozvolite; ako ne želite da se sadržaj "
                 "koristi za treniranje — zabranite pojedinačno.",
                 "# Zabrana treniranja, a dozvola AI pretrage:\nUser-agent: GPTBot\nDisallow: /\n\n"
                 "User-agent: CCBot\nDisallow: /\n\nUser-agent: PerplexityBot\nAllow: /"))

    bad_rules = set(blocked_res.keys())
    keep = []
    for allow, pat in star_rules:
        line = ("Allow: " if allow else "Disallow: ") + pat
        if line in bad_rules or (not allow and pat == "/"):
            keep.append("# " + line + "   ← uklonjeno (blokiralo sadržaj/resurse)")
        else:
            keep.append(line)
    if not keep:
        keep = (["Disallow: /wp-admin/", "Allow: /wp-admin/admin-ajax.php"] if is_wp else
                ["# Zabranite samo ono što ne treba u pretrazi, npr:", "# Disallow: /admin/", "# Disallow: /search"])
    example = ["# Primer — prilagodite pre postavljanja na server", "User-agent: *"] + keep
    if blocked_res:
        example += ["Allow: /*.css$", "Allow: /*.js$"]
    for g in parsed["groups"]:
        if "*" in g["agents"]:
            continue
        example += ["", *[f"User-agent: {a}" for a in g.get("names", g["agents"])],
                    *[("Allow: " if a else "Disallow: ") + p for a, p in g["rules"]]]
    good_sm = [s for s in parsed["sitemaps"] if s not in bad_sm]
    example += [""] + [f"Sitemap: {s}" for s in good_sm]
    if not good_sm:
        example.append(f"Sitemap: {dom}/{'sitemap_index.xml' if is_wp else 'sitemap.xml'}")
    return tips, "\n".join(example)


# ---------------------------------------------------------------------------
# Sitemap
# ---------------------------------------------------------------------------

def fluxio_sitemap_read(session, url):
    try:
        r = session.get(url, timeout=FLUXIO_TIMEOUT)
    except requests.RequestException:
        return None, []
    if r.status_code != 200:
        return None, []
    content = r.content
    if content[:2] == b"\x1f\x8b":
        try:
            content = gzip.decompress(content)
        except OSError:
            return None, []
    text = content.decode("utf-8", errors="ignore")
    locs = [htmlmod.unescape(x.strip().replace("<![CDATA[", "").replace("]]>", "").strip())
            for x in re.findall(r"<loc>(.*?)</loc>", text, re.S | re.I)]
    low = text.lower()
    if "<sitemapindex" in low:
        return "index", locs
    if "<urlset" in low:
        return "urlset", locs
    return None, []


def fluxio_sitemap_discover(session, site, log=lambda m: None, stop=lambda: False, nodes=None):
    """Vraća (mape, url-ovi). Ako je prosleđena lista `nodes`, puni je strukturom:
    {"url", "kind": "index"/"urlset", "parent", "locs"} — za prikaz stabla mapa."""
    if not re.match(r"^https?://", site, re.I):
        site = "https://" + site
    base = fluxio_base(site)
    log(f"Čitam {base}/robots.txt …")
    rinfo = fluxio_robots_fetch(session, base)
    roots = list(rinfo["parsed"]["sitemaps"])
    from_robots = bool(roots)
    if not roots:
        roots = [base + p for p in ("/sitemap.xml", "/sitemap_index.xml", "/sitemap-index.xml",
                                    "/sitemap/sitemap.xml", "/sitemaps.xml", "/wp-sitemap.xml")]
    if fluxio_path(site).split("?")[0].lower().endswith((".xml", ".xml.gz")):
        roots, from_robots = [site], True
    maps, urls, seen = [], [], set()
    for root in roots:
        queue = [(root, None)]
        while queue and len(seen) < 300 and not stop():
            sm, parent = queue.pop(0)
            if sm in seen:
                continue
            seen.add(sm)
            log(f"Sitemap: {sm}")
            kind, locs = fluxio_sitemap_read(session, sm)
            if kind == "index":
                maps.append((sm, "index", len(locs)))
                queue.extend((x, sm) for x in locs)
            elif kind == "urlset":
                maps.append((sm, "urlset", len(locs)))
                urls.extend(locs)
            if kind and nodes is not None:
                nodes.append({"url": sm, "kind": kind, "parent": parent, "locs": locs if kind == "urlset" else []})
        if maps and not from_robots:
            break
    return maps, list(dict.fromkeys(urls))


# ---------------------------------------------------------------------------
# Mrežne provere asseta (slike, CSS, JS, fontovi…)
# ---------------------------------------------------------------------------

FLUXIO_IMG_PEEK = 128 * 1024     # koliko bajtova slike čitamo za dimenzije (Range)
FLUXIO_IMG_ACCEPT = "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8"


def fluxio_asset_req_headers(page, url, image=False):
    """Zaglavlja kao u pregledaču kada stranica učitava resurs.

    Referer (pravilo strict-origin-when-cross-origin): isti sajt → cela adresa stranice, drugi domen → samo
    https://domen/, https → http → ništa. Bez Referer-a sajtovi sa zaštitom od hotlinkovanja (Solid/iThemes Security,
    .htaccess, Cloudflare Hotlink Protection, LiteSpeed) vraćaju 403 za slike, iako ih pregledač normalno prikazuje."""
    h = {"Accept": FLUXIO_IMG_ACCEPT} if image else {}
    if not page or not page.startswith(("http://", "https://")) or not url.startswith(("http://", "https://")):
        return h
    p, a = urlparse(page), urlparse(url)
    if p.scheme == "https" and a.scheme == "http":
        return h
    if (p.scheme, p.netloc.lower()) == (a.scheme, a.netloc.lower()):
        h["Referer"] = urldefrag(page)[0]
    else:
        h["Referer"] = f"{p.scheme}://{p.netloc}/"
    return h


def fluxio_get_asset(session, url, page="", image=False, method="get", extra=None, **kw):
    """GET/HEAD resursa sa zaglavljima pregledača. Ako server ipak vrati 401/403, pokuša se još jednom
    sa drugačijim Referer-om (bez njega / samo domen) — neki sajtovi blokiraju baš strani Referer."""
    kw.setdefault("timeout", FLUXIO_TIMEOUT)
    if method == "head":
        kw.setdefault("allow_redirects", True)
    headers = fluxio_asset_req_headers(page, url, image)
    headers.update(extra or {})
    r = getattr(session, method)(url, headers=headers, **kw)
    if r.status_code in (401, 403) and method == "get":
        alt = dict(headers)
        if "Referer" in alt:
            alt.pop("Referer")
        elif url.startswith(("http://", "https://")):
            alt["Referer"] = "{0.scheme}://{0.netloc}/".format(urlparse(url))
        r2 = session.get(url, headers=alt, **kw)
        if r2.status_code < 400:
            r.close()
            return r2
        r2.close()
    return r


def fluxio_check_asset(session, url, image=False, page=""):
    info = {"status": "", "bytes": None, "ctype": "", "dims": None, "cache": "", "expires": "", "enc": ""}
    try:
        if image and FLUXIO_HAS_PIL and not url.lower().split("?")[0].endswith(".svg"):
            # Samo početak fajla (Range): za dimenzije je dovoljno zaglavlje slike, a veličina se čita iz
            # Content-Range / Content-Length — ne preuzimamo cele slike (štedi server i protok).
            r = fluxio_get_asset(session, url, page, True, extra={"Range": f"bytes=0-{FLUXIO_IMG_PEEK - 1}"}, stream=True)
            if r.status_code == 416:                       # prazan fajl / server ne voli Range
                r.close()
                r = fluxio_get_asset(session, url, page, True, stream=True)
            ok = r.status_code in (200, 206)
            info["status"] = 200 if r.status_code == 206 else r.status_code
            info["ctype"] = r.headers.get("Content-Type", "").split(";")[0].strip().lower()
            cl = r.headers.get("Content-Length")
            total = None
            if r.status_code == 206:
                m = re.search(r"/(\d+)\s*$", r.headers.get("Content-Range", ""))
                total = int(m.group(1)) if m else None
            elif cl and cl.isdigit() and not r.headers.get("Content-Encoding"):
                total = int(cl)
            data = b""
            if ok:
                # 206 → već ograničeno; 200 sa poznatom veličinom → dovoljno je zaglavlje; 200 bez veličine → ceo fajl
                cap = FLUXIO_IMG_PEEK if (r.status_code == 206 or total) else 15 * 1024 * 1024
                for chunk in r.iter_content(65536):
                    data += chunk
                    if len(data) >= cap:
                        break
            r.close()
            fluxio_asset_headers(info, r)
            if ok:
                info["bytes"] = total if total is not None else (len(data) if data else None)
            if data and "svg" not in info["ctype"]:
                try:
                    with Image.open(io.BytesIO(data)) as im:
                        info["dims"] = im.size
                except Exception:
                    pass
        else:
            r = fluxio_get_asset(session, url, page, image, method="head")
            if r.status_code in (401, 403, 405, 501) or (r.status_code == 200 and not r.headers.get("Content-Length")):
                r = fluxio_get_asset(session, url, page, image, stream=True)
                data = b""
                if r.status_code == 200:
                    for chunk in r.iter_content(65536):
                        data += chunk
                        if len(data) > 8 * 1024 * 1024:
                            break
                r.close()
                info["bytes"] = len(data) if r.status_code == 200 else None
            elif r.status_code == 200:
                info["bytes"] = int(r.headers["Content-Length"])
            info["status"] = r.status_code
            info["ctype"] = r.headers.get("Content-Type", "").split(";")[0].strip().lower()
            fluxio_asset_headers(info, r)
    except requests.RequestException as e:
        info["status"] = f"Greška: {e.__class__.__name__}"
        fluxio_log.debug("asset %s: %s", url, e)
    return info


def fluxio_asset_headers(info, r):
    info["cache"] = r.headers.get("Cache-Control", "")
    info["expires"] = r.headers.get("Expires", "")
    info["enc"] = r.headers.get("Content-Encoding", "")


def fluxio_fetch_css(session, url, cache, lock, page=""):
    key = "css:" + url
    with lock:
        if key in cache:
            return cache[key]
    text = ""
    try:
        r = fluxio_get_asset(session, url, page)
        if r.status_code == 200 and len(r.content) < 4 * 1024 * 1024:
            text = r.text
    except requests.RequestException as e:
        fluxio_log.debug("css %s: %s", url, e)
    with lock:
        cache[key] = text
    return text


def fluxio_css_backgrounds(css):
    """Vraća [(selektor, url)] za sve background / background-image deklaracije."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        sel, body = m.group(1).strip(), m.group(2)
        if sel.startswith("@font-face"):
            continue
        for d in FLUXIO_CSS_BG_RE.finditer(body):
            for u in FLUXIO_CSS_URL_RE.findall(d.group(1)):
                if not u.startswith(("data:", "#")):
                    out.append((sel, u.strip()))
    return out


def fluxio_css_fonts(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []
    for m in re.finditer(r"@font-face\s*\{([^}]*)\}", css, re.I):
        for u in FLUXIO_CSS_URL_RE.findall(m.group(1)):
            if not u.startswith("data:"):
                out.append(u.strip())
    return out


def fluxio_selector_used(soup, selector):
    """True = selektor postoji na stranici, False = ne postoji, None = ne može da se proveri."""
    unknown = False
    for part in selector.split(","):
        s = re.sub(r"::?[a-zA-Z-]+(\([^)]*\))?", "", part).strip()
        if not s or s.startswith("@"):
            unknown = True
            continue
        try:
            if soup.select_one(s):
                return True
        except Exception:
            unknown = True
    return None if unknown else False


def fluxio_collect_assets(soup, final):
    """Svi asseti iz HTML-a (pre brisanja <script>/<style>)."""
    out = []

    def add(url, tip, el, load="", skip=False):
        if not url or url.startswith(("data:", "javascript:", "#", "about:")):
            return
        out.append({"url": urljoin(final, url.strip()), "tip": tip, "load": load, "skip": skip,
                    "pos": "head" if el.find_parent("head") else "body"})

    for l in soup.find_all("link", href=True):
        rel = [x.lower() for x in (l.get("rel") or [])]
        href = l["href"]
        if "stylesheet" in rel:
            media = (l.get("media") or "all").lower()
            tip = "Font (CSS)" if "fonts.googleapis.com" in href or "use.typekit" in href else "CSS"
            in_head = l.find_parent("head") is not None
            load = ("Neblokirajuće (media=" + media + ")" if media not in ("all", "screen", "") else
                    "Blokira renderovanje" if in_head else "Neblokirajuće (u body)")
            add(href, tip, l, load)
        elif "preload" in rel or "modulepreload" in rel:
            as_ = (l.get("as") or "").lower()
            tip = {"font": "Font", "style": "CSS", "script": "JS", "image": "Slika"}.get(as_, "Preload")
            add(href, tip, l, "Preload")
        elif {"icon", "shortcut", "apple-touch-icon", "mask-icon"} & set(rel):
            add(href, "Ikonica", l)
        elif "manifest" in rel:
            add(href, "Manifest", l)
        elif {"preconnect", "dns-prefetch"} & set(rel):
            out.append({"url": href if href.startswith("http") else "https:" + href if href.startswith("//") else href,
                        "tip": "Resource hint", "load": "/".join(rel), "pos": "head", "skip": True})
    for s in soup.find_all("script", src=True):
        typ = (s.get("type") or "").lower()
        if s.has_attr("async"):
            load = "async"
        elif s.has_attr("defer"):
            load = "defer"
        elif typ == "module":
            load = "defer (module)"
        else:
            load = "Blokira renderovanje" if s.find_parent("head") else "Sinhrono (body)"
        add(s["src"], "JS", s, load)
    for f in soup.find_all(["iframe", "embed"], src=True):
        add(f["src"], "Iframe / embed", f, "lazy" if (f.get("loading") or "") == "lazy" else "", True)
    for v in soup.find_all(["video", "audio"]):
        if v.get("src"):
            add(v["src"], "Video" if v.name == "video" else "Audio", v, v.get("preload", ""))
        for s in v.find_all("source", src=True):
            add(s["src"], "Video" if v.name == "video" else "Audio", s, v.get("preload", ""))
    return out


# ---------------------------------------------------------------------------
# Slike
# ---------------------------------------------------------------------------

def fluxio_img_src(img):
    for attr in ("src", "data-src", "data-lazy-src", "data-original", "data-srcset", "srcset"):
        v = (img.get(attr) or "").strip()
        if v and not v.startswith("data:"):
            return v.split(",")[0].strip().split(" ")[0] if "srcset" in attr else v
    return (img.get("src") or "").strip()


def fluxio_alt_status(img):
    if not img.has_attr("alt"):
        return "Nema alt"
    alt = img.get("alt", "").strip()
    if not alt:
        return "Prazan alt (ok samo za dekorativne)"
    low = alt.lower()
    stem = fluxio_path(fluxio_img_src(img)).rsplit("/", 1)[-1].rsplit(".", 1)[0].lower()
    if (low in FLUXIO_GENERIC_ALT or re.match(r"^(img|dsc|image|photo|screenshot)[-_ ]?\d+", low)
            or re.search(r"\.(jpe?g|png|webp|gif|avif)$", low) or (stem and low == stem)):
        return "Generički alt"
    if len(alt) > 125:
        return "Predugačak alt (>125)"
    return "OK"


def fluxio_el_label(el):
    s = f"<{el.name}"
    if el.get("id"):
        s += f' id="{el.get("id")}"'
    if el.get("class"):
        s += f' class="{" ".join(el.get("class")[:2])}"'
    return s + ">"


def fluxio_collect_images(soup, body, final, style_blocks, css_files, session, cache, lock):
    """Sve slike stranice: <img>, <picture>, poster, input image, SVG <image>, pozadine (inline, data-*, <style>, CSS)."""
    items = []

    def add(url, tip, el=None, source="", alt_status=None):
        if not url:
            items.append({"url": "", "tip": tip, "el": el, "source": source, "alt_status": alt_status})
            return
        u = url if url.startswith("data:") else urljoin(final, url.strip())
        items.append({"url": u, "tip": tip, "el": el, "source": source, "alt_status": alt_status})

    for img in body.find_all("img"):
        add(fluxio_img_src(img), "IMG", img, fluxio_el_label(img.parent) if img.parent else "")
    for src in body.find_all("source"):
        par = src.find_parent("picture")
        if par and (src.get("srcset") or src.get("data-srcset")):
            u = (src.get("srcset") or src.get("data-srcset")).split(",")[0].strip().split(" ")[0]
            add(u, "Picture source", src, f"<picture> type={src.get('type', '')}", "Info: alternativni izvor (<picture>)")
    for v in body.find_all("video", poster=True):
        add(v["poster"], "Video poster", v, fluxio_el_label(v), "Info: poster videa (bez alt)")
    for i in body.find_all("input", attrs={"type": "image"}):
        add(i.get("src", ""), "Input image", i, fluxio_el_label(i))
    for i in body.find_all("image"):
        href = i.get("href") or i.get("xlink:href")
        if href:
            add(href, "SVG <image>", i, "inline SVG", "Info: slika unutar SVG-a")
    bg_status = "Info: pozadinska slika (nema alt, Google je ne indeksira kao sliku)"
    for el in body.find_all(style=True):
        for d in FLUXIO_CSS_BG_RE.finditer(el.get("style", "")):
            for u in FLUXIO_CSS_URL_RE.findall(d.group(1)):
                if not u.startswith("data:"):
                    add(u, "Pozadina (inline style)", el, fluxio_el_label(el), bg_status)
    for el in body.find_all(lambda t: any(t.has_attr(a) for a in FLUXIO_BG_ATTRS)):
        for a in FLUXIO_BG_ATTRS:
            v = (el.get(a) or "").strip()
            if v:
                v = FLUXIO_CSS_URL_RE.findall(v)[0] if "url(" in v else v.split(",")[0].split(" ")[0]
                add(v, "Pozadina (lazy data-*)", el, f"{fluxio_el_label(el)} {a}", bg_status)
    for css in style_blocks:
        for sel, u in fluxio_css_backgrounds(css):
            used = fluxio_selector_used(soup, sel)
            if used is not False:
                add(u, "Pozadina (<style>)", None, sel[:120] + ("" if used else "  (selektor nepotvrđen)"), bg_status)
    for css_url in css_files:
        css = fluxio_fetch_css(session, css_url, cache, lock, final)
        for sel, u in fluxio_css_backgrounds(css):
            used = fluxio_selector_used(soup, sel)
            if used is not False:
                items.append({"url": urljoin(css_url, u), "tip": "Pozadina (CSS fajl)", "el": None,
                              "source": f"{css_url.rsplit('/', 1)[-1].split('?')[0]} → {sel[:100]}"
                                        + ("" if used else "  (selektor nepotvrđen)"),
                              "alt_status": bg_status})
    return items


# ---------------------------------------------------------------------------
# Schema.org
# ---------------------------------------------------------------------------

def fluxio_schema_items(data):
    if isinstance(data, list):
        for d in data:
            yield from fluxio_schema_items(d)
    elif isinstance(data, dict):
        if "@graph" in data:
            yield from fluxio_schema_items(data["@graph"])
        if "@type" in data:
            yield data


def fluxio_schema_has(obj, key):
    return obj.get(key) not in (None, "", [], {})


def fluxio_schema_check(types, obj):
    req_missing, rec_missing, notes, known = [], [], [], False
    for t in types:
        group = FLUXIO_SCHEMA_ALIAS.get(t, t)
        if group not in FLUXIO_SCHEMA_RULES and t.endswith("Business"):
            group = "Organization"
        if group not in FLUXIO_SCHEMA_RULES:
            continue
        known = True
        req, rec = FLUXIO_SCHEMA_RULES[group]
        req_missing += [f for f in req if not fluxio_schema_has(obj, f)]
        rec_missing += [f for f in rec if not fluxio_schema_has(obj, f)]
        if group == "Product":
            rec_missing = [f for f in rec_missing if f not in ("offers", "aggregateRating", "review")]
            if not any(fluxio_schema_has(obj, f) for f in ("offers", "aggregateRating", "review")):
                req_missing.append("offers | aggregateRating | review")
        if group == "BreadcrumbList" and isinstance(obj.get("itemListElement"), list):
            items = obj["itemListElement"]
            for i, it in enumerate(items, 1):
                if not isinstance(it, dict):
                    continue
                item = it.get("item")
                name = it.get("name") or (item.get("name") if isinstance(item, dict) else None)
                if "position" not in it:
                    notes.append(f"stavka {i}: nema position")
                if not name:
                    notes.append(f"stavka {i}: nema name")
                if "item" not in it and i < len(items):
                    notes.append(f"stavka {i}: nema item (URL)")
        if group == "FAQPage":
            ents = obj.get("mainEntity")
            ents = ents if isinstance(ents, list) else [ents] if isinstance(ents, dict) else []
            for i, q in enumerate(ents, 1):
                ans = q.get("acceptedAnswer") if isinstance(q, dict) else None
                if not isinstance(q, dict) or not q.get("name"):
                    notes.append(f"pitanje {i}: nema name")
                if not isinstance(ans, dict) or not ans.get("text"):
                    notes.append(f"pitanje {i}: nema acceptedAnswer.text")
    if not known:
        status = "Info: tip bez provere obaveznih polja"
    elif req_missing or notes:
        status = "Greška: nedostaju obavezna polja" + (" — " + "; ".join(notes[:4]) if notes else "")
    elif rec_missing:
        status = "Upozorenje: nedostaju preporučena polja"
    else:
        status = "OK"
    return req_missing, rec_missing, status


def fluxio_schema_rows(url, jsonld_texts, soup):
    rows = []
    for raw in jsonld_texts:
        try:
            data = json.loads((raw or "").strip().rstrip(";"))
        except (ValueError, AttributeError) as e:
            rows.append({"URL": url, "Format": "JSON-LD", "Status": f"Greška: neispravan JSON ({str(e)[:60]})"})
            continue
        for obj in fluxio_schema_items(data):
            types = obj["@type"] if isinstance(obj["@type"], list) else [obj["@type"]]
            req, rec, status = fluxio_schema_check([str(t) for t in types], obj)
            rows.append({"URL": url, "Format": "JSON-LD", "@type": ", ".join(map(str, types)),
                         "Polja": ", ".join(k for k in obj if not k.startswith("@"))[:600],
                         "Nedostaju (obavezna)": ", ".join(req), "Nedostaju (preporučena)": ", ".join(rec),
                         "Status": status})
    for el in soup.find_all(attrs={"itemscope": True}):
        if el.has_attr("itemprop") and el.find_parent(attrs={"itemscope": True}):
            continue
        itype = (el.get("itemtype") or "").strip().split(" ")[0].rstrip("/").rsplit("/", 1)[-1] or "?"
        props = {}
        for p in el.find_all(attrs={"itemprop": True}):
            if p.find_parent(attrs={"itemscope": True}) is el:
                props.setdefault(p["itemprop"], p.get("content") or p.get("href") or p.get("src") or fluxio_text(p) or "x")
        req, rec, status = fluxio_schema_check([itype], props)
        rows.append({"URL": url, "Format": "Microdata", "@type": itype, "Polja": ", ".join(props)[:600],
                     "Nedostaju (obavezna)": ", ".join(req), "Nedostaju (preporučena)": ", ".join(rec),
                     "Status": status})
    if not rows:
        rows.append({"URL": url, "Format": "—", "Status": "Upozorenje: nema strukturiranih podataka"})
    return rows


# ---------------------------------------------------------------------------
# DOM stablo i sadržaj
# ---------------------------------------------------------------------------

def fluxio_dom(el, counter, depth=0):
    attrs = ""
    if el.get("id"):
        attrs += f' id="{el.get("id")}"'
    if el.get("class"):
        attrs += f' class="{" ".join(el.get("class")[:3])}"'
    for a in ("name", "property", "charset", "rel", "role", "itemtype", "href", "src"):
        if el.get(a) and len(attrs) < 120:
            v = el.get(a)
            attrs += f' {a}="{(" ".join(v) if isinstance(v, list) else str(v))[:60]}"'
    own = " ".join(s.strip() for s in el.find_all(string=True, recursive=False) if s.strip())
    node = {"tag": el.name, "label": f"<{el.name}{attrs}>", "text": own[:90], "children": []}
    counter[0] += 1
    if el.name == "svg" or depth > 40 or counter[0] > 8000:
        return node
    for c in el.children:
        if getattr(c, "name", None):
            node["children"].append(fluxio_dom(c, counter, depth + 1))
    return node


def fluxio_outline_flat(nodes, url, area, out):
    for n in nodes:
        if n["tag"] == "P":
            continue
        out.append({"URL": url, "Oblast": area, "Nivo": n["tag"],
                    "Naslov": "    " * (n["level"] - 1) + n["label"], "Paragrafa": n["paras"], "Reči ispod": n["words"]})
        fluxio_outline_flat(n["children"], url, area, out)


# ---------------------------------------------------------------------------
# Analiza jedne stranice
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Kvalitet izrade — sirove mere po stranici i provere celog sajta (ocenjuje ih fluxio_quality.py)
# ---------------------------------------------------------------------------

FLUXIO_DEPRECATED_TAGS = {"font", "center", "marquee", "blink", "frame", "frameset", "big", "strike", "tt",
                          "acronym", "applet", "basefont", "dir", "isindex", "noframes", "spacer"}
FLUXIO_JQUERY_RES = [re.compile(p, re.I) for p in (
    r"/jquery(?:\.min)?\.js\?(?:[^#]*&)?ver=(\d+\.\d+(?:\.\d+)?)",      # WordPress: jquery.min.js?ver=3.7.1
    r"jquery[-.](\d+\.\d+\.\d+)(?:\.slim)?(?:\.min)?\.js",              # jquery-3.6.0.min.js
    r"/jquery/(\d+\.\d+\.\d+)/jquery(?:\.slim)?(?:\.min)?\.js",          # cdnjs / googleapis
    r"jquery@(\d+\.\d+\.\d+)",                                          # jsdelivr / unpkg
)]
FLUXIO_SKIP_LINK_RE = re.compile(r"skip|preskoč|preskoc|main|sadržaj|sadrzaj|content", re.I)
FLUXIO_LANG_RE = re.compile(r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]{2,8})*$")


def fluxio_cache_ttl(cache_control, expires=""):
    """Trajanje keša u sekundama: 0 = ne kešira se (no-store/no-cache/max-age=0), None = nije navedeno."""
    cc = (cache_control or "").lower()
    if "no-store" in cc or "no-cache" in cc:
        return 0
    m = re.search(r"(?:s-maxage|max-age)\s*=\s*(\d+)", cc)
    if m:
        return int(m.group(1))
    if expires:
        try:
            from email.utils import parsedate_to_datetime
            import datetime as _dt
            return max(0, int((parsedate_to_datetime(expires) - _dt.datetime.now(_dt.timezone.utc)).total_seconds()))
        except (TypeError, ValueError, IndexError):
            return 0
    return None


def fluxio_ttl_label(ttl):
    if ttl is None:
        return "Nema keširanja (nije navedeno)"
    if ttl == 0:
        return "Ne kešira se (no-cache / 0)"
    for unit, sec in (("god", 31536000), ("dana", 86400), ("h", 3600), ("min", 60)):
        if ttl >= sec:
            v = ttl / sec
            txt = f"{v:.0f} {unit}" if v >= 10 or unit in ("min", "h") else f"{v:.1f} {unit}".replace(".0 ", " ")
            break
    else:
        txt = f"{ttl} s"
    return ("OK: " if ttl >= 30 * 86400 else "Upozorenje: kratko — ") + txt


def fluxio_version_tuple(v):
    try:
        return tuple(int(x) for x in v.split(".")[:3])
    except ValueError:
        return ()


def fluxio_font_display(css):
    """(broj @font-face, broj bez font-display)."""
    css = re.sub(r"/\*.*?\*/", "", css or "", flags=re.S)
    faces = re.findall(r"@font-face\s*\{([^}]*)\}", css, re.I)
    return len(faces), sum(1 for f in faces if "font-display" not in f.lower())


def fluxio_css_minified(css):
    """False = očigledno neminifikovan CSS (puno redova i uvlačenja)."""
    if len(css) < 2048:
        return True
    lines = css.count("\n") + 1
    return not (len(css) / lines < 120 and css.count("\n  ") + css.count("\n\t") > lines * 0.3)


def fluxio_accessible_name(el):
    if el.get("aria-label", "").strip() or el.get("aria-labelledby") or el.get("title", "").strip():
        return True
    if fluxio_text(el):
        return True
    for im in el.find_all("img"):
        if (im.get("alt") or "").strip():
            return True
    for svg in el.find_all("svg"):
        if svg.find("title") or svg.get("aria-label"):
            return True
    return False


def fluxio_quality_facts(r, soup, raw, final):
    """Mere za ocenu kvaliteta izrade. Poziva se PRE brisanja <script>/<style> iz soup-a."""
    h = r.headers
    q = {"https": final.lower().startswith("https://")}
    for key, name in (("hsts", "Strict-Transport-Security"), ("csp", "Content-Security-Policy"),
                      ("csp_ro", "Content-Security-Policy-Report-Only"), ("xcto", "X-Content-Type-Options"),
                      ("xfo", "X-Frame-Options"), ("referrer", "Referrer-Policy"), ("permissions", "Permissions-Policy"),
                      ("server", "Server"), ("powered", "X-Powered-By"), ("cache", "Cache-Control"),
                      ("enc", "Content-Encoding"), ("generator_hdr", "X-Generator")):
        q[key] = h.get(name, "")
    # --- kolačići (Set-Cookie može biti više puta)
    try:
        raw_cookies = r.raw.headers.getlist("Set-Cookie")
    except Exception:
        raw_cookies = [h["Set-Cookie"]] if h.get("Set-Cookie") else []
    cookies = []
    for c in raw_cookies:
        parts = [x.strip() for x in c.split(";")]
        flags = {x.split("=")[0].lower(): (x.split("=", 1)[1].lower() if "=" in x else True) for x in parts[1:]}
        cookies.append({"name": parts[0].split("=")[0], "secure": "secure" in flags, "httponly": "httponly" in flags,
                        "samesite": str(flags.get("samesite", "")) if flags.get("samesite") is not True else ""})
    q["cookies"] = cookies

    # --- dokument
    start = re.sub(r"<!--.*?-->", "", raw.lstrip("﻿ \t\r\n")[:3000], flags=re.S).lstrip()
    q["doctype"] = ("html5" if re.match(r"<!doctype\s+html\s*>", start, re.I) else
                    "stari" if start.lower().startswith("<!doctype") else "")
    low = raw[:4096].lower()
    pos = low.find("charset")
    q["charset_early"] = 0 <= pos < 1024 or "charset=" in h.get("Content-Type", "").lower()
    gen = soup.find("meta", attrs={"name": re.compile("^generator$", re.I)})
    q["generator"] = (gen.get("content", "") if gen else "") or q.get("generator_hdr", "")
    q.pop("generator_hdr", None)

    # --- DOM
    els = soup.find_all(True)
    q["dom_nodes"] = len(els)
    q["dom_depth"] = max((sum(1 for _ in e.parents) - 1 for e in els), default=0)
    q["dom_children"] = max((len(e.find_all(True, recursive=False)) for e in els), default=0)
    ids = {}
    for e in els:
        i = e.get("id")
        if isinstance(i, str) and i.strip():
            ids[i] = ids.get(i, 0) + 1
    dups = sorted((k for k, v in ids.items() if v > 1), key=lambda k: -ids[k])
    q["dup_ids"] = len(dups)
    q["dup_ids_ex"] = [f"#{k} ({ids[k]}×)" for k in dups[:5]]
    q["inline_style_attr"] = sum(1 for e in els if e.has_attr("style"))
    q["style_blocks"] = len(soup.find_all("style"))
    inline_js = [s.get_text() for s in soup.find_all("script") if not s.get("src")
                 and not re.search(r"json|template|text/html|x-tmpl", s.get("type") or "", re.I)]
    q["inline_js_kb"] = round(sum(len(x) for x in inline_js) / 1024, 1)
    q["document_write"] = sum(1 for x in inline_js if "document.write(" in x)
    q["event_handlers"] = sum(1 for e in els for a in e.attrs if a.lower().startswith("on"))
    dep = {}
    for e in els:
        if e.name in FLUXIO_DEPRECATED_TAGS:
            dep[e.name] = dep.get(e.name, 0) + 1
    q["deprecated"] = dep

    # --- pristupačnost (WCAG)
    html_el = soup.find("html")
    q["lang"] = (html_el.get("lang", "") if html_el else "").strip()
    imgs = soup.find_all("img")
    q["img_total"] = len(imgs)
    no_alt = [im for im in imgs if not im.has_attr("alt") and (im.get("role") or "") not in ("presentation", "none")
              and im.get("aria-hidden") != "true"]
    q["img_no_alt"] = len(no_alt)
    q["img_no_alt_ex"] = [fluxio_img_src(im)[:120] for im in no_alt[:5]]
    labels_for = {l.get("for") for l in soup.find_all("label") if l.get("for")}
    unlabeled = []
    for inp in soup.find_all(["input", "select", "textarea"]):
        t = (inp.get("type") or "text").lower()
        if inp.name == "input" and t in ("hidden", "submit", "button", "image", "reset"):
            continue
        if (inp.get("id") in labels_for or inp.find_parent("label") or inp.get("aria-label", "").strip()
                or inp.get("aria-labelledby") or inp.get("title", "").strip()):
            continue
        unlabeled.append(f"<{inp.name} {('type=' + t) if inp.name == 'input' else ''} name={inp.get('name', '')}>".replace("  ", " "))
    q["form_fields"] = len(soup.find_all(["input", "select", "textarea"]))
    q["unlabeled"] = len(unlabeled)
    q["unlabeled_ex"] = unlabeled[:5]
    buttons = soup.find_all("button") + soup.find_all(attrs={"role": "button"})
    nameless_btn = [b for b in buttons if not fluxio_accessible_name(b)]
    nameless_btn += [i for i in soup.find_all("input", type=re.compile("^(submit|button|reset)$", re.I))
                     if not (i.get("value") or i.get("aria-label") or i.get("title"))]
    q["btn_no_name"] = len(nameless_btn)
    q["btn_no_name_ex"] = [str(b)[:120] for b in nameless_btn[:3]]
    links = [a for a in soup.find_all("a", href=True)]
    empty_links = [a for a in links if not fluxio_accessible_name(a)]
    q["link_no_name"] = len(empty_links)
    q["link_no_name_ex"] = [a.get("href", "")[:120] for a in empty_links[:5]]
    frames = soup.find_all("iframe")
    q["iframes"] = len(frames)
    q["iframe_no_title"] = sum(1 for f in frames if not (f.get("title", "").strip() or f.get("aria-label")))
    q["tabindex_pos"] = sum(1 for e in soup.find_all(attrs={"tabindex": True})
                            if str(e.get("tabindex")).strip().lstrip("+").isdigit() and int(str(e.get("tabindex")).strip()) > 0)
    q["has_main"] = bool(soup.find("main") or soup.find(attrs={"role": "main"}))
    first_links = soup.find_all("a", href=re.compile(r"^#."))[:6]
    q["skip_link"] = any(FLUXIO_SKIP_LINK_RE.search(fluxio_text(a) + " " + (a.get("class") and " ".join(a.get("class")) or "") + a.get("href", ""))
                         for a in first_links)
    q["autoplay"] = sum(1 for m in soup.find_all(["video", "audio"]) if m.has_attr("autoplay") and not m.has_attr("muted"))
    vp = ""
    for m in soup.find_all("meta"):
        if (m.get("name") or "").lower() == "viewport":
            vp = (m.get("content") or "").lower().replace(" ", "")
            break
    q["viewport"] = vp
    ms = re.search(r"maximum-scale=([\d.]+)", vp)
    q["zoom_blocked"] = bool(re.search(r"user-scalable=(no|0)", vp)) or (ms is not None and float(ms.group(1) or 0) < 2)

    # --- mobilno / ikonice / PWA
    rels = []
    for l in soup.find_all("link"):
        rels += [x.lower() for x in (l.get("rel") or [])]
    q["icon_link"] = any(x in rels for x in ("icon", "shortcut"))
    q["apple_icon"] = "apple-touch-icon" in rels or "apple-touch-icon-precomposed" in rels
    q["manifest"] = "manifest" in rels
    q["theme_color"] = bool(soup.find("meta", attrs={"name": re.compile("^theme-color$", re.I)}))
    q["preconnect"] = sum(1 for x in rels if x in ("preconnect", "dns-prefetch"))
    q["plugins"] = sum(1 for e in soup.find_all(["object", "embed", "applet"])
                       if re.search(r"\.swf|flash|java|silverlight", str(e.get("data", "")) + str(e.get("src", "")) + str(e.get("type", "")), re.I))

    # --- performanse (HTML deo)
    body = soup.body or soup
    first_img = body.find("img")
    q["first_img_lazy"] = bool(first_img is not None and (first_img.get("loading") or "").lower() == "lazy")
    q["img_lazy"] = sum(1 for im in imgs if (im.get("loading") or "").lower() == "lazy" or im.get("data-src") or im.get("data-lazy-src"))
    host = fluxio_host(final).replace("www.", "")
    third = set()
    for s in soup.find_all("script", src=True):
        hs = fluxio_host(urljoin(final, s["src"])).replace("www.", "")
        if hs and hs != host and not hs.endswith("." + host):
            third.add(hs)
    q["third_party"] = sorted(third)
    jq = set()
    for s in soup.find_all("script", src=True):
        for rx in FLUXIO_JQUERY_RES:
            m = rx.search(s["src"])
            if m:
                jq.add(m.group(1))
                break
    q["jquery"] = sorted(jq, key=fluxio_version_tuple)

    # --- mešani sadržaj i _blank
    mixed = []
    if q["https"]:
        for e in soup.find_all(["img", "script", "iframe", "source", "video", "audio", "embed", "object", "link"]):
            if e.name == "link" and "stylesheet" not in [x.lower() for x in (e.get("rel") or [])]:
                continue
            for attr in ("src", "href", "data"):
                v = (e.get(attr) or "").strip()
                if v.lower().startswith("http://"):
                    mixed.append(v[:150])
    q["mixed"] = len(mixed)
    q["mixed_ex"] = mixed[:5]
    q["blank_no_noopener"] = sum(1 for a in links if a.get("target") == "_blank"
                                 and not ({"noopener", "noreferrer"} & {x.lower() for x in (a.get("rel") or [])}))
    return q


def fluxio_site_probe(session, base, log=lambda m: None):
    """Provere celog sajta (jednom po domenu): HTTP→HTTPS, www varijanta, 404, TLS/HTTP2, security.txt, favicon, Brotli."""
    import socket
    import ssl
    import uuid
    p = urlparse(base)
    host, port = p.hostname or "", p.port or (443 if p.scheme == "https" else 80)
    res = {"base": base, "scheme": p.scheme, "host": host}
    log(f"Provera servera: {host}")
    # 1) http:// → https://
    try:
        r = session.get(f"http://{p.netloc}/", timeout=FLUXIO_TIMEOUT, allow_redirects=True, stream=True)
        r.close()
        res["http_final"] = r.url
        res["http_to_https"] = r.url.lower().startswith("https://")
        res["http_codes"] = [x.status_code for x in r.history] + [r.status_code]
    except requests.RequestException as e:
        res["http_error"] = e.__class__.__name__
    # 2) www / bez www
    alt = host[4:] if host.startswith("www.") else "www." + host
    res["alt_host"] = alt
    try:
        r = session.get(f"{p.scheme}://{alt}/", timeout=12, allow_redirects=True, stream=True)
        r.close()
        res["alt_final_host"] = urlparse(r.url).hostname or ""
        res["alt_status"] = r.status_code
        res["alt_codes"] = [x.status_code for x in r.history] + [r.status_code]
    except requests.RequestException as e:
        res["alt_error"] = e.__class__.__name__
    # 3) nepostojeća stranica — mora vratiti 404/410
    try:
        r = session.get(f"{base}/fluxio-provera-404-{uuid.uuid4().hex[:10]}", timeout=FLUXIO_TIMEOUT, allow_redirects=True)
        res["notfound_status"] = r.status_code
        res["notfound_final"] = r.url
        res["notfound_kb"] = round(len(r.content) / 1024, 1)
    except requests.RequestException as e:
        res["notfound_error"] = e.__class__.__name__
    # 4) security.txt (RFC 9116)
    try:
        r = session.get(f"{base}/.well-known/security.txt", timeout=10, allow_redirects=True)
        res["security_txt"] = r.status_code == 200 and "contact:" in r.text[:20000].lower()
    except requests.RequestException:
        res["security_txt"] = False
    # 5) /favicon.ico
    try:
        r = session.get(f"{base}/favicon.ico", timeout=10, allow_redirects=True, stream=True)
        r.close()
        res["favicon_status"] = r.status_code
        res["favicon_type"] = r.headers.get("Content-Type", "").split(";")[0]
    except requests.RequestException as e:
        res["favicon_status"] = e.__class__.__name__
    # 6) Brotli / gzip na početnoj
    try:
        r = session.get(base + "/", timeout=FLUXIO_TIMEOUT, stream=True, headers={"Accept-Encoding": "br, gzip, deflate"})
        r.close()
        res["home_encoding"] = r.headers.get("Content-Encoding", "")
    except requests.RequestException:
        pass
    # 7) TLS sertifikat, verzija i HTTP/2 (ALPN)
    if p.scheme == "https" and host:
        try:
            try:                                    # isti skup sertifikata kao requests (Windows skladište često nema posredničke)
                import certifi
                ctx = ssl.create_default_context(cafile=certifi.where())
            except ImportError:
                ctx = ssl.create_default_context()
            ctx.set_alpn_protocols(["h2", "http/1.1"])
            with socket.create_connection((host, port), timeout=12) as sock:
                with ctx.wrap_socket(sock, server_hostname=host) as s:
                    cert = s.getpeercert()
                    res["tls_version"] = s.version()
                    res["alpn"] = s.selected_alpn_protocol() or ""
                    res["cert_expires"] = ssl.cert_time_to_seconds(cert["notAfter"])
                    res["cert_issuer"] = dict(x[0] for x in cert.get("issuer", ())).get("organizationName", "")
        except ssl.SSLCertVerificationError as e:
            res["tls_error"] = f"Sertifikat nije ispravan: {getattr(e, 'verify_message', '') or e}"[:200]
        except (OSError, ssl.SSLError, ValueError) as e:
            res["tls_error"] = f"{e.__class__.__name__}: {e}"[:200]
    return res


def fluxio_empty_page(url):
    out = {"kind": "page", "url": url, "dom": None, "outline": [], "quality": {}, "design": {}}
    for k in FLUXIO_COLUMNS:
        out[k] = []
    return out


def fluxio_analyze_page(session, url, robots, cache, lock, stop=lambda: False):
    out = fluxio_empty_page(url)
    meta = {"URL": url}
    out["meta"].append(meta)
    t0 = time.time()
    try:
        r = session.get(url, timeout=FLUXIO_TIMEOUT, allow_redirects=True)
    except requests.RequestException as e:
        fluxio_log.warning("Stranica %s: %s", url, e)
        stopped = e.__class__.__name__ == "FluxioStopped"           # analiza zaustavljena / server preopterećen
        meta.update({"Status": "Nije analizirano" if stopped else "Greška",
                     "Indeksabilnost": "Nepoznato (nije analizirano)" if stopped else "Ne-indeksabilna (greška konekcije)",
                     "Problemi": f"Nije analizirano: {e}" if stopped else f"Greška konekcije: {e.__class__.__name__}"})
        return out
    final = r.url
    meta["Vreme (ms)"] = int((time.time() - t0) * 1000)
    meta["TTFB (ms)"] = int(r.elapsed.total_seconds() * 1000)
    meta["Status"] = r.status_code
    fluxio_log.info("%s  %s  %d ms", r.status_code, url, meta["Vreme (ms)"])
    if r.history:
        meta["Redirect"] = " → ".join([str(h.status_code) for h in r.history] + [str(r.status_code)]) + " · " + final
    xrt = r.headers.get("X-Robots-Tag", "")
    meta["X-Robots-Tag"] = xrt
    meta["HTTPS"] = "Da" if final.lower().startswith("https://") else "Ne — nema HTTPS"
    enc = r.headers.get("Content-Encoding", "")
    meta["Kompresija"] = enc or "Upozorenje: nema kompresije"
    meta["HTML (KB)"] = round(len(r.content) / 1024, 1)
    rinfo = robots.get(fluxio_base(final)) or robots.get(fluxio_base(url))
    ctype = r.headers.get("Content-Type", "").lower()
    if ctype and "html" not in ctype:
        meta["Problemi"] = f"Nije HTML ({ctype})"
        meta["Indeksabilnost"] = "Ne-indeksabilna: nije HTML"
        out["robots"].append(fluxio_robots_row(url, final, rinfo, []))
        return out

    raw = r.text
    platform = fluxio_detect_platform(raw, r.headers)
    meta["Platforma"] = platform
    soup = BeautifulSoup(r.content, FLUXIO_PARSER, from_encoding=r.encoding if "charset" in ctype else None)
    problems = []
    try:
        out["quality"] = fluxio_quality_facts(r, soup, raw, final)
        out["quality"]["ttfb_ms"] = meta["TTFB (ms)"]
        out["quality"]["redirects"] = len(r.history)
    except Exception:
        fluxio_log.exception("Mere kvaliteta: %s", url)
    try:
        from fluxio_design import fluxio_design_html
        out["design"] = fluxio_design_html(soup, raw, final)
    except Exception:
        fluxio_log.exception("Dizajn i kod: %s", url)

    # --- Pre čišćenja: asseti, <style> blokovi, JSON-LD
    asset_items = fluxio_collect_assets(soup, final)
    css_files = [a["url"] for a in asset_items if a["tip"] == "CSS"]
    style_blocks = [s.get_text() for s in soup.find_all("style")]
    jsonld = [s.string or s.get_text() for s in soup.find_all("script", type=re.compile(r"ld\+json", re.I))]
    for t in soup(["script", "style", "noscript", "template"]):
        t.decompose()

    # --- HEAD
    head = soup.find("head") or soup
    mdict = {}
    for m in soup.find_all("meta"):
        for attr in ("name", "property", "http-equiv", "itemprop", "charset"):
            if m.has_attr(attr):
                key = "charset" if attr == "charset" else str(m.get(attr))
                val = m.get("charset") if attr == "charset" else m.get("content", "")
                mdict.setdefault(key.lower(), val)
                out["all_meta"].append({"URL": url, "Tag": "meta", "Atribut": attr, "Ključ": key, "Vrednost": val})
                break
        else:
            out["all_meta"].append({"URL": url, "Tag": "meta", "Atribut": "—", "Ključ": "", "Vrednost": str(m)[:200]})
    for l in soup.find_all("link"):
        rel = " ".join(l.get("rel") or [])
        extra = "".join(f"  [{a}={l.get(a)}]" for a in ("hreflang", "type", "sizes", "media") if l.get(a))
        out["all_meta"].append({"URL": url, "Tag": "link", "Atribut": "rel", "Ključ": rel,
                                "Vrednost": (l.get("href") or "") + extra})

    titles = [t for t in head.find_all("title") if not t.find_parent("svg")]
    title = fluxio_text(titles[0]) if titles else ""
    for t in titles:
        out["all_meta"].insert(0, {"URL": url, "Tag": "title", "Atribut": "", "Ključ": "title", "Vrednost": fluxio_text(t)})
    meta["Title"] = title
    meta["Title dužina"] = len(title)
    L = FLUXIO_LIMITS
    meta["Title status"] = fluxio_len_status(len(title), L["title_min"], L["title_max"])
    if len(titles) > 1:
        meta["Title status"] = f"Upozorenje: {len(titles)} title taga"
    desc = (mdict.get("description") or "").strip()
    meta["Meta description"] = desc
    meta["Description dužina"] = len(desc)
    meta["Description status"] = fluxio_len_status(len(desc), L["desc_min"], L["desc_max"])

    cans = [l for l in soup.find_all("link") if "canonical" in [x.lower() for x in (l.get("rel") or [])]]
    can = urljoin(final, cans[0].get("href", "")) if cans else ""
    if not can:
        m = re.search(r'<([^>]+)>\s*;\s*rel="?canonical', r.headers.get("Link", ""), re.I)
        can = urljoin(final, m.group(1)) if m else ""
    meta["Canonical"] = can
    if not can:
        meta["Canonical status"] = "Nema canonical"
    elif urldefrag(can)[0] == urldefrag(final)[0]:
        meta["Canonical status"] = "Self (OK)"
    elif urldefrag(can)[0].rstrip("/") == urldefrag(final)[0].rstrip("/"):
        meta["Canonical status"] = "Različit (samo kosa crta /)"
    else:
        meta["Canonical status"] = "Različit — ukazuje na drugi URL"
    if len(cans) > 1:
        meta["Canonical status"] = f"Upozorenje: {len(cans)} canonical taga — " + meta["Canonical status"]

    rmeta = mdict.get("robots", "")
    if mdict.get("googlebot"):
        rmeta = (rmeta + " | googlebot: " + mdict["googlebot"]).strip(" |")
    meta["Robots meta"] = rmeta
    meta["og:title"] = mdict.get("og:title", "")
    meta["og:description"] = mdict.get("og:description", "")
    meta["og:image"] = mdict.get("og:image", "") or mdict.get("twitter:image", "")
    html_el = soup.find("html")
    meta["Lang"] = html_el.get("lang", "") if html_el else ""
    charset = mdict.get("charset", "")
    if not charset and "charset=" in mdict.get("content-type", "").lower():
        charset = mdict["content-type"].lower().split("charset=")[-1]
    meta["Charset"] = charset or (("HTTP: " + ctype.split("charset=")[-1]) if "charset=" in ctype else "")
    meta["Viewport"] = mdict.get("viewport", "")

    # --- BODY: naslovi + paragrafi + outline
    body = soup.body or soup
    roots = {a: {"label": a, "tag": "AREA", "level": 0, "children": [], "paras": 0, "words": 0}
             for a in ("Header", "Sadržaj", "Footer")}
    stacks = {a: [roots[a]] for a in roots}
    last_level = {a: 0 for a in roots}
    current_h = {a: "" for a in roots}
    h1_total = len(body.find_all("h1"))
    order = 0
    for el in body.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p"]):
        area = fluxio_area(el)
        text = fluxio_text(el)
        if el.name == "p":
            if not text:
                continue
            w = fluxio_words(text)
            for n in stacks[area]:
                n["paras"] += 1
                n["words"] += w
            stacks[area][-1]["children"].append({"label": text[:140], "tag": "P", "level": 99,
                                                 "children": [], "paras": 0, "words": w})
            out["paragraphs"].append({"URL": url, "Oblast": area, "Pod naslovom": current_h[area],
                                      "Tekst": text, "Znakova": len(text), "Reči": w,
                                      "Status": "Kratak (<10 reči)" if w < 10 else "OK"})
            continue
        order += 1
        level = int(el.name[1])
        status = "OK"
        if not text:
            status = "Greška: prazan naslov"
        elif level == 1 and h1_total > 1:
            status = "Upozorenje: više H1 na stranici"
        elif last_level[area] and level > last_level[area] + 1:
            status = f"Upozorenje: preskočen nivo (H{last_level[area]}→H{level})"
        elif level == 1 and len(text) > FLUXIO_LIMITS["h1_max"]:
            status = f"Upozorenje: predugačak H1 (>{FLUXIO_LIMITS['h1_max']})"
        last_level[area] = level
        current_h[area] = text
        out["headings"].append({"URL": url, "Oblast": area, "Tag": el.name.upper(), "Redosled": order,
                                "Tekst": text, "Dužina": len(text), "Status": status})
        node = {"label": text or "(prazan)", "tag": el.name.upper(), "level": level, "children": [], "paras": 0, "words": 0}
        st = stacks[area]
        while len(st) > 1 and st[-1]["level"] >= level:
            st.pop()
        st[-1]["children"].append(node)
        st.append(node)
    out["outline"] = [roots[a] for a in ("Header", "Sadržaj", "Footer")]
    for a in ("Header", "Sadržaj", "Footer"):
        fluxio_outline_flat(roots[a]["children"], url, a, out["structure"])
    words = fluxio_words(fluxio_text(body))
    meta["H1 broj"] = h1_total
    meta["Broj reči"] = words
    try:
        out["content"] = fluxio_content_blocks(body)
    except Exception:
        fluxio_log.exception("Sadržaj stranice: %s", url)

    # --- Linkovi
    host = fluxio_host(final)
    for a in body.find_all("a"):
        href = (a.get("href") or "").strip()
        rel = " ".join(a.get("rel") or [])
        anchor = fluxio_text(a)
        if not anchor:
            im = a.find("img")
            anchor = f"[slika: {im.get('alt', '')}]" if im else (a.get("aria-label") or a.get("title") or "")
        low = href.lower()
        if not href:
            typ, absu = "Bez href", ""
        elif low.startswith("mailto:"):
            typ, absu = "Kontakt (email)", href
        elif low.startswith("tel:"):
            typ, absu = "Kontakt (telefon)", href
        elif low.startswith(("sms:", "viber:", "whatsapp:", "skype:")):
            typ, absu = "Kontakt (aplikacija)", href
        elif low.startswith("javascript:"):
            typ, absu = "JavaScript", href
        elif low.startswith("#"):
            typ, absu = "Sidro (#)", href
        else:
            absu = urljoin(final, href)
            if "wa.me/" in absu or "api.whatsapp.com" in absu:
                typ = "Kontakt (aplikacija)"
            else:
                typ = "Interni" if fluxio_host(absu) == host else "Eksterni"
        status = "OK"
        if not anchor:
            status = "Upozorenje: prazan anchor"
        elif anchor.lower().strip(" .!»›→") in FLUXIO_GENERIC_ANCHOR:
            status = "Upozorenje: generički anchor"
        elif typ == "Bez href":
            status = "Upozorenje: link bez href"
        elif typ == "Eksterni" and a.get("target") == "_blank" and "noopener" not in rel:
            status = "Info: _blank bez noopener"
        out["links"].append({"URL": url, "Href": absu, "Tip": typ, "Oblast": fluxio_area(a),
                             "Anchor tekst": anchor, "Rel": rel, "Nofollow": "Da" if "nofollow" in rel else "Ne",
                             "Target": a.get("target", ""), "Status": status})

    # --- Slike (sve vrste) + fontovi iz CSS-a
    images = fluxio_collect_images(soup, body, final, style_blocks, css_files, session, cache, lock)
    for css_url in css_files:
        for fu in fluxio_css_fonts(fluxio_fetch_css(session, css_url, cache, lock, final)):
            asset_items.append({"url": urljoin(css_url, fu), "tip": "Font", "load": "@font-face", "pos": "CSS"})
    for css in style_blocks:
        for fu in fluxio_css_fonts(css):
            asset_items.append({"url": urljoin(final, fu), "tip": "Font", "load": "@font-face", "pos": "<style>"})
    if out["quality"]:
        faces = no_disp = 0
        unmin = []
        for css_url in css_files:
            css = fluxio_fetch_css(session, css_url, cache, lock, final)
            f, n = fluxio_font_display(css)
            faces, no_disp = faces + f, no_disp + n
            if css and not fluxio_css_minified(css):
                unmin.append(css_url)
        for css in style_blocks:
            f, n = fluxio_font_display(css)
            faces, no_disp = faces + f, no_disp + n
        out["quality"].update(font_faces=faces, font_no_display=no_disp, css_unminified=unmin[:10],
                              css_files=len(css_files), js_files=sum(1 for a in asset_items if a["tip"] == "JS"))
    if out.get("design"):
        try:
            from fluxio_design import fluxio_design_css
            items = [(u, fluxio_fetch_css(session, u, cache, lock, final)) for u in css_files] + [("style", "\n".join(style_blocks))]
            fluxio_design_css(out["design"], items, soup, fluxio_text(body), fluxio_selector_used, cache, lock)
        except Exception:
            fluxio_log.exception("Dizajn i kod (CSS): %s", url)

    # --- Mreža: jedna provera po URL-u (deljen keš između stranica)
    def fluxio_cached(job):
        u, is_img = job
        with lock:
            if u in cache:
                return cache[u]
        res = fluxio_check_asset(session, u, is_img, final)
        with lock:
            cache[u] = res
        return res

    img_urls = {i["url"] for i in images if i["url"] and not i["url"].startswith("data:")}
    other = {a["url"] for a in asset_items if not a.get("skip")} - img_urls
    jobs = [(u, True) for u in img_urls] + [(u, False) for u in other]
    checked = {}
    if jobs and not stop():
        with ThreadPoolExecutor(max_workers=10) as ex:
            for (u, _), res in zip(jobs, ex.map(fluxio_cached, jobs)):
                checked[u] = res

    https_page = final.lower().startswith("https://")
    for it in images:
        img, absu = it["el"], it["url"]
        is_img_tag = it["tip"] in ("IMG", "Input image")
        row = {"URL": url, "Tip": it["tip"], "Slika": absu or "(nema src)", "Izvor": it["source"],
               "ALT": img.get("alt", "") if (img is not None and is_img_tag) else "",
               "ALT status": it["alt_status"] or (fluxio_alt_status(img) if img is not None else "")}
        notes = []
        if is_img_tag:
            has_wh = img.has_attr("width") and img.has_attr("height")
            row["Lazy loading"] = "Da" if (img.get("loading") or "").lower() == "lazy" or "lazy" in " ".join(img.get("class") or []) else "Ne"
            row["Width/Height atributi"] = f"Da ({img.get('width')}×{img.get('height')})" if has_wh else "Nema (rizik CLS)"
        else:
            row["Lazy loading"] = "Da (data-*)" if "lazy" in it["tip"] else "—"
            row["Width/Height atributi"] = "—"
        if absu.startswith("data:"):
            row.update({"HTTP status": "inline", "Format": absu[5:20].split(";")[0], "Napomena": "Inline data URI"})
            out["images"].append(row)
            continue
        if not absu:
            row["HTTP status"] = "Greška: nema src"
            out["images"].append(row)
            continue
        c = checked.get(absu, {})
        row["HTTP status"] = c.get("status", "")
        fmt = FLUXIO_FORMATS.get(c.get("ctype", ""))
        if not fmt:
            ext = fluxio_path(absu).split("?")[0].rsplit(".", 1)[-1].lower()
            fmt = FLUXIO_EXT_FORMATS.get(ext, c.get("ctype", "") or "?")
        row["Format"] = fmt
        row["Optimizovan"] = ("Da" if fmt in ("WebP", "AVIF", "SVG") else
                              "Ne — preporuka WebP/AVIF" if fmt in ("JPEG", "PNG", "GIF", "BMP", "TIFF") else "")
        b = c.get("bytes")
        if b is not None:
            kb = round(b / 1024, 1)
            row["Veličina (KB)"] = kb
            crit, warn = FLUXIO_LIMITS["img_crit_kb"], FLUXIO_LIMITS["img_warn_kb"]
            row["Veličina status"] = (f"Kritično: >{crit} KB" if kb > crit else f"Upozorenje: >{warn} KB" if kb > warn else "OK")
        dims = c.get("dims")
        if dims:
            row["Stvarne dimenzije"] = f"{dims[0]}×{dims[1]}"
            try:
                shown = int(str(img.get("width", "0")).replace("px", "")) if is_img_tag else 0
                if shown and dims[0] > shown * 2:
                    notes.append(f"Stvarna širina {dims[0]}px, prikazana {shown}px — smanjiti")
            except ValueError:
                pass
        elif not FLUXIO_HAS_PIL:
            row["Stvarne dimenzije"] = "(instalirajte Pillow)"
        if https_page and absu.lower().startswith("http://"):
            notes.append("Mixed content (http slika na https stranici)")
        row["Napomena"] = "; ".join(notes)
        out["images"].append(row)

    # --- Asseti po stranici
    seen_assets, counted = set(), set()
    total_bytes, requests_n = len(r.content), 1
    for a in asset_items + [{"url": i["url"], "tip": "Slika", "load": i["tip"], "pos": "body"} for i in images
                            if i["url"] and not i["url"].startswith("data:")]:
        key = (a["url"], a["tip"])
        if key in seen_assets:
            continue
        seen_assets.add(key)
        c = checked.get(a["url"], {})
        kb = round(c["bytes"] / 1024, 1) if c.get("bytes") is not None else ""
        if c and a["url"] not in counted:
            counted.add(a["url"])
            requests_n += 1
            total_bytes += c.get("bytes") or 0
        st = c.get("status", "") if not a.get("skip") else "—"
        status = "OK"
        limit = FLUXIO_ASSET_LIMITS_KB.get(a["tip"].split(" ")[0])
        if isinstance(st, str) and st.startswith("Greška"):
            status = st
        elif isinstance(st, int) and st >= 400:
            status = f"Greška: HTTP {st}"
        elif https_page and a["url"].lower().startswith("http://"):
            status = "Greška: mixed content (http na https stranici)"
        elif a["load"] == "Blokira renderovanje":
            status = "Upozorenje: blokira renderovanje"
        elif limit and isinstance(kb, float) and kb > limit:
            status = f"Upozorenje: teško (>{limit} KB)"
        elif a["tip"] == "Slika" and isinstance(kb, float) and kb > FLUXIO_IMG_CRIT_KB:
            status = f"Upozorenje: teška slika (>{FLUXIO_IMG_CRIT_KB} KB)"
        elif a.get("skip"):
            status = "Info: ne proverava se (spoljni sadržaj / hint)"
        static = a["tip"] in ("CSS", "JS", "Font", "Slika", "Font (CSS)") and isinstance(st, int) and st == 200
        ttl = fluxio_cache_ttl(c.get("cache", ""), c.get("expires", "")) if c else None
        textual = a["tip"] in ("CSS", "JS", "Font (CSS)") or "svg" in c.get("ctype", "") or "javascript" in c.get("ctype", "")
        out["assets"].append({"URL": url, "Tip": a["tip"], "Asset": a["url"],
                              "Host": "Interni" if fluxio_host(a["url"]) == host else urlparse(a["url"]).netloc,
                              "Pozicija": a["pos"], "Učitavanje": a["load"], "HTTP status": st,
                              "Veličina (KB)": kb, "Content-Type": c.get("ctype", ""),
                              "Keširanje": fluxio_ttl_label(ttl) if static else "—",
                              "Kompresija": (c.get("enc") or "Nema kompresije") if (static and textual) else "—",
                              "Status": status, "_ttl": ttl, "_static": static, "_textual": textual,
                              "_enc": c.get("enc", ""), "_internal": fluxio_host(a["url"]) == host})
    meta["Težina stranice (KB)"] = round(total_bytes / 1024, 1)
    meta["Broj zahteva"] = requests_n

    # --- Robots
    resources = [a["url"] for a in asset_items if a["tip"] in ("CSS", "JS")] + list(img_urls)
    rrow = fluxio_robots_row(url, final, rinfo, resources, platform)
    out["robots"].append(rrow)

    # --- Schema + DOM
    out["schema"] = fluxio_schema_rows(url, jsonld, soup)
    out["dom"] = fluxio_dom(soup.find("html") or body, [0])

    # --- Indeksabilnost + problemi
    reasons = []
    if r.status_code != 200:
        reasons.append(f"status {r.status_code}")
    if "noindex" in (rmeta + " " + xrt).lower():
        reasons.append("noindex")
    if meta["Canonical status"].startswith("Različit") or "Različit — " in meta["Canonical status"]:
        reasons.append("canonical na drugi URL")
    if rrow.get("_page_blocked"):
        reasons.append("blokirana u robots.txt")
    meta["Indeksabilnost"] = "Indeksabilna" if not reasons else "Ne-indeksabilna: " + ", ".join(reasons)
    if not title:
        problems.append("Nema title")
    elif meta["Title status"] != "OK":
        problems.append("Title " + meta["Title status"].split(": ", 1)[-1])
    if not desc:
        problems.append("Nema meta description")
    elif meta["Description status"] != "OK":
        problems.append("Description " + meta["Description status"].split(": ", 1)[-1])
    if h1_total == 0:
        problems.append("Nema H1")
    elif h1_total > 1:
        problems.append(f"{h1_total}× H1")
    if not can:
        problems.append("Nema canonical")
    if not meta["Lang"]:
        problems.append("Nema lang")
    if not meta["Viewport"]:
        problems.append("Nema viewport")
    if not meta["og:image"]:
        problems.append("Nema og:image")
    if not https_page:
        problems.append("Nema HTTPS")
    if not enc:
        problems.append("Nema kompresije")
    if meta["Vreme (ms)"] > FLUXIO_LIMITS["slow_ms"]:
        problems.append("Spor odziv servera")
    if words < 50 and FLUXIO_SPA_RE.search(raw[:400000] or ""):
        problems.append("Sadržaj se verovatno renderuje JavaScript-om")
    elif r.status_code == 200 and words < FLUXIO_LIMITS["thin_words"]:
        problems.append(f"Malo sadržaja (<{FLUXIO_LIMITS['thin_words']} reči)")
    no_alt = sum(1 for i in out["images"] if i["ALT status"] == "Nema alt")
    if no_alt:
        problems.append(f"{no_alt} slika bez alt")
    big = sum(1 for i in out["images"] if str(i.get("Veličina status", "")).startswith(("Kritično", "Upozorenje")))
    if big:
        problems.append(f"{big} teških slika")
    blocking = sum(1 for a in out["assets"] if a["Učitavanje"] == "Blokira renderovanje")
    if blocking:
        problems.append(f"{blocking} render-blocking resursa")
    broken = sum(1 for a in out["assets"] if str(a["Status"]).startswith("Greška"))
    if broken:
        problems.append(f"{broken} asseta sa greškom")
    meta["Problemi"] = "; ".join(problems)
    return out


def fluxio_postprocess(pages):
    """Posle analize: duplikati title/description i broj unutrašnjih inlinkova između analiziranih stranica."""
    for field in ("Title", "Meta description"):
        seen = {}
        for p in pages:
            v = p["meta"][0].get(field, "") if p.get("meta") else ""
            if v:
                seen.setdefault(v, []).append(p)
        for v, group in seen.items():
            if len(group) > 1:
                for p in group:
                    m = p["meta"][0]
                    tag = f"Duplikat {'title' if field == 'Title' else 'description'} ({len(group)}×)"
                    if tag not in m.get("Problemi", ""):
                        m["Problemi"] = "; ".join(x for x in (m.get("Problemi", ""), tag) if x)
    inlinks = {}
    for p in pages:
        src = fluxio_url_key(p["url"])
        for l in p.get("links", []):
            if l.get("Tip") == "Interni" and l.get("Href"):
                inlinks.setdefault(fluxio_url_key(l["Href"]), set()).add(src)
    for p in pages:
        if p.get("meta"):
            key = fluxio_url_key(p["url"])
            p["meta"][0]["Inlinkovi"] = len(inlinks.get(key, set()) - {key})


def fluxio_crawl(urls, threads=4, on_item=lambda o: None, on_progress=lambda i, n, u: None,
                 stop=lambda: False, log=lambda m: None, user_agent=None, limit=None, project=None):
    """Kompletna analiza liste URL-ova. Sitemap URL-ovi (.xml) se automatski proširuju.
    project: obim analize (include/exclude/parametri/robots/max) i pragovi iz fluxio_project."""
    if project:
        FLUXIO_LIMITS.update(project.get("limits", {}))
    import fluxio_polite as fpol
    scope = (project or {}).get("scope", {})
    delay_ms = int(scope.get("delay_ms", 0) or 0)
    fpol.fluxio_polite_begin(threads, delay_ms / 1000.0, stop, log)
    user_stop = stop
    stop = lambda: user_stop() or bool(fpol.fluxio_polite_report()[1])     # i kad server javi preopterećenje
    log(f"Tempo: {max(1, threads)} stranica paralelno, najviše {fpol.FLUXIO_POLITE['max_conn']} istovremenih zahteva po sajtu"
        + (f", pauza {delay_ms} ms" if delay_ms else "") + " — usporava samo ako server javi opterećenje.")
    try:
        res = fluxio_crawl_run(urls, threads, on_item, on_progress, stop, log, user_agent, limit, project, fpol)
        res["overload"], res["blocked"] = fpol.fluxio_polite_report()
        load = fluxio_server_load(fpol, list(res.get("robots", {}).keys()), threads, delay_ms)
        if load:
            on_item({"kind": "server_load", "data": load})
        return res
    finally:
        over, blocked = fpol.fluxio_polite_report()
        for host, n in over.items():
            log(f"{host}: server je {n}× javio opterećenje"
                + (" — analiza je zaustavljena da ne bi opteretila sajt." if host in blocked else " — tempo je bio usporen."))
        fpol.fluxio_polite_end()


def fluxio_server_load(fpol, bases, threads, delay_ms):
    """Ponašanje servera tokom analize, po sajtu (ulazi u nalaze i izveštaje): broj zahteva, prosečan odziv,
    odbijanja zbog opterećenja (429/503/508…), najsporiji tempo na koji je analiza morala da spusti, zaustavljanje."""
    import datetime
    from urllib.parse import urlparse
    out = {}
    hosts = {urlparse(b).netloc.lower(): b for b in bases}
    events = fpol.fluxio_polite_events()
    for st in fpol.fluxio_polite_state(list(hosts)):
        if not st["requests"]:
            continue
        over_codes = {str(c): n for c, n in st["codes"].items() if c in fpol.FLUXIO_OVERLOAD_CODES}
        out[hosts[st["host"]]] = {
            "date": datetime.datetime.now().isoformat(timespec="minutes"), "requests": st["requests"],
            "avg_ms": round(st["avg_ms"]) if st["avg_ms"] is not None else None, "overloads": st["overloads"],
            "codes": over_codes, "errors": st["errors"], "blocked": st["level"] == "blocked" or bool(st.get("blocked")),
            "slow": bool(st.get("slow_warned")), "threads": threads, "conn": st["base_conn"], "delay_ms": delay_ms,
            "min_conn": st.get("min_limit", st["base_conn"]), "max_delay": st.get("max_delay", 0),
            "events": [{"t": e["t"], "kind": e["kind"], "text": e["text"]} for e in events if e["host"] == st["host"]][:40]}
    return out


def fluxio_server_load_text(ld):
    """Rečenica za klijenta o ponašanju servera tokom analize."""
    if not ld:
        return ""
    codes = ", ".join(f"{c} ({n}×)" for c, n in ld.get("codes", {}).items())
    avg = f"prosečan odziv {ld['avg_ms']} ms" if ld.get("avg_ms") is not None else ""
    if ld.get("blocked"):
        return (f"Server je tokom analize stalno odbijao zahteve zbog opterećenja ({codes or 'prekidi veze'}), čak i pri jednom "
                f"zahtevu na {ld.get('max_delay', 8):g} s — analiza je zaustavljena. Hosting ne podnosi ni malo veći saobraćaj.")
    if ld.get("overloads"):
        return (f"Server je tokom analize {ld['overloads']}× odbio zahteve zbog opterećenja ({codes or 'prekidi veze / isteklo vreme'}) "
                f"pri {ld.get('conn')} istovremenih zahteva; analiza je morala da uspori na {ld.get('min_conn')} zahtev(a) uz pauzu "
                f"{ld.get('max_delay', 0):g} s. {avg.capitalize()}. To znači da hosting ima ograničene resurse — isto se dešava kada "
                "sajt istovremeno poseti više ljudi ili Google bot.")
    if ld.get("slow"):
        return (f"Server je odgovarao sporo ({avg}), ali bez odbijanja zahteva.")
    return f"Server je obradio {ld['requests']} zahteva bez greške zbog opterećenja ({avg})."


def fluxio_crawl_run(urls, threads, on_item, on_progress, stop, log, user_agent, limit, project, fpol):
    session = fluxio_session(user_agent)
    expanded = []
    for u in urls:
        if fluxio_path(u).split("?")[0].lower().endswith((".xml", ".xml.gz")):
            log(f"Učitavam sitemap {u} …")
            _, found = fluxio_sitemap_discover(session, u, log, stop)
            expanded += found
        else:
            expanded.append(u)
    urls = list(dict.fromkeys(expanded))
    skipped = []
    if project:
        from fluxio_project import fluxio_scope_filter
        urls, skipped = fluxio_scope_filter(project, urls)
        if skipped:
            log(f"Obim projekta: preskočeno {len(skipped)} URL-ova (isključeni šabloni / parametri / maksimum).")
    if limit and len(urls) > limit:
        log(f"Ograničenje licence: analizira se prvih {limit} od {len(urls)} URL-ova.")
        urls = urls[:limit]
    robots = {}
    for base in dict.fromkeys(fluxio_base(u) for u in urls):
        if stop():
            break
        log(f"robots.txt: {base}")
        robots[base] = fluxio_robots_fetch(session, base)
        if project and project.get("scope", {}).get("respect_robots"):
            cd = fluxio_robots_crawl_delay(robots[base])
            if cd:
                cd = min(cd, 10.0)
                fpol.fluxio_polite_delay(urlparse(base).netloc.lower(), cd, "robots.txt traži Crawl-delay — poštujem ga")
    if project and project.get("scope", {}).get("respect_robots"):
        blocked = [u for u in urls if not fluxio_robots_check(robots.get(fluxio_base(u)), "googlebot", fluxio_path(u))[0]]
        if blocked:
            log(f"Poštujem robots.txt: preskočeno {len(blocked)} blokiranih stranica.")
            skipped += blocked
            urls = [u for u in urls if u not in set(blocked)]
    on_item({"kind": "robots", "data": robots, "urls": urls, "skipped": skipped})
    site = {}
    for base in dict.fromkeys(fluxio_base(u) for u in urls):
        if stop():
            break
        try:
            site[base] = fluxio_site_probe(session, base, log)
        except Exception:
            fluxio_log.exception("Provera servera %s", base)
    on_item({"kind": "site", "data": site})
    cache, lock = {}, threading.Lock()
    done = 0
    with ThreadPoolExecutor(max_workers=max(1, threads)) as ex:
        futures = {ex.submit(fluxio_analyze_page, session, u, robots, cache, lock, stop): u for u in urls}
        for f in as_completed(futures):
            done += 1
            try:
                on_item(f.result())
            except Exception as e:
                fluxio_log.exception("Interna greška za %s", futures[f])
                page = fluxio_empty_page(futures[f])
                page["meta"] = [{"URL": futures[f], "Status": "Greška", "Problemi": f"Interna greška: {e}"}]
                on_item(page)
            on_progress(done, len(urls), futures[f])
            if stop():
                for f2 in futures:
                    f2.cancel()
                break
    return {"robots": robots, "count": done}
