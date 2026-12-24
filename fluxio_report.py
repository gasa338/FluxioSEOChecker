"""
fluxIO systems — izveštaj za klijenta: statistika sajta, lista problema po prioritetu, skor i HTML izveštaj.
HTML je pisan tabelama da bi isto izgledao u pregledaču i u PDF-u (QTextDocument).
"""
import datetime
import html
from collections import Counter
from urllib.parse import urlparse

import fluxio_core as fc
from fluxio_config import FLUXIO_APP_NAME, FLUXIO_COMPANY, FLUXIO_VERSION, FLUXIO_WEBSITE

FLUXIO_CATEGORIES = ["Indeksiranje", "Sadržaj i meta", "Slike i mediji", "Performanse", "Tehnička podešavanja"]
FLUXIO_SEVERITY = {"Kritično": ("#e0464c", "#fdecec", 12), "Upozorenje": ("#c98400", "#fdf3df", 5),
                   "Info": ("#3e63dd", "#eaefff", 1.5)}
FLUXIO_GRADES = [(90, "A", "Odlično"), (75, "B", "Dobro"), (60, "C", "Solidno"), (40, "D", "Slabo"), (0, "E", "Kritično")]


def fluxio_domains(pages):
    return list(dict.fromkeys(fc.fluxio_base(p["url"]) for p in pages))


def fluxio_domain_pages(pages, domain):
    return [p for p in pages if not domain or fc.fluxio_base(p["url"]) == domain]


def fluxio_grade(score):
    for limit, grade, label in FLUXIO_GRADES:
        if score >= limit:
            return grade, label
    return "E", "Kritično"


def fluxio_metas(pages):
    return [p["meta"][0] for p in pages if p.get("meta")]


def fluxio_vital_on_site(v, pages):
    """PageSpeed test pripada sajtu ako je isti domen (test može biti i za stranicu van osnovne analize)."""
    bases = {fc.fluxio_base(p["url"]) for p in pages}
    return fc.fluxio_base(v.get("URL", "")) in bases


def fluxio_site_stats(pages, robots, vitals):
    metas = fluxio_metas(pages)
    html_ok = [m for m in metas if m.get("Status") == 200 and m.get("Platforma")]
    images = [r for p in pages for r in p.get("images", [])]
    assets = [r for p in pages for r in p.get("assets", [])]
    links = [r for p in pages for r in p.get("links", [])]
    times = [m["Vreme (ms)"] for m in metas if isinstance(m.get("Vreme (ms)"), int)]
    weights = [m["Težina stranice (KB)"] for m in html_ok if isinstance(m.get("Težina stranice (KB)"), (int, float))]
    words = [m["Broj reči"] for m in html_ok if isinstance(m.get("Broj reči"), int)]
    status = Counter(str(m.get("Status", "?")) for m in metas)
    return {
        "pages": len(metas), "html": len(html_ok),
        "indexable": sum(1 for m in metas if m.get("Indeksabilnost") == "Indeksabilna"),
        "errors": sum(1 for m in metas if not isinstance(m.get("Status"), int) or m["Status"] >= 400),
        "redirects": sum(1 for m in metas if m.get("Redirect")),
        "status": status,
        "avg_ms": round(sum(times) / len(times)) if times else 0,
        "avg_kb": round(sum(weights) / len(weights)) if weights else 0,
        "avg_words": round(sum(words) / len(words)) if words else 0,
        "platform": Counter(m.get("Platforma") for m in html_ok).most_common(1)[0][0] if html_ok else "—",
        "https": all(str(m.get("HTTPS", "")).startswith("Da") for m in html_ok) if html_ok else False,
        "images": len(images), "img_tags": sum(1 for i in images if i.get("Tip") == "IMG"),
        "img_bg": sum(1 for i in images if str(i.get("Tip", "")).startswith("Pozadina")),
        "img_no_alt": sum(1 for i in images if i.get("ALT status") == "Nema alt"),
        "assets": len(assets), "links_int": sum(1 for l in links if l.get("Tip") == "Interni"),
        "links_ext": sum(1 for l in links if l.get("Tip") == "Eksterni"),
        "schema_types": Counter(t.strip() for p in pages for s in p.get("schema", []) for t in str(s.get("@type", "")).split(",") if t.strip()),
        "vitals": [v for v in vitals if v.get("Status") == "OK" and fluxio_vital_on_site(v, pages)],
        "robots": [robots[d] for d in fluxio_domains(pages) if d in robots],
    }


