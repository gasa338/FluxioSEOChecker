"""
fluxIO systems — DIZAJN I KOD (napredna analiza tehničke realizacije). Bez GUI-ja.

Po stranici i zbirno za ceo sajt:
  • Tehnologije   — CSS framework-ci (Bootstrap, Tailwind, Foundation, Bulma, UIkit, MUI…) sa verzijom kad je poznata,
                    page builder-i (Elementor, Divi, WPBakery, Gutenberg…), JS framework-ci (React, Vue, Next, Angular…),
                    ikonice, servisi fontova, alati za praćenje i kolačiće
  • Boje          — paleta teksta i pozadina (CSS + inline stilovi; posle JS rendera stvarne, izračunate boje)
  • Tipografija   — familije fontova, skala veličina, veličine H1–H6, osnovni font i prored
  • Kod           — HTML vs. tekst (KB i %), DOM, klase (ukupno, jedinstvene, po elementu, BEM/utility stil),
                    CSS pravila, !important, media upiti, CSS promenljive, procena neiskorišćenog CSS-a
  • Kontrast      — WCAG 1.4.3 (samo posle JS rendera: Zbirni pregled → JS konzola, ili dugme u modulu)

Sirove mere skuplja fluxio_core (p["design"]); JS render dopunjuje p["render"]["design"].
"""
import colorsys
import html as htmlmod
import re
from collections import Counter

# ---------------------------------------------------------------------------
# Prepoznavanje tehnologija
# ---------------------------------------------------------------------------

# (naziv, regex za URL CSS/JS fajla, regex za verziju u zaglavlju CSS-a, regex-i klasa, min. broj različitih klasa)
FLUXIO_CSS_FW = [
    ("Bootstrap", r"bootstrap(\.bundle)?(\.min)?\.(css|js)|/bootstrap@|/bootstrap/\d", r"Bootstrap\s+v?(\d+\.\d+(?:\.\d+)?)",
     [r"^col-(xs|sm|md|lg|xl|xxl)-\d+$", r"^(btn-(primary|secondary|outline-\w+|lg|sm)|navbar-expand(-\w+)?|d-(sm|md|lg|xl)?-?(flex|none|block|inline-block)|"
      r"justify-content-\w+|align-items-\w+|container-fluid|offset-\w+-\d+|text-muted|text-body-\w+|fw-(bold|semibold|normal)|fs-\d|"
      r"g[xy]?-\d|row-cols-\w+|bg-body-\w+|link-\w+|visually-hidden|form-control|form-select|dropdown-toggle|card-body)$"], 5),
    ("Tailwind CSS", r"tailwind", r"tailwindcss\s+v?(\d+\.\d+(?:\.\d+)?)",
     [r"^(sm|md|lg|xl|2xl|hover|focus|dark|group-hover):(flex|grid|hidden|block|inline-flex|items-\w+|justify-between|"
      r"grid-cols-\d+|col-span-\d+|text-(xs|sm|base|lg|\dxl)|font-(semibold|medium|bold)|rounded-\w+|w-\S+|h-\S+|max-w-\S+|"
      r"(text|bg|border)-\w+-\d{2,3})$", r"^(text|bg|border|ring)-(slate|gray|zinc|neutral|stone|red|orange|amber|"
      r"yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d{2,3}$",
      r"^-?[a-z-]+-\[.+\]$", r"^(space-[xy]-\d+|min-h-screen|max-w-(xs|sm|md|lg|xl|\dxl|prose)|font-(semibold|medium)|"
      r"tracking-(tight|tighter|wide|wider)|leading-(tight|snug|relaxed|loose|\d+)|inset-\d+|ring-\d|divide-[xy])$"], 10),
    ("Foundation", r"foundation(\.min)?\.(css|js)", r"Foundation for Sites[^\d]*(\d+\.\d+(?:\.\d+)?)",
     [r"^(grid-x|grid-container|cell|callout|top-bar|small-\d+|medium-\d+|large-\d+|grid-padding-[xy])$"], 5),
    ("Bulma", r"bulma(\.min)?\.css", r"bulma\.io\s+v?(\d+\.\d+(?:\.\d+)?)",
     [r"^(columns|column|is-(primary|info|success|half|\d+)|has-text-\w+|navbar-burger|hero-body|is-size-\d)$"], 5),
    ("Materialize", r"materialize(\.min)?\.(css|js)", r"Materialize\s+v?(\d+\.\d+(?:\.\d+)?)",
     [r"^(waves-effect|card-panel|collection-item|btn-floating|brand-logo)$"], 3),
    ("Material UI (MUI)", None, None, [r"^Mui[A-Z]\w+-root$", r"^Mui[A-Z]\w+$"], 4),
    ("UIkit", r"uikit(\.min)?\.(css|js)", r"UIkit\s+(\d+\.\d+(?:\.\d+)?)", [r"^uk-"], 5),
    ("Semantic / Fomantic UI", r"semantic(\.min)?\.css|fomantic", None, [r"^(ui|segment|segments|labeled)$"], 4),
    ("Pure.css", r"pure(-min)?\.css", None, [r"^pure-"], 4),
    ("Tachyons", r"tachyons", None, [r"^(pa|ma|ph|pv|mh|mv)\d$", r"^(f[1-7]|lh-copy|measure|dib|fl)$"], 8),
    ("Chakra UI", None, None, [r"^chakra-"], 3),
    ("Ant Design", r"antd", None, [r"^ant-"], 5),
    ("Skeleton", r"skeleton(\.min)?\.css", None, [], 0),
]
FLUXIO_BUILDERS = [
    ("Elementor", [r"^elementor-"], r"elementor"), ("Divi", [r"^et_pb_"], r"/Divi/|et-divi"),
    ("WPBakery", [r"^vc_"], r"js_composer"), ("Gutenberg (blok editor)", [r"^wp-block-"], None),
    ("Beaver Builder", [r"^fl-builder", r"^fl-row"], r"bb-plugin"), ("Oxygen", [r"^ct-section", r"^oxy-"], r"/oxygen/"),
    ("Bricks", [r"^brxe-"], r"/bricks/"), ("Avada / Fusion", [r"^fusion-"], r"Avada"), ("Breakdance", [r"^bde-"], r"breakdance"),
    ("Webflow", [r"^w-(nav|container|row|col|button)"], r"webflow"), ("Wix", [], r"wixstatic"),
    ("Squarespace", [], r"squarespace"), ("Shopify tema", [r"^shopify-section"], r"cdn\.shopify"),
]
FLUXIO_JS_FW = [
    ("React", [r"data-reactroot", r"react(-dom)?(\.production)?(\.min)?\.js", r"_reactListening"]),
    ("Next.js", [r"__NEXT_DATA__", r"/_next/static"]), ("Vue.js", [r"data-v-[0-9a-f]{6,8}", r"vue(\.runtime)?(\.global)?(\.prod)?(\.min)?\.js"]),
    ("Nuxt", [r"__NUXT__", r"/_nuxt/"]), ("Angular", [r"ng-version=", r"_ngcontent-"]),
    ("Svelte / SvelteKit", [r"class=\"[^\"]*svelte-[a-z0-9]{5,7}", r"__sveltekit"]), ("Alpine.js", [r"\sx-data=", r"alpinejs"]),
    ("jQuery", [r"jquery(\.min)?\.js", r"jquery-\d"]), ("Gatsby", [r"___gatsby"]), ("Astro", [r"astro-island", r"data-astro-cid"]),
    ("HTMX", [r"\shx-(get|post)=", r"htmx(\.min)?\.js"]), ("GSAP (animacije)", [r"gsap(\.min)?\.js", r"ScrollTrigger"]),
    ("Swiper / Slick (slajderi)", [r"swiper(-bundle)?(\.min)?\.(js|css)", r"slick(\.min)?\.(js|css)"]),
]
FLUXIO_ICONS = [("Font Awesome", r"font-?awesome|fontawesome|\bfa-(solid|regular|brands)\b|\bfa[srb]? fa-"),
                ("Material Icons", r"material-icons|Material\+Icons|material-symbols"), ("Bootstrap Icons", r"bootstrap-icons|\bbi bi-"),
                ("Dashicons", r"dashicons"), ("Ionicons", r"ionicons"), ("Feather / Lucide", r"feather-icons|lucide"),
                ("Elementor ikonice (eicons)", r"\beicon-"), ("SVG sprite", r"<use[^>]+href=\"[^\"]*#")]