# ---------------------------------------------------------------------------
# Registar provera — svaka provera ima stabilan ID (koristi se u podešavanjima projekta)
# (prioritet, oblast, naslov — može sadržati {pragove}, zašto je bitno, preporuka, osnov: "pages"/"site")
# ---------------------------------------------------------------------------
FLUXIO_CHECKS = {
    # Indeksiranje
    "http_errors": ("Kritično", "Indeksiranje", "Stranice sa greškom (4xx / 5xx / nedostupne)",
                    "Posetioci i Google dobijaju grešku umesto sadržaja; gubi se poverenje i pozicije.",
                    "Vratite sadržaj ili postavite 301 preusmerenje na najbližu odgovarajuću stranicu i ispravite linkove."),
    "redirects": ("Upozorenje", "Indeksiranje", "Stranice koje se preusmeravaju (3xx)",
                  "Svako preusmerenje usporava učitavanje i troši budžet indeksiranja.",
                  "U menijima, linkovima i sitemap-u koristite konačne URL-ove."),
    "not_indexable": ("Upozorenje", "Indeksiranje", "Stranice koje Google ne može da indeksira",
                      "Ove stranice se ne pojavljuju u pretrazi (noindex, canonical na drugi URL ili blokada u robots.txt).",
                      "Ako stranica treba u pretragu — uklonite noindex/blokadu i postavite self-canonical. Ako je to namerno, "
                      "označite je u Podešavanjima projekta → Namerno, pa se neće računati kao greška."),
    "no_canonical": ("Upozorenje", "Indeksiranje", "Nedostaje canonical tag",
                     "Bez canonical taga Google sam bira glavnu verziju stranice (npr. sa ili bez parametara).",
                     'Dodajte <link rel="canonical" href="…"> sa punim URL-om same stranice.'),
    "no_inlinks": ("Info", "Indeksiranje", "Stranice bez unutrašnjih linkova (u okviru analize)",
                   "Stranice na koje ne vodi nijedan link teže se pronalaze i dobijaju manje autoriteta.",
                   "Povežite ih iz menija, kategorija ili srodnih tekstova."),
    # Sadržaj i meta
    "no_title": ("Kritično", "Sadržaj i meta", "Nedostaje title",
                 "Title je naslov u rezultatima pretrage — bez njega Google sam smišlja naslov.",
                 "Napišite jedinstven title od {title_min}–{title_max} karaktera sa glavnom ključnom reči na početku."),
    "title_length": ("Upozorenje", "Sadržaj i meta", "Title kraći od {title_min} ili duži od {title_max} karaktera",
                     "Predugačak naslov se seče u rezultatima, prekratak ne opisuje stranicu.", "Ciljajte {title_min}–{title_max} karaktera."),
    "title_duplicate": ("Upozorenje", "Sadržaj i meta", "Duplirani title",
                        "Više stranica sa istim naslovom se međusobno takmiči u pretrazi.", "Svaka stranica treba jedinstven naslov."),
    "no_description": ("Upozorenje", "Sadržaj i meta", "Nedostaje meta description",
                       "Opis ispod naslova u Google-u utiče na to da li će korisnik kliknuti.",
                       "Napišite privlačan opis od {desc_min}–{desc_max} karaktera sa pozivom na akciju."),
    "desc_length": ("Info", "Sadržaj i meta", "Meta description kraći od {desc_min} ili duži od {desc_max} karaktera",
                    "Predugački opisi se seku, prekratki ne koriste prostor.", "Ciljajte {desc_min}–{desc_max} karaktera."),
    "desc_duplicate": ("Upozorenje", "Sadržaj i meta", "Duplirani meta description",
                       "Isti opis na više stranica smanjuje relevantnost.", "Napišite poseban opis za svaku stranicu."),
    "no_h1": ("Kritično", "Sadržaj i meta", "Nedostaje H1 naslov",
              "H1 je glavni naslov stranice — pomaže Google-u i čitaocima da razumeju temu.", "Dodajte jedan H1 koji opisuje sadržaj stranice."),
    "multi_h1": ("Upozorenje", "Sadržaj i meta", "Više H1 naslova na stranici",
                 "Više glavnih naslova razvodnjava temu stranice.", "Ostavite jedan H1, ostale pretvorite u H2/H3."),
    "heading_skip": ("Info", "Sadržaj i meta", "Preskočeni nivoi naslova (npr. H2 → H4)",
                     "Narušena hijerarhija otežava razumevanje strukture (i čitačima ekrana).", "Ređajte naslove redom: H1 → H2 → H3."),
    "thin_content": ("Upozorenje", "Sadržaj i meta", "Malo tekstualnog sadržaja (manje od {thin_words} reči)",
                     "Stranice sa malo teksta teže se rangiraju za konkurentne pojmove.",
                     "Proširite sadržaj korisnim informacijama: opis usluge, pitanja i odgovori, primeri."),
    "js_content": ("Upozorenje", "Sadržaj i meta", "Sadržaj se učitava JavaScript-om",
                   "Sirovi HTML skoro nema teksta — Google mora da renderuje stranicu, što je sporije i nepouzdanije.",
                   "Uvedite server-side rendering (SSR) ili pre-rendering za važne stranice."),
    "no_og_image": ("Info", "Sadržaj i meta", "Nedostaje og:image (slika za deljenje)",
                    "Pri deljenju na društvenim mrežama link se prikazuje bez slike.", "Dodajte og:image (preporuka 1200×630 px)."),
    "generic_anchor": ("Info", "Sadržaj i meta", "Generički tekst linkova (\"klikni ovde\", \"više\")",
                       "Tekst linka govori Google-u o čemu je odredišna stranica.", "Koristite opisne tekstove linkova."),
    # Slike i mediji
    "img_broken": ("Kritično", "Slike i mediji", "Slike koje ne postoje (greška pri učitavanju)",
                   "Pokvarene slike izgledaju neprofesionalno i troše zahteve.", "Zamenite ili uklonite slike koje vraćaju grešku."),
    "img_critical": ("Kritično", "Slike i mediji", "Veoma teške slike (više od {img_crit_kb} KB)",
                     "Teške slike su najčešći uzrok sporog sajta, naročito na mobilnom internetu.",
                     "Smanjite dimenzije na stvarnu veličinu prikaza i konvertujte u WebP/AVIF (cilj: ispod {img_warn_kb} KB)."),
    "img_heavy": ("Upozorenje", "Slike i mediji", "Teške slike ({img_warn_kb}–{img_crit_kb} KB)",
                  "Svaka teža slika produžava učitavanje.", "Kompresujte slike i koristite moderne formate."),
    "img_no_alt": ("Upozorenje", "Slike i mediji", "Slike bez alt teksta",
                   "Alt tekst opisuje sliku Google-u i slepim korisnicima; bez njega slike ne donose posete iz Google Images.",
                   "Dodajte kratak opis svake sadržajne slike (dekorativne mogu imati alt=\"\")."),
    "img_generic_alt": ("Info", "Slike i mediji", "Generički alt tekst (npr. \"logo\", \"IMG_1234\")",
                        "Generički opis ne govori ništa o sadržaju slike.", "Opišite šta se vidi na slici, prirodnim jezikom."),
    "img_format": ("Info", "Slike i mediji", "Slike nisu u modernom formatu (WebP / AVIF)",
                   "JPEG/PNG su obično 25–50% veći od WebP-a iste vizuelne kvaliteta.", "Konvertujte slike u WebP ili AVIF."),
    "img_dimensions": ("Info", "Slike i mediji", "Slike bez width/height atributa",
                       "Bez dimenzija sadržaj \"skače\" dok se slike učitavaju (CLS).", "Dodajte width i height na <img> tagove."),
    "img_background": ("Info", "Slike i mediji", "Važne slike postavljene kao pozadina (CSS)",
                       "Pozadinske slike nemaju alt i Google ih ne indeksira kao slike.",
                       "Sadržajne slike (proizvodi, ljudi, usluge) postavite kao <img> sa alt tekstom; pozadine samo za dekoraciju."),
    # Performanse
    "slow_server": ("Upozorenje", "Performanse", "Spor odziv servera (više od {slow_ms} ms)",
                    "Spor server odlaže sve ostalo — korisnici odustaju pre nego što vide sadržaj.",
                    "Uključite keširanje stranica, CDN i proverite hosting / bazu podataka."),
    "heavy_page": ("Upozorenje", "Performanse", "Teške stranice (više od {heavy_page_kb} KB ukupno)",
                   "Velika količina podataka usporava učitavanje na mobilnim uređajima.", "Smanjite slike, skripte i fontove."),
    "render_blocking": ("Upozorenje", "Performanse", "Resursi koji blokiraju prikaz stranice",
                        "CSS i JS u <head> bez async/defer zaustavljaju prikaz dok se ne učitaju.",
                        "Skriptama dodajte defer/async, kritični CSS ugradite inline, ostatak učitajte asinhrono."),
    "asset_errors": ("Kritično", "Performanse", "Asseti koji vraćaju grešku (CSS, JS, fontovi)",
                     "Nedostajući CSS/JS mogu pokvariti izgled ili funkcionalnost sajta.", "Ispravite putanje ili uklonite reference."),
    "asset_heavy": ("Upozorenje", "Performanse", "Teški JS / CSS / font fajlovi",
                    "Veliki fajlovi se dugo preuzimaju i izvršavaju.", "Minifikujte, podelite kod i uklonite nekorišćene biblioteke."),
    "server_overload": ("Kritično", "Performanse", "Server ne podnosi opterećenje — odbijao je zahteve tokom analize",
                        "Server je odgovarao greškom zbog prekoračenih resursa hostinga (429/503/508 ili prekid veze). Isto se "
                        "dešava kada sajt istovremeno poseti više ljudi ili Google bot: stranice se ne učitaju, posetioci odlaze, "
                        "a Google smanjuje indeksiranje.",
                        "Uključiti keširanje stranica (npr. LiteSpeed Cache / WP Rocket), CDN, ukloniti teške plugin-ove i "
                        "zakazane zadatke; ako ne pomogne — jači hosting paket ili VPS."),
    "server_strain": ("Upozorenje", "Performanse", "Server povremeno javlja opterećenje ili sporo odgovara",
                      "Tokom analize server je povremeno odbio zahtev zbog opterećenja ili je odgovarao sporo — znak da "
                      "hosting radi na granici resursa i da će pri većem broju poseta usporiti.",
                      "Keširanje stranica i statičkih fajlova, CDN, provera opterećenja hostinga (cPanel → Resource Usage)."),
    "pagespeed_poor": ("Kritično", "Performanse", "Loš PageSpeed rezultat (ispod 50)",
                       "Google meri brzinu kroz Core Web Vitals; loš rezultat utiče na pozicije i konverzije.",
                       "Sledite preporuke iz PageSpeed Insights izveštaja (slike, JS, keširanje)."),
    # Tehnička podešavanja
    "js_errors": ("Upozorenje", "Tehnička podešavanja", "JavaScript greške u konzoli pregledača",
                  "JS greške mogu da pokvare forme, korpu ili meni i da otežaju Google-u prikaz stranice.",
                  "Ispravite skripte koje bacaju greške (Zbirni pregled → JS konzola) i uklonite neispravne resurse."),
    "no_https": ("Kritično", "Tehnička podešavanja", "Stranice bez HTTPS-a",
                 "Pregledači označavaju sajt kao \"Nije bezbedno\"; HTTPS je i faktor rangiranja.",
                 "Instalirajte SSL sertifikat i preusmerite sav HTTP saobraćaj na HTTPS (301)."),
    "mixed_content": ("Kritično", "Tehnička podešavanja", "Mixed content (HTTP resursi na HTTPS stranici)",
                      "Pregledač blokira nebezbedne resurse — delovi stranice ne rade.", "Promenite sve linkove resursa na https://."),
    "no_compression": ("Upozorenje", "Tehnička podešavanja", "Server ne koristi kompresiju (gzip/brotli)",
                       "Bez kompresije HTML/CSS/JS su 3–5× veći pri prenosu.", "Uključite gzip ili brotli na serveru / CDN-u."),
    "no_viewport": ("Upozorenje", "Tehnička podešavanja", "Nedostaje viewport (mobilni prikaz)",
                    "Bez viewport taga stranica nije prilagođena telefonima.", '<meta name="viewport" content="width=device-width, initial-scale=1">'),
    "no_lang": ("Info", "Tehnička podešavanja", "Nedostaje lang atribut",
                "Lang govori pretraživačima i čitačima ekrana na kom je jeziku sadržaj.", '<html lang="sr"> (ili odgovarajući jezik)'),
    "no_schema": ("Info", "Tehnička podešavanja", "Nema strukturiranih podataka (Schema.org)",
                  "Schema omogućava bogate rezultate (zvezdice, FAQ, breadcrumbs) u pretrazi.",
                  "Dodajte JSON-LD: Organization/LocalBusiness, BreadcrumbList, a po potrebi Product, Article, FAQPage."),
    "schema_errors": ("Upozorenje", "Tehnička podešavanja", "Greške u strukturiranim podacima",
                      "Neispravna Schema ne donosi bogate rezultate.", "Popunite obavezna polja (tab Schema) i proverite u Rich Results Test-u."),
    "robots_5xx": ("Kritično", "Tehnička podešavanja", "robots.txt vraća grešku servera",
                   "Google tada privremeno ne indeksira ceo sajt.", "Popravite server da /robots.txt vraća 200."),
    "robots_no_sitemap": ("Upozorenje", "Tehnička podešavanja", "Sitemap nije naveden u robots.txt",
                          "Botovi teže pronalaze sve stranice sajta.", "Dodajte liniju  Sitemap: https://vas-sajt/sitemap.xml"),
    "robots_missing": ("Info", "Tehnička podešavanja", "robots.txt ne postoji",
                       "Nije greška, ali nema mesta za sitemap i pravila za botove.", "Napravite osnovni robots.txt."),
    "robots_blocks_assets": ("Kritično", "Tehnička podešavanja", "robots.txt blokira CSS/JS/slike",
                             "Google ne može pravilno da prikaže stranicu.", "Uklonite pravila koja blokiraju resurse (modul Robots.txt)."),
}
FLUXIO_PROJECT = None   # aktivan projekat (postavlja GUI) — koristi se kad se projekat ne prosledi eksplicitno
FLUXIO_SITE = {}        # provere servera po domenu (fx["site"]; postavlja GUI) — uključuje „load“ (opterećenje tokom analize)


def fluxio_set_site(site):
    global FLUXIO_SITE
    FLUXIO_SITE = site if site is not None else {}


def fluxio_site_load(pages):
    """[(domen, load)] za domene ovih stranica (opterećenje servera tokom analize)."""
    return [(d, FLUXIO_SITE[d]["load"]) for d in fluxio_domains(pages) if (FLUXIO_SITE.get(d) or {}).get("load")]


def fluxio_set_project(project):
    global FLUXIO_PROJECT
    FLUXIO_PROJECT = project


def fluxio_check_texts(cid, limits):
    sev, cat, title, why, fix = FLUXIO_CHECKS[cid]
    return sev, cat, title.format(**limits), why.format(**limits), fix.format(**limits)


def fluxio_intentional(pages, project):
    """URL-ovi koji su po podešavanju projekta NAMERNO van indeksa."""
    from fluxio_project import fluxio_is_intentional
    if not project:
        return set()
    return {m["URL"] for m in fluxio_metas(pages) if str(m.get("Indeksabilnost", "")).startswith("Ne-indeksabilna")
            and m.get("Status") == 200 and fluxio_is_intentional(project, m)}


def fluxio_site_issues(pages, robots, vitals, project="__active__"):
    """Lista problema sajta po prioritetu — jezik je prilagođen klijentu.
    Poštuje podešavanja projekta: isključene provere, promenjen prioritet, namerno isključene stranice, pragove."""
    from fluxio_project import fluxio_check_setting, fluxio_limits
    if project == "__active__":
        project = FLUXIO_PROJECT
    lim = fluxio_limits(project)
    metas = fluxio_metas(pages)
    intentional = fluxio_intentional(pages, project)
    skip_content = intentional and (project or {}).get("intent", {}).get("skip_content_for_intentional", True)
    ok_all = [m for m in metas if m.get("Status") == 200 and m.get("Platforma")]
    ok = [m for m in ok_all if not (skip_content and m["URL"] in intentional)]
    n_eval = max(1, len(ok))
    issues = []

    def add(cid, urls, base=None):
        enabled, sev = fluxio_check_setting(project, cid, FLUXIO_CHECKS[cid][0])
        if not enabled:
            return
        urls = list(dict.fromkeys(u for u in urls if u))
        if urls:
            _, cat, title, why, fix = fluxio_check_texts(cid, lim)
            issues.append({"id": cid, "sev": sev, "cat": cat, "title": title, "urls": urls, "count": len(urls),
                           "why": why, "fix": fix, "base": base or n_eval})

    def where(cond, rows=None):
        return [m["URL"] for m in (ok if rows is None else rows) if cond(m)]

    def page_where(key, cond):
        return [p["url"] for p in pages if (not skip_content or p["url"] not in intentional)
                and any(cond(r) for r in p.get(key, []))]

    # Indeksiranje
    add("http_errors", where(lambda m: not isinstance(m.get("Status"), int) or m["Status"] >= 400, metas), max(1, len(metas)))
    add("redirects", where(lambda m: m.get("Redirect"), metas), max(1, len(metas)))
    add("not_indexable", where(lambda m: str(m.get("Indeksabilnost", "")).startswith("Ne-indeksabilna") and m["URL"] not in intentional, ok_all),
        max(1, len(ok_all)))
    add("no_canonical", where(lambda m: not m.get("Canonical")))
    if len(pages) > 1:
        add("no_inlinks", where(lambda m: m.get("Inlinkovi") == 0))
    # Sadržaj i meta
    add("no_title", where(lambda m: not m.get("Title")))
    add("title_length", where(lambda m: m.get("Title") and not lim["title_min"] <= len(m["Title"]) <= lim["title_max"]))
    add("title_duplicate", where(lambda m: "Duplikat title" in str(m.get("Problemi", ""))))
    add("no_description", where(lambda m: not m.get("Meta description")))
    add("desc_length", where(lambda m: m.get("Meta description") and not lim["desc_min"] <= len(m["Meta description"]) <= lim["desc_max"]))
    add("desc_duplicate", where(lambda m: "Duplikat description" in str(m.get("Problemi", ""))))
    add("no_h1", where(lambda m: m.get("H1 broj") == 0))
    add("multi_h1", where(lambda m: (m.get("H1 broj") or 0) > 1))
    add("heading_skip", page_where("headings", lambda r: "preskočen nivo" in str(r.get("Status", ""))))
    add("thin_content", where(lambda m: isinstance(m.get("Broj reči"), int) and m["Broj reči"] < lim["thin_words"]
                              and "JavaScript-om" not in str(m.get("Problemi", ""))))
    add("js_content", where(lambda m: "JavaScript-om" in str(m.get("Problemi", ""))))
    add("no_og_image", where(lambda m: not m.get("og:image")))
    add("generic_anchor", page_where("links", lambda r: "generički anchor" in str(r.get("Status", ""))))
    # Slike i mediji
    kb = lambda r: r.get("Veličina (KB)") if isinstance(r.get("Veličina (KB)"), (int, float)) else 0
    add("img_broken", page_where("images", lambda r: isinstance(r.get("HTTP status"), int) and r["HTTP status"] >= 400))
    add("img_critical", page_where("images", lambda r: kb(r) > lim["img_crit_kb"]))
    add("img_heavy", page_where("images", lambda r: lim["img_warn_kb"] < kb(r) <= lim["img_crit_kb"]))
    add("img_no_alt", page_where("images", lambda r: r.get("ALT status") == "Nema alt"))
    add("img_generic_alt", page_where("images", lambda r: r.get("ALT status") == "Generički alt"))
    add("img_format", page_where("images", lambda r: str(r.get("Optimizovan", "")).startswith("Ne")))
    add("img_dimensions", page_where("images", lambda r: str(r.get("Width/Height atributi", "")).startswith("Nema")))
    add("img_background", page_where("images", lambda r: str(r.get("Tip", "")).startswith("Pozadina")))
    # Performanse
    add("slow_server", where(lambda m: (m.get("Vreme (ms)") or 0) > lim["slow_ms"], metas), max(1, len(metas)))
    add("heavy_page", where(lambda m: (m.get("Težina stranice (KB)") or 0) > lim["heavy_page_kb"]))
    add("render_blocking", page_where("assets", lambda r: r.get("Učitavanje") == "Blokira renderovanje"))
    add("asset_errors", page_where("assets", lambda r: str(r.get("Status", "")).startswith("Greška") and r.get("Tip") != "Slika"))
    add("asset_heavy", page_where("assets", lambda r: str(r.get("Status", "")).startswith("Upozorenje: teško")))
    site_v = [v for v in vitals if v.get("Status") == "OK" and fluxio_vital_on_site(v, pages)]
    poor = [v["URL"] for v in site_v if isinstance(v.get("Performanse"), int) and v["Performanse"] < 50]
    add("pagespeed_poor", poor, max(1, len({v["URL"] for v in site_v})))
    for dom, ld in fluxio_site_load(pages):
        if ld.get("blocked") or (ld.get("overloads") or 0) >= 5:
            add("server_overload", [dom + "/"], 1)
        elif ld.get("overloads") or ld.get("slow"):
            add("server_strain", [dom + "/"], 1)
    # Tehnička podešavanja
    add("js_errors", page_where("console", lambda r: r.get("Nivo") == "Greška"))
    add("no_https", where(lambda m: str(m.get("HTTPS", "")).startswith("Ne"), ok_all), max(1, len(ok_all)))
    add("mixed_content", page_where("assets", lambda r: "mixed content" in str(r.get("Status", ""))))
    add("no_compression", where(lambda m: str(m.get("Kompresija", "")).startswith("Upozorenje"), ok_all), max(1, len(ok_all)))
    add("no_viewport", where(lambda m: not m.get("Viewport")))
    add("no_lang", where(lambda m: not m.get("Lang")))
    add("no_schema", page_where("schema", lambda r: str(r.get("Status", "")).startswith("Upozorenje: nema")))
    add("schema_errors", page_where("schema", lambda r: str(r.get("Status", "")).startswith("Greška")))
    for dom in fluxio_domains(pages):
        rinfo = robots.get(dom)
        if not rinfo:
            continue
        st = rinfo.get("status")
        rows = [p["robots"][0] for p in pages if p.get("robots") and p["robots"][0].get("Domen") == dom]
        if isinstance(st, int) and st >= 500:
            add("robots_5xx", [rinfo["url"]], 1)
        elif st == 200 and not rinfo["parsed"]["sitemaps"]:
            add("robots_no_sitemap", [rinfo["url"]], 1)
        elif not isinstance(st, int) or st >= 400:
            add("robots_missing", [rinfo["url"]], 1)
        blocked = [u for r in rows for u, _ in r.get("_blocked", [])]
        if blocked:
            add("robots_blocks_assets", blocked, max(1, len(blocked)))

    order = {"Kritično": 0, "Upozorenje": 1, "Info": 2}
    issues.sort(key=lambda i: (order[i["sev"]], -i["count"]))
    return issues