FLUXIO_FONT_SVC = [("Google Fonts", r"fonts\.googleapis\.com|fonts\.gstatic\.com"), ("Adobe Fonts (Typekit)", r"use\.typekit\.net|p\.typekit"),
                   ("Bunny Fonts", r"fonts\.bunny\.net"), ("Font Awesome kit", r"kit\.fontawesome")]
FLUXIO_TRACKERS = [("Google Analytics 4", r"gtag/js\?id=G-|['\"]G-[A-Z0-9]{6,}['\"]"), ("Google Tag Manager", r"googletagmanager\.com/gtm\.js|GTM-[A-Z0-9]{4,}"),
                   ("Universal Analytics (ugašen 2023.)", r"google-analytics\.com/analytics\.js|['\"]UA-\d+-\d+['\"]"),
                   ("Meta Pixel", r"connect\.facebook\.net/[^\"']+/fbevents\.js|fbq\(['\"]init"), ("Hotjar", r"static\.hotjar\.com"),
                   ("Microsoft Clarity", r"clarity\.ms/tag"), ("LinkedIn Insight", r"snap\.licdn\.com"), ("TikTok Pixel", r"analytics\.tiktok\.com"),
                   ("Cookie saglasnost (CMP)", r"cookiebot|cookieyes|onetrust|complianz|iubenda|cookie-law-info|termly|cookie-notice")]
FLUXIO_ICON_FONTS = re.compile(r"awesome|icon|dashicons|eicons|material|glyph|fontello|ionicons|bootstrap-icons|lucide|feather|symbols", re.I)
FLUXIO_GENERIC_FONTS = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "inherit", "initial", "unset",
                        "-apple-system", "blinkmacsystemfont", "ui-sans-serif", "ui-serif", "ui-monospace", "emoji", "var"}

# ---------------------------------------------------------------------------
# Boje i veličine
# ---------------------------------------------------------------------------

FLUXIO_NAMED_COLORS = {"white": "#ffffff", "black": "#000000", "red": "#ff0000", "blue": "#0000ff", "green": "#008000",
                       "gray": "#808080", "grey": "#808080", "silver": "#c0c0c0", "yellow": "#ffff00", "orange": "#ffa500",
                       "navy": "#000080", "maroon": "#800000", "purple": "#800080", "teal": "#008080", "olive": "#808000",
                       "lime": "#00ff00", "aqua": "#00ffff", "fuchsia": "#ff00ff", "whitesmoke": "#f5f5f5", "gold": "#ffd700",
                       "darkgray": "#a9a9a9", "lightgray": "#d3d3d3", "lightgrey": "#d3d3d3", "darkblue": "#00008b"}
FLUXIO_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|hsla?\([^)]*\)|\b(" + "|".join(FLUXIO_NAMED_COLORS) + r")\b", re.I)
FLUXIO_COLOR_PROPS = {"color", "background", "background-color", "border", "border-color", "border-top", "border-bottom",
                      "border-left", "border-right", "fill", "stroke", "outline-color", "box-shadow", "text-shadow", "accent-color"}