FLUXIO_SCORE_EXPLAIN = (
    "Svaka od pet oblasti počinje sa 100 poena. Svaki pronađeni problem oduzima poene prema prioritetu "
    "(kritično do 12, upozorenje do 5, preporuka do 1,5) i prema tome koliki deo stranica pogađa: "
    "odbitak = težina × (0,4 + 0,6 × udeo pogođenih stranica). Problem na jednoj od sto stranica oduzima malo, "
    "isti problem na svim stranicama oduzima punu težinu. Ukupna ocena je prosek pet oblasti. "
    "Stavke koje su u podešavanjima projekta označene kao namerne ili isključene ne oduzimaju poene.")


def fluxio_scores(issues, n_pages):
    """Vraća (ukupno, {oblast: ocena}). Svakom problemu upisuje i['penalty'] — koliko poena oduzima."""
    n = max(1, n_pages)
    cats = {}
    for cat in FLUXIO_CATEGORIES:
        penalty = 0
        for i in issues:
            if i["cat"] == cat:
                w = FLUXIO_SEVERITY[i["sev"]][2]
                share = min(1, i["count"] / max(1, i.get("base") or n))
                i["share"] = share
                i["penalty"] = round(w * (0.4 + 0.6 * share), 1)
                penalty += i["penalty"]
        cats[cat] = max(0, round(100 - penalty))
    overall = round(sum(cats.values()) / len(cats)) if cats else 0
    return overall, cats