FLUXIO_BG_PROPS = {"background", "background-color"}


def fluxio_norm_color(v):
    """Boja → '#rrggbb' (ili 'rgba(r,g,b,a)' kad je providna); None za transparent/inherit/var()."""
    v = v.strip().lower()
    if v in FLUXIO_NAMED_COLORS:
        return FLUXIO_NAMED_COLORS[v]
    if v.startswith("#"):
        h = v[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) == 8:
            a = int(h[6:], 16) / 255
            if a == 0:
                return None
            return "#" + h[:6] if a > 0.99 else f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a:.2f})"
        return "#" + h if len(h) == 6 else None
    nums = re.findall(r"[-\d.]+%?", v)
    try:
        if v.startswith("rgb") and len(nums) >= 3:
            rgb = [round(float(x[:-1]) * 2.55) if x.endswith("%") else round(float(x)) for x in nums[:3]]
        elif v.startswith("hsl") and len(nums) >= 3:
            hh, ss, ll = float(nums[0].rstrip("%")) / 360, float(nums[1].rstrip("%")) / 100, float(nums[2].rstrip("%")) / 100
            rgb = [round(c * 255) for c in colorsys.hls_to_rgb(hh % 1, ll, ss)]
        else:
            return None
        a = float(nums[3].rstrip("%")) / (100 if nums[3].endswith("%") else 1) if len(nums) > 3 else 1
    except ValueError:
        return None
    rgb = [max(0, min(255, c)) for c in rgb]
    if a == 0:
        return None
    return "#%02x%02x%02x" % tuple(rgb) if a > 0.99 else f"rgba({rgb[0]},{rgb[1]},{rgb[2]},{a:.2f})"


def fluxio_size_px(v):
    """'1.5rem' → 24.0 (približno: 1rem = 1em = 16px); clamp()/min()/max() → najveća vrednost; None ako nije poznato."""
    v = re.sub(r"var\(--[\w-]+\s*\)", "", v.strip().lower())
    v = re.sub(r"var\(--[\w-]+\s*,", "(", v)               # var(--x, 2rem) → rezervna vrednost
    vals = re.findall(r"(?<![\w-])([\d.]+)(px|rem|em|pt|%|vw)?", v)
    out = []
    for num, unit in vals:
        try:
            n = float(num)
        except ValueError:
            continue
        unit = unit or ("px" if n > 3 else "rem")
        out.append(n if unit == "px" else n * 16 if unit in ("rem", "em") else n * 1.333 if unit == "pt"
                   else n * 0.16 if unit == "%" else n * 14.4 if unit == "vw" else None)
    out = [x for x in out if x]
    if not out:
        return None
    return round(max(out) if v.startswith(("clamp", "max(", "min(")) else out[0], 1)


def fluxio_family(v):
    for part in v.split(","):
        f = part.strip().strip("'\"").strip()
        if (f and f.lower() not in FLUXIO_GENERIC_FONTS and not f.lower().startswith("var(") and len(f) < 40
                and re.fullmatch(r"[\w .\-]+", f)):
            return f[0].upper() + f[1:]
    return None


# ---------------------------------------------------------------------------
# CSS statistika (keširana po CSS fajlu)
# ---------------------------------------------------------------------------

def fluxio_css_stats(css):
    """Statistika jednog CSS teksta: pravila, boje, pozadine, fontovi, veličine, H1–H6, body, !important, media, promenljive."""
    css = re.sub(r"/\*(?!!).*?\*/", "", css or "", flags=re.S)
    st = {"kb": round(len(css) / 1024, 1), "rules": 0, "important": css.count("!important"), "media": len(re.findall(r"@media", css, re.I)),
          "vars_def": len(re.findall(r"--[\w-]+\s*:", css)), "vars_use": css.count("var(--"),
          "colors": Counter(), "bgs": Counter(), "sizes": Counter(), "families": Counter(), "headings": {}, "body": None,
          "selectors": [], "version": {}}
    for name, _, vrx, _, _ in FLUXIO_CSS_FW:
        if vrx:
            m = re.search(vrx, css[:4000], re.I)
            if m:
                st["version"][name] = m.group(1)
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        sel, body = m.group(1).strip(), m.group(2)
        if sel.startswith("@") or not body.strip():
            continue
        st["rules"] += 1
        if len(st["selectors"]) < 4000:
            st["selectors"].append(sel)
        for decl in body.split(";"):
            if ":" not in decl:
                continue
            prop, val = decl.split(":", 1)
            prop, val = prop.strip().lower(), val.replace("!important", "").strip()
            if prop in FLUXIO_COLOR_PROPS:
                for cm in FLUXIO_COLOR_RE.finditer(re.sub(r"var\([^)]*\)", "", val)):
                    c = fluxio_norm_color(cm.group(0))
                    if c:
                        st["colors"][c] += 1
                        if prop in FLUXIO_BG_PROPS:
                            st["bgs"][c] += 1
            elif prop == "font-size":
                px = fluxio_size_px(val)
                if px:
                    st["sizes"][px] += 1
                fluxio_css_heading(st, sel, val, px)
            elif prop == "font-family":
                f = fluxio_family(val)
                if f and not FLUXIO_ICON_FONTS.search(f):
                    st["families"][f] += 1
    return st