def fluxio_score_html(issues, cats, overall, project=None, pages=None, compact=False):
    """HTML obrazloženje ocene: formula + po oblastima šta je koliko oduzelo + šta je namerno isključeno."""
    from fluxio_project import fluxio_project_summary
    grade, label = fluxio_grade(overall)
    h = [f"<p>{FLUXIO_SCORE_EXPLAIN}</p>",
         f"<p><b>Ukupno: {overall}/100 ({grade} — {label})</b> = prosek oblasti: "
         + " · ".join(f"{c} {cats[c]}" for c in FLUXIO_CATEGORIES) + "</p>"]
    notes = fluxio_project_summary(project) if project else []
    intentional = fluxio_intentional(pages or [], project) if project else set()
    if intentional:
        notes.insert(0, f"{len(intentional)} stranica je namerno van indeksa — ne računaju se kao greška"
                     + (" i ne ocenjuju se za sadržaj." if project.get("intent", {}).get("skip_content_for_intentional", True) else "."))
    if notes:
        h.append("<p class='note'><b>Podešavanja projekta koja utiču na ocenu:</b><br>" + "<br>".join(f"• {fluxio_e(x)}" for x in notes) + "</p>")
    for cat in FLUXIO_CATEGORIES:
        rows = [i for i in issues if i["cat"] == cat]
        col = "#12a06c" if cats[cat] >= 75 else "#c98400" if cats[cat] >= 50 else "#e0464c"
        h.append(f"<h3>{fluxio_e(cat)} — <span style='color:{col}'>{cats[cat]}/100</span></h3>")
        if not rows:
            h.append("<p class='muted'>Bez odbitaka — sve provere u ovoj oblasti su prošle.</p>")
            continue
        h.append("<table class='data' cellspacing='0' cellpadding='5' width='100%'>"
                 + fluxio_th(["Problem", "Prioritet", "Pogođeno", "Odbitak"], {"Prioritet": 90, "Pogođeno": 110, "Odbitak": 70}))
        for i in rows:
            fg = FLUXIO_SEVERITY[i["sev"]][0]
            h.append(f"<tr><td>{fluxio_e(i['title'])}</td><td><b style='color:{fg}'>{i['sev']}</b></td>"
                     f"<td>{i['count']} / {i.get('base', '')} ({round(100 * i.get('share', 0))}%)</td>"
                     f"<td align='right'><b>−{i.get('penalty', 0):g}</b></td></tr>")
        h.append(f"<tr><td colspan='3' align='right' class='muted'>100 − {sum(i.get('penalty', 0) for i in rows):g} =</td>"
                 f"<td align='right'><b>{cats[cat]}</b></td></tr></table>")
    return "".join(h)



def fluxio_chart_specs(pages, stats, issues):
    """Podaci za grafikone: [(ključ, tip, naslov, stavke, jedinica)]."""
    sc = {"2": "#12a06c", "3": "#c98400", "4": "#e0464c", "5": "#e0464c"}
    status_items = [(f"{k}", v, sc.get(k[:1], "#9aa1ad")) for k, v in sorted(stats["status"].items())]
    sev_cnt = Counter()
    for i in issues:
        sev_cnt[(i["cat"], i["sev"])] += 1
    cat_items = [(c, sum(i["count"] for i in issues if i["cat"] == c), None) for c in FLUXIO_CATEGORIES]
    images = [r for p in pages for r in p.get("images", [])]
    buckets = [("< 50 KB", 0, "#12a06c"), ("50–150 KB", 0, "#3e63dd"), ("150–300 KB", 0, "#c98400"), ("> 300 KB", 0, "#e0464c")]
    b = [0, 0, 0, 0]
    for r in images:
        kb = r.get("Veličina (KB)")
        if isinstance(kb, (int, float)):
            b[0 if kb < 50 else 1 if kb < 150 else 2 if kb < 300 else 3] += 1
    size_items = [(l, b[i], c) for i, (l, _, c) in enumerate(buckets)]
    fmt = Counter(r.get("Format") or "?" for r in images if r.get("Format"))
    assets = [r for p in pages for r in p.get("assets", [])]
    akb = Counter()
    for r in assets:
        if isinstance(r.get("Veličina (KB)"), (int, float)):
            akb[r["Tip"]] += r["Veličina (KB)"]
    links = Counter(r.get("Tip") for p in pages for r in p.get("links", []))
    metas = fluxio_metas(pages)
    times = sorted(((urlparse(m["URL"]).path or "/", m.get("Vreme (ms)") or 0) for m in metas), key=lambda x: -x[1])[:12]
    idx = Counter("Indeksabilna" if m.get("Indeksabilnost") == "Indeksabilna" else "Ne-indeksabilna" for m in metas)
    img_types = Counter(r.get("Tip") for r in images)
    return [
        ("status", "donut", "HTTP status kodovi", status_items, ""),
        ("index", "donut", "Indeksabilnost", [(k, v, "#12a06c" if k == "Indeksabilna" else "#e0464c") for k, v in idx.items()], ""),
        ("issues", "hbar", "Pogođene stranice po kategoriji", cat_items, ""),
        ("img_sizes", "hbar", "Slike po veličini", size_items, ""),
        ("img_formats", "donut", "Formati slika", [(k, v, None) for k, v in fmt.most_common()], ""),
        ("img_types", "donut", "Vrste slika (IMG / pozadine / …)", [(k, v, None) for k, v in img_types.most_common()], ""),
        ("assets", "hbar", "Asseti po tipu (ukupno KB)", [(k, round(v), None) for k, v in akb.most_common()], " KB"),
        ("links", "donut", "Tipovi linkova", [(k, v, None) for k, v in links.most_common()], ""),
        ("times", "hbar", "Najsporije stranice (odziv servera)", [(p, t, "#ff6a3d") for p, t in times], " ms"),
    ]


def fluxio_chart_images(pages, stats, issues, width=560):
    from fluxio_charts import fluxio_chart_donut, fluxio_chart_hbar
    out = {}
    for key, kind, title, items, unit in fluxio_chart_specs(pages, stats, issues):
        out[key] = (fluxio_chart_donut(title, items, width) if kind == "donut" else
                    fluxio_chart_hbar(title, items, width, unit))
    return out


# ---------------------------------------------------------------------------
# HTML izveštaj
# ---------------------------------------------------------------------------

def fluxio_e(v):
    return html.escape(str(v if v is not None else ""))


FLUXIO_REPORT_SECTIONS = [  # (id, naziv, podrazumevano u prilagođenom izveštaju)
    ("cover", "Naslovna i ukupna ocena", True),
    ("summary", "Rezime i ključni brojevi", True),
    ("scores", "Ocene po oblastima", True),
    ("method", "Kako je izračunata ocena (obrazloženje)", True),
    ("issues", "Lista problema po prioritetu", True),
    ("charts", "Grafikoni", False),
    ("indexing", "Indeksiranje i botovi (robots.txt)", False),
    ("images", "Slike — najteži fajlovi", False),
    ("server", "Stabilnost servera tokom analize", True),
    ("speed", "Vreme odziva servera", False),
    ("keywords", "Ključne reči i sadržaj (Pro)", True),
    ("blocking", "Resursi koji blokiraju prikaz", False),
    ("console", "JavaScript greške (konzola)", False),
    ("vitals", "Google PageSpeed (Lighthouse) i Core Web Vitals", True),
    ("schema", "Strukturirani podaci (Schema)", False),
    ("appendix", "Dodatak — pregled po stranicama", False),
]
FLUXIO_SEV_ORDER = {"Kritično": 0, "Upozorenje": 1, "Info": 2}
FLUXIO_FEATURES = {"keywords": False}   # GUI postavlja prema licenci (ključne reči nisu u besplatnoj verziji)
FLUXIO_BRAND = {"cta": True}   # cta = poziv „sredićemo vam sajt“ (besplatna verzija); GUI postavlja prema licenci