def fluxio_css_heading(st, sel, val, px):
    parts = sel.split(",")
    reset = sum(1 for x in parts if re.fullmatch(r"\s*h[1-6]\s*", x)) >= 3          # h1,h2,h3… {font-size:100%}
    for part in parts:
        last = re.split(r"[\s>+~]+", part.strip())[-1].lower()
        last = re.sub(r":.*$", "", last)
        if re.fullmatch(r"h[1-6]", last) or re.fullmatch(r"\.h[1-6]", last):
            tag = last.lstrip(".")
            exact = part.strip().lower() in (tag, f".{tag}") and not reset
            if tag not in st["headings"] or (exact and not st["headings"][tag][2]) or (exact and px and not st["headings"][tag][1]):
                st["headings"][tag] = (val, px, exact)
        elif part.strip().lower() in ("html", "body", ":root") and (st["body"] is None or part.strip().lower() == "body"):
            st["body"] = (val, px)


def fluxio_css_unused(css_stats, soup, select_used, sample=350):
    """Procena neiskorišćenih CSS pravila na stranici (uzorak pravila; pseudo-stanja se ne mogu proveriti)."""
    sels = css_stats.get("selectors") or []
    if not sels:
        return None
    step = max(1, len(sels) // sample)
    used = unused = 0
    for sel in sels[::step][:sample]:
        r = select_used(soup, sel)
        if r is True:
            used += 1
        elif r is False:
            unused += 1
    return round(100 * unused / (used + unused)) if used + unused >= 20 else None


# ---------------------------------------------------------------------------
# Mere po stranici (poziva fluxio_core)
# ---------------------------------------------------------------------------

def fluxio_design_html(soup, raw, final):
    """Korak 1 — pre brisanja <script>/<style>: klase, tehnologije, inline stilovi."""
    d = {}
    els = soup.find_all(True)
    classes = Counter()
    with_class = 0
    max_cls = 0
    for e in els:
        cl = e.get("class") or []
        if cl:
            with_class += 1
            max_cls = max(max_cls, len(cl))
            classes.update(cl)
    total = sum(classes.values())
    d.update(classes_total=total, classes_unique=len(classes), el_with_class=with_class,
             classes_per_el=round(total / with_class, 1) if with_class else 0, classes_max=max_cls,
             bem=sum(1 for c in classes if "__" in c or "--" in c), ids=sum(1 for e in els if e.get("id")),
             style_attrs=sum(1 for e in els if e.has_attr("style")))
    head = raw[:800000]
    srcs = " ".join([s.get("src", "") for s in soup.find_all("script", src=True)] +
                    [l.get("href", "") for l in soup.find_all("link", href=True)])
    fw = []
    for name, urlrx, _, crx, minhits in FLUXIO_CSS_FW:
        hits = sum(1 for c in classes if any(re.search(rx, c) for rx in crx)) if crx else 0
        by_url = bool(urlrx and re.search(urlrx, srcs, re.I))
        if by_url or (crx and minhits and hits >= minhits):
            fw.append({"name": name, "hits": hits, "url": by_url})
    # isti zapis (npr. Bootstrap 6 i Tailwind: „md:py-5“) → zadrži jači, osim ako je slabiji potvrđen URL-om fajla
    top = max((f["hits"] for f in fw), default=0)
    fw = [f for f in fw if f["url"] or not top or f["hits"] * 3 >= top]
    d["frameworks"] = fw
    d["builders"] = [n for n, crx, urlrx in FLUXIO_BUILDERS
                     if (crx and sum(1 for c in classes if any(re.search(rx, c) for rx in crx)) >= 3)
                     or (urlrx and re.search(urlrx, srcs, re.I))]
    d["js"] = [n for n, rxs in FLUXIO_JS_FW if any(re.search(rx, head, re.I) for rx in rxs)]
    d["icons"] = [n for n, rx in FLUXIO_ICONS if re.search(rx, head, re.I)]
    d["fontsvc"] = [n for n, rx in FLUXIO_FONT_SVC if re.search(rx, head, re.I)]
    d["trackers"] = [n for n, rx in FLUXIO_TRACKERS if re.search(rx, head, re.I)]
    # inline stilovi (style="…") — boje i veličine se dodaju CSS statistici
    inline = " ".join(f"x{{{e['style']}}}" for e in els if e.has_attr("style"))
    d["_inline_css"] = inline[:300000]
    d["html_kb"] = round(len(raw.encode("utf-8", "ignore")) / 1024, 1)
    return d


def fluxio_design_css(d, css_items, soup, text, select_used, cache=None, lock=None):
    """Korak 2 — posle preuzimanja CSS-a: zbir CSS statistike stranice, procena neiskorišćenog CSS-a, tekst vs. HTML."""
    agg = {"rules": 0, "important": 0, "media": 0, "vars_def": 0, "vars_use": 0, "css_kb": 0.0}
    colors, bgs, sizes, fams = Counter(), Counter(), Counter(), Counter()
    headings, body, versions, unused = {}, None, {}, []
    inline = d.pop("_inline_css", "")
    for url, css in list(css_items) + [("inline", inline)]:
        if not css:
            continue
        key = "cssstat:" + url
        st = None
        if cache is not None and url not in ("inline", "style"):
            with lock:
                st = cache.get(key)
        if st is None:
            st = fluxio_css_stats(css)
            if cache is not None and url not in ("inline", "style"):
                with lock:
                    cache[key] = st
        for k in ("rules", "important", "media", "vars_def", "vars_use"):
            agg[k] += st[k]
        if url not in ("inline",):
            agg["css_kb"] += st["kb"]
        colors.update(st["colors"])
        bgs.update(st["bgs"])
        sizes.update(st["sizes"])
        fams.update(st["families"])
        versions.update(st["version"])
        for tag, v in st["headings"].items():
            if tag not in headings or (v[2] and not headings[tag][2]):
                headings[tag] = v
        if st["body"] and (body is None):
            body = st["body"]
        if url.startswith("http") and st["rules"] >= 20:
            ukey = "cssunused:" + url
            u = None
            if cache is not None:
                with lock:
                    u = cache.get(ukey)
            if u is None:
                u = fluxio_css_unused(st, soup, select_used)
                if cache is not None:
                    with lock:
                        cache[ukey] = u if u is not None else -1
            if u is not None and u >= 0:
                unused.append((u, st["rules"]))
    for f in d.get("frameworks", []):
        if f["name"] in versions:
            f["version"] = versions[f["name"]]
    tb = len((text or "").encode("utf-8"))
    d.update(agg)
    d["css_kb"] = round(d["css_kb"], 1)
    d.update(colors=colors.most_common(40), ncolors=len(colors), bgs=bgs.most_common(24), nbgs=len(bgs),
             sizes=sorted(sizes), nsizes=len(sizes), families=fams.most_common(10), nfamilies=len(fams),
             headings={k: [v[0], v[1]] for k, v in headings.items()}, body=list(body) if body else None,
             unused_css=round(sum(u * n for u, n in unused) / sum(n for _, n in unused)) if unused else None,
             text_kb=round(tb / 1024, 1), text_ratio=round(100 * tb / (d.get("html_kb", 0) * 1024), 1) if d.get("html_kb") else 0)
    return d


# ---------------------------------------------------------------------------
# JS render (Chromium) — stvarne, izračunate vrednosti (dodaje se u FLUXIO_JS_METRICS)
# ---------------------------------------------------------------------------

FLUXIO_JS_DESIGN = r"""(function(){try{
 function rgb(c){var m=String(c).match(/rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?/);return m?[+m[1],+m[2],+m[3],m[4]===undefined?1:+m[4]]:null;}
 function hx(v){var q=Math.round(v).toString(16);return q.length<2?'0'+q:q;}
 function hex(c){var r=rgb(c);if(!r||r[3]===0)return null;var h='#'+hx(r[0])+hx(r[1])+hx(r[2]);return r[3]<0.99?h+'@'+r[3].toFixed(2):h;}
 function lum(c){var a=[c[0],c[1],c[2]].map(function(v){v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4);});return 0.2126*a[0]+0.7152*a[1]+0.0722*a[2];}
 function bgOf(e){while(e&&e.nodeType===1){var s=getComputedStyle(e);if(s.backgroundImage&&s.backgroundImage!=='none')return 'img';var c=rgb(s.backgroundColor);if(c&&c[3]>0.5)return c;e=e.parentElement;}return [255,255,255,1];}
 function fam(s){return String(s).split(',')[0].replace(/["']/g,'').trim();}
 var H={};['h1','h2','h3','h4','h5','h6'].forEach(function(t){var e=document.querySelector(t);if(e){var s=getComputedStyle(e);H[t]={size:parseFloat(s.fontSize),weight:s.fontWeight,font:fam(s.fontFamily),color:hex(s.color),lh:s.lineHeight,n:document.querySelectorAll(t).length};}});
 var bs=document.body?getComputedStyle(document.body):null;
 var pe=document.querySelector('main p, article p, .entry-content p, p');var ps=pe?getComputedStyle(pe):null;
 var colors={},bgs={},fonts={},sizes={};var els=document.body?document.body.getElementsByTagName('*'):[];var lim=Math.min(els.length,4000);
 var checked=0,fails=0,ex=[],small=0,textEls=0;
 for(var i=0;i<lim;i++){var e=els[i];if(/^(SCRIPT|STYLE|NOSCRIPT|SVG|PATH)$/i.test(e.tagName))continue;var s=getComputedStyle(e);if(s.display==='none'||s.visibility==='hidden')continue;
  var bg=hex(s.backgroundColor);if(bg)bgs[bg]=(bgs[bg]||0)+1;
  var own='';for(var k=0;k<e.childNodes.length;k++){var n=e.childNodes[k];if(n.nodeType===3)own+=n.nodeValue;}own=own.trim();
  if(!own)continue;textEls++;
  var c=hex(s.color);if(c)colors[c]=(colors[c]||0)+1;var f=fam(s.fontFamily);fonts[f]=(fonts[f]||0)+1;
  var fs=parseFloat(s.fontSize);sizes[fs]=(sizes[fs]||0)+1;if(fs<12)small++;
  if(checked<500){var fg=rgb(s.color),b=bgOf(e);if(fg&&b!=='img'){checked++;var l1=lum(fg),l2=lum(b),r=(Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05);
   var big=fs>=24||(fs>=18.66&&parseInt(s.fontWeight)>=700);if(r<(big?3:4.5)){fails++;if(ex.length<10)ex.push([own.slice(0,60),Math.round(r*100)/100,hex(s.color),'#'+hx(b[0])+hx(b[1])+hx(b[2]),Math.round(fs)]);}}}}
 function top(o,n){return Object.keys(o).map(function(k){return [k,o[k]];}).sort(function(a,b){return b[1]-a[1];}).slice(0,n);}
 return {h:H,body:bs?parseFloat(bs.fontSize):0,body_font:bs?fam(bs.fontFamily):'',body_lh:bs?bs.lineHeight:'',p:ps?parseFloat(ps.fontSize):0,
  p_lh:ps?ps.lineHeight:'',colors:top(colors,24),bgs:top(bgs,24),fonts:top(fonts,10),sizes:top(sizes,30),ncolors:Object.keys(colors).length,
  nbgs:Object.keys(bgs).length,nfonts:Object.keys(fonts).length,nsizes:Object.keys(sizes).length,checked:checked,fails:fails,ex:ex,
  small:small,text_els:textEls,els:els.length};
}catch(err){return {error:String(err)};}})()"""


# ---------------------------------------------------------------------------
# Prikaz: redovi po stranici i zbir za sajt
# ---------------------------------------------------------------------------

FLUXIO_DESIGN_COLUMNS = ["URL", "CSS framework", "Page builder", "JS framework", "HTML (KB)", "Tekst (KB)", "Tekst / HTML %", "Reči",
                         "DOM elemenata", "Klase (jedinstvene)", "Klasa po elementu", "style=\"…\" atributa", "CSS fajlova", "CSS (KB)",
                         "JS (KB)", "Neiskorišćen CSS ~%", "CSS pravila", "!important", "Media upita", "CSS promenljivih",
                         "Boja", "Pozadina", "Font familija", "Veličina fonta", "H1", "H2", "H3", "Osnovni font", "Kontrast (greške)",
                         "Ikonice", "Fontovi (servis)", "Praćenje / kolačići", "Izvor stilova"]


def fluxio_fw_label(d):
    return ", ".join(f["name"] + (f" {f['version']}" if f.get("version") else "") for f in d.get("frameworks", [])) or "Custom (bez framework-a)"


def fluxio_px(v):
    return f"{v:g} px" if isinstance(v, (int, float)) and v else ""


def fluxio_heading_cell(p, tag):
    rd = ((p.get("render") or {}).get("design") or {}).get("h", {})
    if rd.get(tag):
        h = rd[tag]
        return f"{h['size']:g} px · {h['weight']} · {h['font']}"
    d = p.get("design") or {}
    if tag in d.get("headings", {}):
        val, px = d["headings"][tag]
        if not px or str(val).endswith("px"):
            return f"{val} (CSS)"
        return f"{val} (~{px:g} px, CSS)"
    return ""


def fluxio_design_rows(pages):
    rows = []
    for p in pages:
        d = p.get("design")
        if not d:
            continue
        m = p["meta"][0] if p.get("meta") else {}
        q = p.get("quality") or {}
        rd = (p.get("render") or {}).get("design") or {}
        js_kb = sum(a.get("Veličina (KB)") or 0 for a in p.get("assets", []) if a.get("Tip") == "JS" and isinstance(a.get("Veličina (KB)"), float))
        css_kb = sum(a.get("Veličina (KB)") or 0 for a in p.get("assets", []) if a.get("Tip") in ("CSS", "Font (CSS)") and isinstance(a.get("Veličina (KB)"), float))
        ratio = d.get("text_ratio", 0)
        body = (fluxio_px(rd.get("p") or rd.get("body")) + f" · {rd.get('body_font', '')}") if rd.get("body") else \
            (f"{d['body'][0]} (CSS)" if d.get("body") else "")
        rows.append({
            "URL": p["url"], "CSS framework": fluxio_fw_label(d), "Page builder": ", ".join(d.get("builders", [])),
            "JS framework": ", ".join(d.get("js", [])), "HTML (KB)": d.get("html_kb", 0), "Tekst (KB)": d.get("text_kb", 0),
            "Tekst / HTML %": ratio, "Reči": m.get("Broj reči", ""), "DOM elemenata": q.get("dom_nodes", ""),
            "Klase (jedinstvene)": f"{d.get('classes_total', 0)} ({d.get('classes_unique', 0)})", "Klasa po elementu": d.get("classes_per_el", 0),
            "style=\"…\" atributa": d.get("style_attrs", 0), "CSS fajlova": q.get("css_files", ""), "CSS (KB)": round(css_kb, 1),
            "JS (KB)": round(js_kb, 1), "Neiskorišćen CSS ~%": d.get("unused_css") if d.get("unused_css") is not None else "",
            "CSS pravila": d.get("rules", 0), "!important": d.get("important", 0), "Media upita": d.get("media", 0),
            "CSS promenljivih": d.get("vars_def", 0),
            "Boja": rd.get("ncolors", d.get("ncolors", 0)), "Pozadina": rd.get("nbgs", d.get("nbgs", 0)),
            "Font familija": rd.get("nfonts", d.get("nfamilies", 0)), "Veličina fonta": rd.get("nsizes", d.get("nsizes", 0)),
            "H1": fluxio_heading_cell(p, "h1"), "H2": fluxio_heading_cell(p, "h2"), "H3": fluxio_heading_cell(p, "h3"),
            "Osnovni font": body, "Kontrast (greške)": (f"{rd['fails']} od {rd['checked']}" if rd.get("checked") else ""),
            "Ikonice": ", ".join(d.get("icons", [])), "Fontovi (servis)": ", ".join(d.get("fontsvc", [])),
            "Praćenje / kolačići": ", ".join(d.get("trackers", [])),
            "Izvor stilova": "Chromium (izračunato)" if rd.get("checked") is not None and not rd.get("error") else "CSS (deklarisano)",
            "_ratio": ratio})
    return rows


def fluxio_design_site(pages):
    """Zbir za ceo sajt (kumulativno)."""
    ds = [(p, p["design"]) for p in pages if p.get("design")]
    if not ds:
        return None
    n = len(ds)
    cnt = lambda key: Counter(x for _, d in ds for x in (d.get(key) or []))
    fw = Counter()
    fwv = {}
    for _, d in ds:
        for f in d.get("frameworks", []):
            fw[f["name"]] += 1
            if f.get("version"):
                fwv[f["name"]] = f["version"]
    colors, bgs, fams, sizes = Counter(), Counter(), Counter(), set()
    r_colors, r_bgs, r_fonts, r_sizes = Counter(), Counter(), Counter(), Counter()
    heads, rheads = {}, {}
    rendered = 0
    contrast = [0, 0]
    ex = []
    for p, d in ds:
        colors.update(dict(d.get("colors", [])))
        bgs.update(dict(d.get("bgs", [])))
        fams.update(dict(d.get("families", [])))
        sizes.update(d.get("sizes", []))
        for t, v in (d.get("headings") or {}).items():
            heads.setdefault(t, Counter())[v[1]] += 1
        rd = (p.get("render") or {}).get("design") or {}
        if rd.get("text_els") is not None and not rd.get("error"):
            rendered += 1
            r_colors.update(dict(rd.get("colors", [])))
            r_bgs.update(dict(rd.get("bgs", [])))
            r_fonts.update(dict(rd.get("fonts", [])))
            r_sizes.update({float(k): v for k, v in rd.get("sizes", [])})
            for t, h in (rd.get("h") or {}).items():
                rheads.setdefault(t, Counter())[(h["size"], h["weight"], h["font"])] += 1
            contrast[0] += rd.get("checked", 0)
            contrast[1] += rd.get("fails", 0)
            for e in rd.get("ex", [])[:2]:
                if len(ex) < 12:
                    ex.append([p["url"]] + e)
    avg = lambda key: round(sum((d.get(key) or 0) for _, d in ds) / n, 1)
    quality = [p.get("quality") or {} for p, _ in ds]
    unused = [d["unused_css"] for _, d in ds if d.get("unused_css") is not None]
    css_unique = {}
    js_unique = {}
    for p, _ in ds:
        for a in p.get("assets", []):
            kb = a.get("Veličina (KB)")
            if isinstance(kb, float):
                if a.get("Tip") in ("CSS", "Font (CSS)"):
                    css_unique[a["Asset"]] = kb
                elif a.get("Tip") == "JS":
                    js_unique[a["Asset"]] = kb
    return {
        "pages": n, "rendered": rendered,
        "frameworks": [(k, v, fwv.get(k, "")) for k, v in fw.most_common()], "builders": cnt("builders").most_common(),
        "js": cnt("js").most_common(), "icons": cnt("icons").most_common(), "fontsvc": cnt("fontsvc").most_common(),
        "trackers": cnt("trackers").most_common(),
        "colors": (r_colors or colors).most_common(24), "bgs": (r_bgs or bgs).most_common(16),
        "ncolors": len(r_colors or colors), "nbgs": len(r_bgs or bgs), "css_colors": len(colors),
        "families": (r_fonts or fams).most_common(8), "sizes": sorted(r_sizes) if r_sizes else sorted(sizes),
        "headings": {t: c.most_common(1)[0][0] for t, c in sorted(rheads.items())} if rheads else
                    {t: c.most_common(1)[0][0] for t, c in sorted(heads.items())},
        "headings_src": "Chromium" if rheads else "CSS",
        "html_kb": avg("html_kb"), "text_kb": avg("text_kb"), "text_ratio": avg("text_ratio"),
        "dom": round(sum(q.get("dom_nodes", 0) for q in quality) / n), "dom_max": max((q.get("dom_nodes", 0) for q in quality), default=0),
        "classes_per_el": avg("classes_per_el"), "classes_unique": max((d.get("classes_unique", 0) for _, d in ds), default=0),
        "style_attrs": avg("style_attrs"), "rules": max((d.get("rules", 0) for _, d in ds), default=0),
        "important": max((d.get("important", 0) for _, d in ds), default=0), "media": max((d.get("media", 0) for _, d in ds), default=0),
        "vars_def": max((d.get("vars_def", 0) for _, d in ds), default=0),
        "css_files": len(css_unique), "css_kb": round(sum(css_unique.values()), 1), "js_files": len(js_unique),
        "js_kb": round(sum(js_unique.values()), 1), "unused_css": round(sum(unused) / len(unused)) if unused else None,
        "contrast": contrast, "contrast_ex": ex,
        "bem": sum(1 for _, d in ds if d.get("bem", 0) > 20),
    }


def fluxio_swatches(colors, size=20, per_row=12):
    cells = []
    for c, k in colors:
        col = c.split("@")[0]
        if col.startswith("rgba"):
            m = re.findall(r"[\d.]+", col)
            col = "#%02x%02x%02x" % tuple(int(float(x)) for x in m[:3])
        cells.append(f"<td width='{size}' height='{size}' bgcolor='{col}' title='{c} ({k})' style='border:1px solid #d1d5db'></td>"
                     f"<td nowrap style='font-size:8pt;color:#677080;padding:0 8px 0 3px'>{htmlmod.escape(c.split('@')[0])}</td>")
    rows = ["<tr>" + "".join(cells[i:i + per_row // 2]) + "</tr>" for i in range(0, len(cells), per_row // 2)]
    return "<table cellspacing='2' cellpadding='0'>" + "".join(rows) + "</table>"


def fluxio_design_html_section(s, rows=None, pdf=False, max_rows=20, e=htmlmod.escape, swatch_cols=12):
    """HTML sekcija „Dizajn sistem i kod“ za izveštaje (i panel modula)."""
    if not s:
        return "<p>Nema podataka o dizajnu — pokrenite analizu ponovo.</p>"
    h = []
    a = h.append
    lst = lambda items: ", ".join(f"{e(k)}{(' ' + e(str(v3))) if v3 else ''} <span style='color:#677080'>({v}/{s['pages']})</span>"
                                  for k, v, *rest in items for v3 in [(rest[0] if rest else '')]) or "<span style='color:#677080'>—</span>"
    a("<table class='data' width='100%' cellspacing='0' cellpadding='6'>")
    for label, val in (("CSS framework", lst(s["frameworks"]) if s["frameworks"] else "Custom CSS (bez poznatog framework-a)"),
                       ("Page builder / CMS editor", lst(s["builders"])), ("JavaScript", lst(s["js"])), ("Ikonice", lst(s["icons"])),
                       ("Servisi fontova", lst(s["fontsvc"])), ("Analitika, pikseli, kolačići", lst(s["trackers"]))):
        a(f"<tr><td width='28%'><b>{label}</b></td><td>{val}</td></tr>")
    a("</table>")
    src = "izračunato u pregledaču (Chromium)" if s["rendered"] else "deklarisano u CSS-u (za stvarne vrednosti pokrenite JS render)"
    a(f"<h3>Boje — {s['ncolors']} različitih boja teksta/elemenata, {s['nbgs']} pozadina</h3>"
      f"<p class='muted'>Izvor: {src}. Preporuka dizajn sistema: 1–2 glavne boje, 1 akcenat, 4–6 neutralnih nijansi.</p>")
    a("<p><b>Najčešće boje</b></p>" + fluxio_swatches(s["colors"], per_row=swatch_cols))
    a("<p><b>Pozadine</b></p>" + fluxio_swatches(s["bgs"], per_row=swatch_cols))
    fams = ", ".join(f"{e(f)} ({c})" for f, c in s["families"]) or "—"
    sizes = ", ".join(f"{x:g}" for x in s["sizes"][:40]) or "—"
    a(f"<h3>Tipografija</h3><table class='data' width='100%' cellspacing='0' cellpadding='6'>"
      f"<tr><td width='28%'><b>Familije fontova</b></td><td>{fams}</td></tr>"
      f"<tr><td><b>Skala veličina (px)</b></td><td>{sizes} <span style='color:#677080'>({len(s['sizes'])} različitih)</span></td></tr>")
    if s["headings"]:
        hv = []
        for t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            v = s["headings"].get(t)
            if v is None:
                continue
            hv.append(f"<b>{t.upper()}</b> {v[0]:g} px · {v[1]} · {e(str(v[2]))}" if isinstance(v, tuple) and len(v) == 3
                      else f"<b>{t.upper()}</b> ~{v:g} px" if isinstance(v, (int, float)) else f"<b>{t.upper()}</b> {e(str(v))}")
        a(f"<tr><td><b>Naslovi ({s['headings_src']})</b></td><td>{' &nbsp;·&nbsp; '.join(hv)}</td></tr>")
    a("</table>")
    c = s["contrast"]
    if c[0]:
        col = "#12a06c" if not c[1] else "#e0464c"
        a(f"<p><b>Kontrast teksta (WCAG 1.4.3):</b> <b style='color:{col}'>{c[1]} od {c[0]}</b> proverenih tekstova ispod praga 4,5:1 (3:1 za veliki tekst).</p>")
        if c[1] and s["contrast_ex"]:
            a("<table class='data' width='100%' cellspacing='0' cellpadding='5'><tr><th bgcolor='#12151a'><font color='#ffffff'>Tekst</font></th>"
              "<th bgcolor='#12151a'><font color='#ffffff'>Odnos</font></th><th bgcolor='#12151a'><font color='#ffffff'>Boje</font></th>"
              "<th bgcolor='#12151a'><font color='#ffffff'>Stranica</font></th></tr>")
            for url, txt, ratio, fg, bg, fs in s["contrast_ex"][:6 if pdf else 10]:
                a(f"<tr><td bgcolor='{bg}'><font color='{fg.split('@')[0]}'>{e(txt)}</font></td><td>{ratio}:1 ({fs}px)</td>"
                  f"<td>{e(fg)} na {e(bg)}</td><td class='url'>{e(url)}</td></tr>")
            a("</table>")
    a("<h3>Kod i sadržaj</h3><table class='data' width='100%' cellspacing='0' cellpadding='6'>")
    unused = f"~{s['unused_css']}%" if s["unused_css"] is not None else "—"
    for label, val in (
            ("HTML po stranici (prosek)", f"{s['html_kb']} KB, od toga vidljiv tekst {s['text_kb']} KB — <b>{s['text_ratio']}%</b> teksta"),
            ("DOM elemenata", f"prosek {s['dom']}, najviše {s['dom_max']}"),
            ("Klase", f"{s['classes_per_el']} po elementu (prosek), do {s['classes_unique']} različitih po stranici"
                      + (f"; BEM imenovanje na {s['bem']} stranica" if s["bem"] else "")),
            ("Inline stilovi", f"{s['style_attrs']} style=\"…\" atributa po stranici (prosek)"),
            ("CSS", f"{s['css_files']} fajlova, {s['css_kb']} KB · do {s['rules']} pravila po stranici · neiskorišćeno {unused} (procena)"),
            ("Održavanje CSS-a", f"!important: {s['important']} · media upita: {s['media']} · CSS promenljivih: {s['vars_def']}"),
            ("JavaScript", f"{s['js_files']} fajlova, {s['js_kb']} KB")):
        a(f"<tr><td width='28%'><b>{label}</b></td><td>{val}</td></tr>")
    a("</table>")
    if rows:
        shown = sorted(rows, key=lambda r: -(r["HTML (KB)"] or 0))[:max_rows]
        cols = ["URL", "CSS framework", "HTML (KB)", "Tekst / HTML %", "DOM elemenata", "Neiskorišćen CSS ~%", "Boja", "Font familija", "H1"]
        a(f"<h3>Po stranicama{' (najveće po HTML-u)' if len(rows) > max_rows else ''}</h3><table class='data' width='100%' cellspacing='0' cellpadding='5'>"
          + "<tr>" + "".join(f"<th bgcolor='#12151a'><font color='#ffffff'>{e(c)}</font></th>" for c in cols) + "</tr>")
        for r in shown:
            a("<tr>" + "".join(f"<td{' class=url' if c == 'URL' else ''}>{e(str(r.get(c, '')))}</td>" for c in cols) + "</tr>")
        a("</table>")
    return "".join(h)