def fluxio_cta_html():
    """Poziv na saradnju na kraju izveštaja (besplatna verzija alata)."""
    if not FLUXIO_BRAND.get("cta"):
        return ""
    from fluxio_config import FLUXIO_COMPANY_INFO, FLUXIO_SUPPORT_EMAIL
    i = FLUXIO_COMPANY_INFO
    return (f"<table width='100%' cellspacing='0' cellpadding='14' style='margin-top:24px'><tr><td bgcolor='#12151a'>"
            f"<font color='#ff6a3d'><b>{fluxio_e(i['name'].upper())}</b></font><br>"
            f"<font color='#ffffff' size='4'><b>{fluxio_e(i['cta'])}</b></font><br>"
            f"<font color='#c3c9d3'>{fluxio_e(FLUXIO_SUPPORT_EMAIL)} · {fluxio_e(i['phone'])} · {fluxio_e(FLUXIO_WEBSITE)}</font>"
            f"</td></tr></table>")


def fluxio_report_head(title, pdf=False):
    return f"""<!DOCTYPE html><html lang="sr"><head><meta charset="utf-8">
<title>{fluxio_e(title)}</title>
<style>
body {{ font-family: 'Segoe UI', Arial, sans-serif; color: #1d222b; font-size: {'8.5' if pdf else '10'}pt; background: {'#ffffff' if pdf else '#f4f5f7'}; margin: 0; }}
.page {{ max-width: 980px; margin: 0 auto; background: #ffffff; padding: {'0' if pdf else '36px 44px'}; }}
h1 {{ font-size: 24pt; color: #12151a; margin: 4px 0 2px 0; }}
h2 {{ font-size: 15pt; color: #12151a; margin: 30px 0 10px 0; padding-bottom: 4px; border-bottom: 2px solid #ff6a3d; }}
h3 {{ font-size: 11.5pt; color: #12151a; margin: 18px 0 6px 0; }}
p {{ margin: 4px 0 8px 0; line-height: 1.5; }}
li {{ margin: 3px 0; line-height: 1.5; }}
.muted {{ color: #677080; }}
.eyebrow {{ color: #ff6a3d; font-size: 8.5pt; font-weight: bold; letter-spacing: 1px; }}
table.data {{ border-collapse: collapse; width: 100%; margin: 6px 0 10px 0; }}
table.data th {{ background: #12151a; color: #ffffff; text-align: left; font-size: 8.5pt; font-weight: 600; }}
table.data td {{ border-bottom: 1px solid #e4e7ec; vertical-align: top; font-size: 9pt; }}
td.kpi {{ background: #f7f8fa; border: 1px solid #e4e7ec; }}
.kpi-v {{ font-size: 18pt; font-weight: bold; color: #12151a; }}
.kpi-l {{ font-size: 8.5pt; color: #677080; }}
.sev {{ font-weight: bold; font-size: 8.5pt; }}
.url {{ color: #3e63dd; font-size: 8.5pt; word-break: break-all; }}
.note {{ background: #fff8f5; border-left: 3px solid #ff6a3d; padding: 8px 12px; }}
.total {{ font-size: 13pt; font-weight: bold; color: #12151a; }}
.foot {{ color: #677080; font-size: 8pt; border-top: 1px solid #e4e7ec; margin-top: 30px; padding-top: 10px; }}
img.chart {{ max-width: 100%; }}
@media print {{ body {{ background: #fff; }} .page {{ padding: 0; }} h2 {{ page-break-after: avoid; }} }}
</style></head><body><div class="page">"""


def fluxio_th(cols, widths=None):
    widths = widths or {}
    return "<tr>" + "".join(f"<th bgcolor='#12151a'{(' width=' + chr(39) + str(widths[c]) + chr(39)) if c in widths else ''}>"
                            f"<font color='#ffffff'>{fluxio_e(c)}</font></th>" for c in cols) + "</tr>"


def fluxio_psi_for(vitals, pages):
    """Zbir PageSpeed testova za domen ovih stranica (None ako testova nema)."""
    from fluxio_psi_report import fluxio_psi_summary
    bases = sorted({fc.fluxio_base(p["url"]) for p in pages})
    rows = [v for v in vitals or [] if fc.fluxio_base(v.get("URL", "")) in bases]
    return fluxio_psi_summary(rows) if rows else None


def fluxio_report_html(domain, pages, robots, vitals, client="", author="", note="", img_src=lambda key: "", pdf=False,
                       opts=None):
    """img_src(key) vraća src za sliku (data URI za HTML, ime resursa za PDF).
    opts: sections (lista id-eva ili None = sve), max_rows, min_sev ('Info'/'Upozorenje'/'Kritično'),
          examples (bool), brief (bool), title (str)."""
    opts = opts or {}
    sections = opts.get("sections") or [s[0] for s in FLUXIO_REPORT_SECTIONS]
    max_rows = opts.get("max_rows")
    min_sev = FLUXIO_SEV_ORDER.get(opts.get("min_sev", "Info"), 2)
    examples = opts.get("examples", True)
    brief = opts.get("brief", False)
    lim = lambda default: max_rows if max_rows else default
    pages = fluxio_domain_pages(pages, domain)
    stats = fluxio_site_stats(pages, robots, vitals)
    all_issues = fluxio_site_issues(pages, robots, vitals)
    issues = [i for i in all_issues if FLUXIO_SEV_ORDER[i["sev"]] <= min_sev]
    overall, cats = fluxio_scores(all_issues, stats["pages"])
    grade, glabel = fluxio_grade(overall)
    host = urlparse(domain).netloc if domain else "više domena"
    today = datetime.date.today().strftime("%d.%m.%Y.")
    crit = sum(1 for i in all_issues if i["sev"] == "Kritično")
    warn = sum(1 for i in all_issues if i["sev"] == "Upozorenje")
    infos = sum(1 for i in all_issues if i["sev"] == "Info")
    title = opts.get("title") or "Tehnički SEO izveštaj"
    h = []
    a = h.append
    a(fluxio_report_head(f"{title} — {host}", pdf))

    if "cover" in sections:
        a(f"""<table width="100%" cellspacing="0" cellpadding="0"><tr>
<td valign="middle"><span class="eyebrow">{fluxio_e(FLUXIO_COMPANY.upper())} · {fluxio_e(title.upper())}</span>
<h1>{fluxio_e(host)}</h1>
<p class="muted">{('Klijent: <b>' + fluxio_e(client) + '</b> · ') if client else ''}Datum analize: {today} · Analizirano stranica: {stats['pages']}
{(' · Pripremio: ' + fluxio_e(author)) if author else ''}</p>
<p class="muted">Platforma: {fluxio_e(stats['platform'])} · HTTPS: {'da' if stats['https'] else 'ne'}</p></td>
<td width="270" align="right" valign="middle"><img src="{img_src('score')}" width="260" height="220"></td></tr></table>""")
    if note:
        a(f"<p class='note'>{fluxio_e(note)}</p>")

    if "summary" in sections:
        a("<h2>Rezime</h2>")
        a(f"<p>Ukupna ocena tehničkog stanja sajta je <b>{overall}/100 ({grade} — {glabel})</b>. Pronađeno je "
          f"<b style='color:#e0464c'>{crit} kritičnih</b>, <b style='color:#c98400'>{warn} upozorenja</b> i "
          f"<b style='color:#3e63dd'>{infos} preporuka</b>. Prvo rešavajte kritične stavke.</p>")
        psi = fluxio_psi_for(vitals, pages)
        if psi:
            mob = psi["devices"].get("Mobilni") or next(iter(psi["devices"].values()))
            perf = mob["scores"]["Performanse"]
            a(f"<p>Google PageSpeed ({'mobilni' if 'Mobilni' in psi['devices'] else 'desktop'}, {len(psi['pages'])} str.): "
              f"<b>{perf if perf is not None else '—'}/100</b> — detalji u odeljku o brzini.</p>")
        kpis = [(stats["pages"], "analizirano stranica"), (stats["indexable"], "indeksabilnih"),
                (stats["errors"], "sa greškom"), (f"{stats['avg_ms']} ms", "prosečan odziv"),
                (f"{stats['avg_kb']:,} KB".replace(",", "."), "prosečna težina stranice"),
                (stats["images"], "slika (od toga pozadinskih: %d)" % stats["img_bg"])]
        per_row = 3 if pdf else 6
        a("<table width='100%' cellspacing='6' cellpadding='10'>")
        for k in range(0, len(kpis), per_row):
            a("<tr>" + "".join(f"<td class='kpi' bgcolor='#f7f8fa' width='{100 // per_row}%'><span class='kpi-v'>{fluxio_e(v)}</span>"
                               f"<br><span class='kpi-l'>{fluxio_e(l)}</span></td>" for v, l in kpis[k:k + per_row]) + "</tr>")
        a("</table>")

    if "scores" in sections:
        a("<h3>Ocene po oblastima</h3><table class='data' width='100%' cellspacing='0' cellpadding='6'>"
          + fluxio_th(["Oblast", "Ocena", "Stanje", "Problema"], {"Ocena": 90, "Problema": 90}))
        for c in FLUXIO_CATEGORIES:
            sc = cats[c]
            col = "#12a06c" if sc >= 75 else "#c98400" if sc >= 50 else "#e0464c"
            bar = f"<table cellspacing='0' cellpadding='0' width='100%'><tr><td bgcolor='{col}' width='{max(1, sc)}%' height='8'></td><td bgcolor='#eef0f3' height='8'></td></tr></table>"
            a(f"<tr><td><b>{c}</b></td><td><b style='color:{col}'>{sc}/100</b></td><td>{bar}</td>"
              f"<td>{sum(1 for i in all_issues if i['cat'] == c)}</td></tr>")
        a("</table>")

    if "method" in sections:
        a("<h2>Kako je izračunata ocena</h2>" + fluxio_score_html(all_issues, cats, overall, FLUXIO_PROJECT, pages))

    if "issues" in sections:
        a("<h2>Lista problema po prioritetu</h2>")
        shown = issues[:max_rows] if max_rows else issues
        if not shown:
            a("<p>Nisu pronađeni problemi u izabranim prioritetima.</p>")
        else:
            a("<table class='data' width='100%' cellspacing='0' cellpadding='6'>"
              + fluxio_th(["Prioritet", "Problem" if brief else "Problem i zašto je bitno", "Stranica", "Preporuka"],
                          {"Prioritet": 80, "Stranica": 60, "Preporuka": f"{30 if pdf else 34}%"}))
            for i in shown:
                fg, bg, _ = FLUXIO_SEVERITY[i["sev"]]
                nex = 2 if pdf else 3
                ex = ""
                if examples:
                    ex = "<br>" + "<br>".join(f"<span class='url'>{fluxio_e(u)}</span>" for u in i["urls"][:nex])
                    ex += f"<br><span class='muted'>… i još {i['count'] - nex}</span>" if i["count"] > nex else ""
                why = "" if brief else f"<br><span class='muted'>{fluxio_e(i['why'])}</span>"
                a(f"<tr><td bgcolor='{bg}'><span class='sev' style='color:{fg}'>{i['sev']}</span><br>"
                  f"<span class='muted' style='font-size:8pt'>{fluxio_e(i['cat'])}</span></td>"
                  f"<td><b>{fluxio_e(i['title'])}</b>{why}{ex}</td>"
                  f"<td align='center'><b>{i['count']}</b></td><td>{fluxio_e(i['fix'])}</td></tr>")
            a("</table>")
            if len(shown) < len(issues):
                a(f"<p class='muted'>Prikazano {len(shown)} od {len(issues)} stavki.</p>")

    if "charts" in sections:
        a("<h2>Vizuelni pregled</h2><table width='100%' cellspacing='0' cellpadding='4'>")
        keys = ["status", "issues", "img_sizes", "img_types", "assets", "times"]
        for k in range(0, len(keys), 2):
            a("<tr>" + "".join(f"<td width='50%' valign='top'><img class='chart' src='{img_src(x)}' width='{330 if pdf else 440}'></td>" for x in keys[k:k + 2]) + "</tr>")
        a("</table>")

    if "indexing" in sections:
        a("<h2>Indeksiranje i pristup botova</h2>")
        for rinfo in stats["robots"]:
            rows = [p["robots"][0] for p in pages if p.get("robots") and p["robots"][0].get("Domen") == rinfo["domain"]]
            first = rows[0] if rows else {}
            a(f"<p><b>robots.txt:</b> {fluxio_e(fc.fluxio_robots_status_text(rinfo))} · <b>Sitemap:</b> "
              f"{fluxio_e(', '.join(rinfo['parsed']['sitemaps']) or 'nije naveden')}</p>")
            if first:
                bots = ["Googlebot"] + fc.FLUXIO_AI_BOTS
                a("<table class='data' cellspacing='0' cellpadding='5' width='100%'>" + fluxio_th(bots) + "<tr>"
                  + "".join(f"<td>{fluxio_e(str(first.get(b, '')).split(' (')[0])}</td>" for b in bots) + "</tr></table>")
        nonidx = [m for m in fluxio_metas(pages) if m.get("Indeksabilnost") != "Indeksabilna"][:lim(25)]
        if nonidx:
            a("<h3>Stranice koje se ne indeksiraju</h3><table class='data' cellspacing='0' cellpadding='5' width='100%'>"
              + fluxio_th(["URL", "Status", "Razlog"], {"Status": 60}))
            for m in nonidx:
                a(f"<tr><td class='url'>{fluxio_e(m['URL'])}</td><td>{fluxio_e(m.get('Status'))}</td>"
                  f"<td>{fluxio_e(str(m.get('Indeksabilnost', '')).replace('Ne-indeksabilna: ', ''))}</td></tr>")
            a("</table>")

    if "images" in sections:
        from fluxio_summary import fluxio_sum_images
        uniq = [r for r in fluxio_sum_images(pages) if isinstance(r.get("Veličina (KB)"), (int, float))][:lim(12)]
        if uniq:
            a("<h2>Slike — najteži fajlovi</h2><table class='data' cellspacing='0' cellpadding='5' width='100%'>"
              + fluxio_th(["Slika", "Tip", "KB", "Format", "Dimenzije", "Na stranica"],
                          {"Tip": 110, "KB": 60, "Format": 60, "Dimenzije": 90, "Na stranica": 70}))
            for r in uniq:
                a(f"<tr><td class='url'>{fluxio_e(r['Slika'])}</td><td>{fluxio_e(r.get('Tip'))}</td><td><b>{r['Veličina (KB)']}</b></td>"
                  f"<td>{fluxio_e(r.get('Format'))}</td><td>{fluxio_e(r.get('Stvarne dimenzije'))}</td><td>{r['Stranica']}</td></tr>")
            a("</table>")

    if "speed" in sections or "server" in sections:
        loads = fluxio_site_load(pages)
        if loads:
            a("<h2>Stabilnost servera tokom analize</h2>")
            for dom, ld in loads:
                col = "#e0464c" if ld.get("blocked") or ld.get("overloads", 0) >= 5 else "#c98400" if ld.get("overloads") or ld.get("slow") else "#12a06c"
                a(f"<p><b style='color:{col}'>{fluxio_e(urlparse(dom).netloc)}</b> — {fluxio_e(fc.fluxio_server_load_text(ld))}</p>")
                if ld.get("overloads") and not brief:
                    a("<p class='muted'>Kako smo merili: analiza šalje ograničen broj istovremenih zahteva; kada server vrati grešku "
                      "zbog opterećenja (429 „previše zahteva“, 503 „nedostupno“, 508 „dostignuto ograničenje resursa“), analiza sama "
                      "uspori i ponovi zahtev. Ove greške nisu izazvane analizom, već pokazuju koliko malo opterećenja server podnosi.</p>")

    if "speed" in sections:
        from fluxio_summary import fluxio_speed_stats, fluxio_sum_speed
        st = fluxio_speed_stats(pages)
        if st:
            a("<h2>Vreme odziva servera</h2>")
            a(f"<p>Prosečno vreme do prvog bajta (TTFB) je <b>{st['ttfb_avg']} ms</b>, a prosečno ukupno vreme preuzimanja HTML-a "
              f"<b>{st['avg']} ms</b> (medijana {st['median']} ms, 90% stranica ispod {st['p90']} ms, najsporija {st['max']} ms). "
              f"Preporuka: TTFB ispod 600 ms. Sporih stranica (&gt;1,5 s): <b>{st['slow']}</b>.</p>")
            a("<table class='data' cellspacing='0' cellpadding='5' width='100%'>"
              + fluxio_th(["URL", "Status", "TTFB (ms)", "Ukupno (ms)", "Ocena"], {"Status": 60, "TTFB (ms)": 80, "Ukupno (ms)": 90, "Ocena": 120}))
            for r in fluxio_sum_speed(pages)[:lim(10)]:
                a(f"<tr><td class='url'>{fluxio_e(r['URL'])}</td><td>{fluxio_e(r['Status'])}</td><td>{fluxio_e(r['TTFB (ms)'])}</td>"
                  f"<td><b>{fluxio_e(r['Vreme (ms)'])}</b></td><td>{fluxio_e(str(r['Ocena odziva']).split(':')[0])}</td></tr>")
            a("</table>")

    if "keywords" in sections and FLUXIO_FEATURES.get("keywords"):
        from fluxio_keywords import fluxio_kw_report_html
        a(fluxio_kw_report_html(pages, FLUXIO_PROJECT, pdf, max_rows))

    if "blocking" in sections:
        blocking = Counter(r["Asset"] for p in pages for r in p.get("assets", []) if r.get("Učitavanje") == "Blokira renderovanje")
        if blocking:
            a("<h2>Resursi koji blokiraju prikaz</h2><table class='data' cellspacing='0' cellpadding='5' width='100%'>"
              + fluxio_th(["Resurs", "Na stranica"], {"Na stranica": 90}))
            for u, n in blocking.most_common(lim(15)):
                a(f"<tr><td class='url'>{fluxio_e(u)}</td><td>{n}</td></tr>")
            a("</table>")

    if "console" in sections:
        errs = Counter((c["Poruka"], c.get("Izvor", "")) for p in pages for c in p.get("console", []) if c.get("Nivo") == "Greška")
        if errs:
            a("<h2>JavaScript greške (konzola pregledača)</h2><p>Greške u konzoli mogu da pokvare funkcije sajta "
              "(forme, korpa, meni) i da spreče Google da pravilno prikaže stranicu.</p>"
              "<table class='data' cellspacing='0' cellpadding='5' width='100%'>" + fluxio_th(["Greška", "Izvor", "Puta"], {"Puta": 50}))
            for (msg, src), n in errs.most_common(lim(15)):
                a(f"<tr><td>{fluxio_e(msg[:300])}</td><td class='url'>{fluxio_e(src)}</td><td>{n}</td></tr>")
            a("</table>")

    if "vitals" in sections:
        from fluxio_psi_report import fluxio_psi_html
        a(fluxio_psi_html(fluxio_psi_for(vitals, pages), "overview", pdf, max_rows))

    if "schema" in sections and stats["schema_types"]:
        a("<h2>Strukturirani podaci (Schema.org)</h2><p>Pronađeni tipovi: "
          + ", ".join(f"<b>{fluxio_e(t)}</b> ({n})" for t, n in stats["schema_types"].most_common()) + "</p>")

    if "appendix" in sections:
        metas = fluxio_metas(pages)
        a("<h2>Dodatak — pregled po stranicama</h2><table class='data' cellspacing='0' cellpadding='4' width='100%'>"
          + fluxio_th(["URL", "Status", "Title", "Desc.", "H1", "Reči", "KB", "Problemi"]))
        for m in metas[:max_rows] if max_rows else metas:
            st = m.get("Status")
            col = "#12a06c" if isinstance(st, int) and st < 300 else "#c98400" if isinstance(st, int) and st < 400 else "#e0464c"
            a(f"<tr><td class='url'>{fluxio_e(m['URL'])}</td><td><b style='color:{col}'>{fluxio_e(st)}</b></td>"
              f"<td>{fluxio_e(m.get('Title dužina', ''))}</td><td>{fluxio_e(m.get('Description dužina', ''))}</td>"
              f"<td>{fluxio_e(m.get('H1 broj', ''))}</td><td>{fluxio_e(m.get('Broj reči', ''))}</td>"
              f"<td>{fluxio_e(m.get('Težina stranice (KB)', ''))}</td>"
              f"<td style='font-size:8pt'>{fluxio_e(m.get('Problemi', ''))}</td></tr>")
        a("</table>")

    a(fluxio_cta_html())
    a(f"""<p class="foot">Izveštaj je generisan alatom <b>{fluxio_e(FLUXIO_COMPANY)} {fluxio_e(FLUXIO_APP_NAME)} v{FLUXIO_VERSION}</b>
({fluxio_e(FLUXIO_WEBSITE)}). Analiza obuhvata HTML odgovor servera, robots.txt, sitemap, slike (uključujući pozadinske iz CSS-a),
assete, vreme odziva i strukturirane podatke analiziranih stranica. Ocene su orijentacione i služe za određivanje prioriteta.</p>
</div></body></html>""")
    return "".join(h), {"overall": overall, "grade": grade, "label": glabel, "cats": cats, "issues": all_issues, "stats": stats}
