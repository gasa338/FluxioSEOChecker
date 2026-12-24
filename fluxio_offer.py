"""
fluxIO systems — PONUDA ZA KLIJENTA na osnovu analize sajta.
Ideja: „Primetili smo X, Y, Z → to utiče na posete i prodaju → predlažemo ove radove, ovim redom, po ovoj ceni.“
Stavke se automatski izvode iz pronađenih problema (FLUXIO_OFFER_RULES) i mogu se ručno menjati u aplikaciji.
Bez GUI-ja.
"""
import datetime
import math
from urllib.parse import urlparse

import fluxio_report as fr
from fluxio_config import FLUXIO_COMPANY, FLUXIO_SUPPORT_EMAIL, FLUXIO_WEBSITE
from fluxio_report import fluxio_e, fluxio_report_head, fluxio_th

FLUXIO_PRIORITIES = ["Mora", "Treba", "Može"]
FLUXIO_PRIORITY_INFO = {
    "Mora": ("#e0464c", "Neophodno", "Problemi koji direktno sprečavaju Google da pravilno vidi sajt ili odbijaju posetioce."),
    "Treba": ("#c98400", "Preporučeno", "Radovi koji vidljivo poboljšavaju pozicije, brzinu i broj klikova iz pretrage."),
    "Može": ("#3e63dd", "Dodatno", "Unapređenja koja daju dodatnu prednost u odnosu na konkurenciju."),
}

# Poslovni okvir — kako problem objasniti vlasniku sajta (tema → opis uticaja)
FLUXIO_THEMES = {
    "Indeksiranje": ("Vidljivost u Google pretrazi", "Deo sajta Google ne vidi ili ne razume kako treba — te stranice ne donose posete."),
    "Sadržaj i meta": ("Kako se sajt prikazuje u rezultatima", "Naslovi i opisi u Google-u odlučuju da li će korisnik kliknuti baš na vas."),
    "Slike i mediji": ("Slike i brzina učitavanja", "Teške i neopisane slike usporavaju sajt i ne donose posete iz Google Images."),
    "Performanse": ("Brzina i korisničko iskustvo", "Svaka sekunda čekanja smanjuje broj upita i porudžbina, naročito na telefonu."),
    "Tehnička podešavanja": ("Poverenje, bezbednost i tehnička osnova", "Bezbednost, mobilni prikaz i strukturirani podaci su osnova za ozbiljnu poziciju."),
}

# (ID provere iz fluxio_report.FLUXIO_CHECKS, prioritet, paket, stavka, sati osnova, sati po stranici, max stranica)
FLUXIO_OFFER_RULES = [
    ("http_errors", "Mora", "Tehnička sanacija", "Ispravka stranica sa greškom i postavljanje 301 preusmerenja", 1, 0.25, 40),
    ("redirects", "Treba", "Tehnička sanacija", "Ažuriranje internih linkova na konačne URL-ove", 0.5, 0.1, 40),
    ("not_indexable", "Mora", "Tehnička sanacija", "Provera i ispravka indeksiranja (noindex, canonical, robots)", 1, 0.2, 30),
    ("no_canonical", "Treba", "Tehnička sanacija", "Podešavanje canonical tagova na svim stranicama", 1, 0.05, 60),
    ("no_inlinks", "Može", "On-page optimizacija", "Unutrašnje povezivanje stranica", 1, 0.25, 30),
    ("no_title", "Mora", "On-page optimizacija", "Pisanje title tagova sa ključnim rečima", 0.5, 0.25, 60),
    ("title_length", "Treba", "On-page optimizacija", "Optimizacija dužine i sadržaja title tagova", 0.5, 0.15, 60),
    ("title_duplicate", "Treba", "On-page optimizacija", "Jedinstveni title tagovi za svaku stranicu", 0.5, 0.2, 60),
    ("no_description", "Treba", "On-page optimizacija", "Pisanje meta description opisa koji privlače klik", 0.5, 0.25, 60),
    ("desc_length", "Može", "On-page optimizacija", "Usklađivanje dužine meta opisa", 0.5, 0.1, 60),
    ("desc_duplicate", "Treba", "On-page optimizacija", "Jedinstveni meta opisi", 0.5, 0.2, 60),
    ("no_h1", "Mora", "On-page optimizacija", "Dodavanje H1 naslova", 0.5, 0.15, 60),
    ("multi_h1", "Treba", "On-page optimizacija", "Sređivanje hijerarhije naslova (jedan H1 po stranici)", 0.5, 0.15, 60),
    ("heading_skip", "Može", "On-page optimizacija", "Ispravka hijerarhije podnaslova H2–H6", 0.5, 0.1, 60),
    ("thin_content", "Treba", "Sadržaj", "Proširenje sadržaja ključnih stranica (copywriting)", 1, 1.0, 15),
    ("js_content", "Mora", "Tehnička sanacija", "Server-side rendering / pre-rendering važnih stranica", 8, 0, 0),
    ("no_og_image", "Može", "On-page optimizacija", "Slike i opisi za deljenje na društvenim mrežama (Open Graph)", 1, 0.05, 60),
    ("generic_anchor", "Može", "On-page optimizacija", "Opisni tekstovi linkova", 0.5, 0.1, 40),
    ("img_broken", "Mora", "Slike i mediji", "Zamena ili uklanjanje neispravnih slika", 0.5, 0.2, 40),
    ("img_critical", "Mora", "Optimizacija brzine", "Kompresija i konverzija teških slika (WebP/AVIF)", 1, 0.3, 60),
    ("img_heavy", "Treba", "Optimizacija brzine", "Kompresija slika srednje težine", 0.5, 0.2, 60),
    ("img_no_alt", "Treba", "Slike i mediji", "Pisanje alt opisa za slike (Google Images + pristupačnost)", 0.5, 0.15, 80),
    ("img_generic_alt", "Može", "Slike i mediji", "Zamena generičkih alt opisa", 0.5, 0.1, 80),
    ("img_format", "Treba", "Optimizacija brzine", "Automatska konverzija slika u WebP/AVIF", 2, 0, 0),
    ("img_dimensions", "Može", "Optimizacija brzine", "Dimenzije slika protiv pomeranja sadržaja (CLS)", 1, 0.05, 60),
    ("img_background", "Može", "Slike i mediji", "Prebacivanje sadržajnih slika iz CSS pozadine u <img> sa alt opisom", 1, 0.25, 20),
    ("slow_server", "Mora", "Optimizacija brzine", "Keširanje stranica, CDN i optimizacija servera", 4, 0, 0),
    ("heavy_page", "Treba", "Optimizacija brzine", "Smanjenje ukupne težine stranica", 2, 0.2, 20),
    ("render_blocking", "Treba", "Optimizacija brzine", "Odlaganje JS/CSS (defer, async, kritični CSS)", 3, 0, 0),
    ("asset_errors", "Mora", "Tehnička sanacija", "Ispravka neispravnih CSS/JS/font resursa", 1, 0.1, 20),
    ("asset_heavy", "Treba", "Optimizacija brzine", "Minifikacija i čišćenje nekorišćenih skripti", 3, 0, 0),
    ("pagespeed_poor", "Mora", "Optimizacija brzine", "Optimizacija Core Web Vitals (LCP, CLS, INP)", 6, 0, 0),
    ("server_overload", "Mora", "Server i hosting", "Stabilizacija servera: keširanje stranica, CDN, rasterećenje hostinga "
     "(plugin-ovi, cron), po potrebi prelazak na jači paket", 5, 0, 0),
    ("server_strain", "Treba", "Server i hosting", "Keširanje stranica i statičkih fajlova, provera resursa hostinga", 3, 0, 0),
    ("js_errors", "Treba", "Tehnička sanacija", "Ispravka JavaScript grešaka", 2, 0.2, 20),
    ("no_https", "Mora", "Bezbednost i poverenje", "SSL sertifikat i HTTPS preusmerenja", 2, 0, 0),
    ("mixed_content", "Mora", "Bezbednost i poverenje", "Uklanjanje nebezbednih (HTTP) resursa", 1, 0.1, 40),
    ("no_compression", "Treba", "Optimizacija brzine", "Uključivanje gzip/brotli kompresije", 1, 0, 0),
    ("no_viewport", "Mora", "Tehnička sanacija", "Ispravan prikaz na mobilnim uređajima (viewport)", 0.5, 0, 0),
    ("no_lang", "Može", "Tehnička sanacija", "Oznaka jezika stranica (lang)", 0.5, 0, 0),
    ("no_schema", "Treba", "Strukturirani podaci i AI vidljivost", "Implementacija Schema.org (Organization/LocalBusiness, Breadcrumb…)", 4, 0, 0),
    ("schema_errors", "Treba", "Strukturirani podaci i AI vidljivost", "Ispravka Schema podataka", 1, 0.1, 30),
    ("robots_5xx", "Mora", "Tehnička sanacija", "Popravka robots.txt", 1, 0, 0),
    ("robots_no_sitemap", "Treba", "Tehnička sanacija", "Sitemap u robots.txt i prijava u Google Search Console", 1, 0, 0),
    ("robots_missing", "Treba", "Tehnička sanacija", "Izrada robots.txt", 0.5, 0, 0),
    ("robots_blocks_assets", "Mora", "Tehnička sanacija", "Odblokiranje CSS/JS/slika u robots.txt", 0.5, 0, 0),
]
FLUXIO_OFFER_EXTRA = [  # stavke koje se uvek nude (mogu se isključiti)
    ("Može", "Praćenje i analitika", "Podešavanje Google Search Console i Google Analytics 4", 2),
    ("Mora", "Kontrola kvaliteta", "Kontrolna analiza posle radova i izveštaj pre/posle", 1.5),
]


def fluxio_round_half(x):
    return math.ceil(x * 2) / 2


def fluxio_offer_items(issues, psi=None):
    """Pretvara probleme iz analize u stavke ponude. Vraća listu dict-ova (uključena, prioritet, paket, stavka, sati, osnov).
    psi = fluxio_psi_report.fluxio_psi_summary(...) — preporuke Google PageSpeed-a postaju konkretne stavke (umesto opšte
    „Optimizacija Core Web Vitals“)."""
    from fluxio_psi_report import fluxio_psi_offer_items
    psi_items = fluxio_psi_offer_items(psi)
    covered = {cid: x for x in psi_items for cid in x.get("covers", [])}
    items = []
    for i in issues:
        if psi_items and i.get("id") == "pagespeed_poor":
            continue
        if i.get("id") in covered:                         # isti posao već je u PageSpeed stavci — ne naplaćuje se dvaput
            x = covered[i["id"]]
            x["osnov"] += f"; {i['title']} ({i['count']} str.)"
            x["prioritet"] = "Mora" if i["sev"] == "Kritično" else x["prioritet"]
            continue
        rule = next((r for r in FLUXIO_OFFER_RULES if r[0] == i.get("id")), None)
        if rule:
            _, prio, pkg, task, base, per, cap = rule
            hours = fluxio_round_half(base + per * min(i["count"], cap or 0))
        else:
            prio = {"Kritično": "Mora", "Upozorenje": "Treba"}.get(i["sev"], "Može")
            pkg, task, hours = i["cat"], i["fix"].split(".")[0], 1.0
        if any(x["stavka"] == task for x in items):
            continue
        items.append({"ukljuceno": i["sev"] != "Info" or prio != "Može", "prioritet": prio, "paket": pkg, "stavka": task,
                      "sati": hours, "osnov": f"{i['title']} ({i['count']} str.)"})
    for x in psi_items:
        if not any(y["stavka"] == x["stavka"] for y in items):
            items.append(x)
    for prio, pkg, task, hours in FLUXIO_OFFER_EXTRA:
        items.append({"ukljuceno": prio == "Mora", "prioritet": prio, "paket": pkg, "stavka": task, "sati": hours, "osnov": ""})
    items.sort(key=lambda x: (FLUXIO_PRIORITIES.index(x["prioritet"]) if x["prioritet"] in FLUXIO_PRIORITIES else 3, x["paket"]))
    return items


def fluxio_money(v, currency):
    if currency == "RSD":
        return f"{v:,.0f}".replace(",", ".") + " RSD"
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s + (" €" if currency == "EUR" else " $" if currency == "USD" else " " + currency)


def fluxio_offer_totals(items, rate, discount=0.0, vat=False):
    inc = [x for x in items if x["ukljuceno"]]
    by = {p: sum(x["sati"] for x in inc if x["prioritet"] == p) for p in FLUXIO_PRIORITIES}
    hours = sum(x["sati"] for x in inc)
    base = hours * rate
    disc = base * discount / 100
    net = base - disc
    tax = net * 0.20 if vat else 0
    return {"hours": hours, "by_hours": by, "by_price": {p: h * rate for p, h in by.items()}, "base": base,
            "discount": disc, "net": net, "vat": tax, "total": net + tax, "days": max(1, math.ceil(hours / 6))}


FLUXIO_OFFER_INTRO = ("Poštovani,\n\nna osnovu tehničke analize sajta {sajt} pripremili smo pregled onoga što smo primetili "
                      "i predlog radova koji će sajtu doneti bolju vidljivost u Google pretrazi, brže učitavanje i više upita "
                      "od posetilaca. Trenutna tehnička ocena sajta je {ocena}/100.\n\nRadove smo podelili po prioritetu, tako "
                      "da možete krenuti od onoga što je neophodno, a ostalo uključiti po potrebi.")
FLUXIO_OFFER_TERMS = ("Plaćanje: 50% avansno, 50% po završetku radova.\nPristup: potreban je administratorski pristup sajtu "
                      "(i hostingu, ako se radi optimizacija servera).\nCene su izražene bez troškova eventualnih plaćenih "
                      "dodataka (CDN, premium plugin-ovi).")


def fluxio_offer_html(domain, pages, robots, vitals, items, settings, img_src=lambda k: "", pdf=False):
    """settings: client, author, number, rate, currency, discount, vat, valid_days, intro, terms."""
    site = fr.fluxio_domain_pages(pages, domain)
    stats = fr.fluxio_site_stats(site, robots, vitals)
    issues = fr.fluxio_site_issues(site, robots, vitals)
    overall, cats = fr.fluxio_scores(issues, stats["pages"])
    grade, glabel = fr.fluxio_grade(overall)
    host = urlparse(domain).netloc or domain
    cur = settings.get("currency", "EUR")
    rate = float(settings.get("rate", 30))
    tot = fluxio_offer_totals(items, rate, float(settings.get("discount", 0)), bool(settings.get("vat")))
    today = datetime.date.today()
    valid = today + datetime.timedelta(days=int(settings.get("valid_days", 15)))
    client = settings.get("client", "")
    intro = settings.get("intro") or FLUXIO_OFFER_INTRO
    intro = intro.replace("{sajt}", host).replace("{klijent}", client or "").replace("{ocena}", str(overall))
    h = [fluxio_report_head(f"Ponuda — {host}", pdf)]
    a = h.append

    a(f"""<table width="100%" cellspacing="0" cellpadding="0"><tr><td valign="middle">
<span class="eyebrow">{fluxio_e(FLUXIO_COMPANY.upper())} · PONUDA ZA UNAPREĐENJE SAJTA</span>
<h1>{fluxio_e(host)}</h1>
<p class="muted">{('Za: <b>' + fluxio_e(client) + '</b><br>') if client else ''}Ponuda br. <b>{fluxio_e(settings.get('number', ''))}</b>
· Datum: {today:%d.%m.%Y.} · Važi do: <b>{valid:%d.%m.%Y.}</b>{('<br>Pripremio: ' + fluxio_e(settings.get('author'))) if settings.get('author') else ''}</p>
</td><td width="270" align="right" valign="middle"><img src="{img_src('score')}" width="260" height="220"></td></tr></table>""")
    a("".join(f"<p>{fluxio_e(par)}</p>" for par in intro.split("\n\n") if par.strip()).replace("\n", "<br>"))

    # 1. Šta smo primetili — najvažniji nalazi, grupisani po poslovnoj temi
    a("<h2>1. Šta smo primetili</h2>")
    n = max(1, stats["pages"])
    important = [i for i in issues if i["sev"] in ("Kritično", "Upozorenje")]
    themes = {}
    for i in important:
        themes.setdefault(i["cat"], []).append(i)
    if not themes:
        a("<p>Sajt je tehnički u dobrom stanju — predlažemo samo dodatna unapređenja navedena ispod.</p>")
    for cat in fr.FLUXIO_CATEGORIES:
        if cat not in themes:
            continue
        title, impact = FLUXIO_THEMES[cat]
        a(f"<h3>{fluxio_e(title)} <span class='muted' style='font-size:9pt'>· ocena {cats[cat]}/100</span></h3>"
          f"<p class='muted'>{fluxio_e(impact)}</p><ul>")
        for i in themes[cat][:4]:
            share = f"{i['count']} od {n} stranica" if i["count"] <= n else f"{i['count']} stavki"
            a(f"<li><b>{fluxio_e(i['title'])}</b> — {share}. {fluxio_e(i['why'])}</li>")
        a("</ul>")

    from fluxio_psi_report import fluxio_psi_html
    a(fluxio_psi_html(fr.fluxio_psi_for(vitals, site), "offer", pdf))

    # 2. Predlog radova po prioritetu
    a("<h2>2. Predlog radova</h2><p>Stavke su podeljene u tri nivoa — <b style='color:#e0464c'>Mora</b> (neophodno), "
      "<b style='color:#c98400'>Treba</b> (preporučeno) i <b style='color:#3e63dd'>Može</b> (dodatno).</p>")
    inc = [x for x in items if x["ukljuceno"]]
    for prio in FLUXIO_PRIORITIES:
        group = [x for x in inc if x["prioritet"] == prio]
        if not group:
            continue
        color, label, desc = FLUXIO_PRIORITY_INFO[prio]
        a(f"<h3><span style='color:{color}'>{prio}</span> — {label}</h3><p class='muted'>{desc}</p>"
          "<table class='data' cellspacing='0' cellpadding='6' width='100%'>"
          + fluxio_th(["Paket", "Šta radimo", "Sati", "Iznos"], {"Paket": 115, "Sati": 40, "Iznos": 95}))
        for x in group:
            basis = f"<br><span class='muted' style='font-size:8pt'>Osnov: {fluxio_e(x['osnov'])}</span>" if x.get("osnov") else ""
            a(f"<tr><td class='muted'>{fluxio_e(x['paket'])}</td><td><b>{fluxio_e(x['stavka'])}</b>{basis}</td>"
              f"<td align='right'>{x['sati']:g}</td><td align='right'>{fluxio_money(x['sati'] * rate, cur)}</td></tr>")
        a(f"<tr><td></td><td align='right'><b>Ukupno „{prio}“</b></td><td align='right'><b>{tot['by_hours'][prio]:g}</b></td>"
          f"<td align='right'><b>{fluxio_money(tot['by_price'][prio], cur)}</b></td></tr></table>")

    # 3. Investicija
    a("<h2>3. Investicija</h2><table class='data' cellspacing='0' cellpadding='7' width='100%'>"
      + fluxio_th(["Opis", "Iznos"], {"Iznos": 160}))
    a(f"<tr><td>Ukupno {tot['hours']:g} sati × {fluxio_money(rate, cur)}</td><td align='right'>{fluxio_money(tot['base'], cur)}</td></tr>")
    if tot["discount"]:
        a(f"<tr><td>Popust {float(settings.get('discount', 0)):g}%</td><td align='right'>− {fluxio_money(tot['discount'], cur)}</td></tr>")
    if tot["vat"]:
        a(f"<tr><td>Osnovica</td><td align='right'>{fluxio_money(tot['net'], cur)}</td></tr>"
          f"<tr><td>PDV 20%</td><td align='right'>{fluxio_money(tot['vat'], cur)}</td></tr>")
    a(f"<tr><td bgcolor='#fff8f5'><span class='total'>UKUPNO{' sa PDV-om' if tot['vat'] else ''}</span></td>"
      f"<td bgcolor='#fff8f5' align='right'><span class='total'>{fluxio_money(tot['total'], cur)}</span></td></tr></table>")
    must = tot["by_price"]["Mora"]
    if must:
        a(f"<p class='note'>Minimum za rešavanje kritičnih problema (samo stavke „Mora“): <b>{fluxio_money(must * (1 - float(settings.get('discount', 0)) / 100), cur)}</b>"
          f"{' + PDV' if tot['vat'] else ''}. Procenjeno trajanje svih uključenih radova: <b>{tot['days']} radnih dana</b>.</p>")

    # 4. Šta dobijate
    a("<h2>4. Šta dobijate</h2><ul>"
      "<li><b>Sajt koji Google lakše čita i razume</b> — ispravno indeksiranje, jasni naslovi i opisi.</li>"
      "<li><b>Brže učitavanje</b> — manje odustajanja posetilaca, posebno na mobilnim telefonima.</li>"
      "<li><b>Profesionalniji prikaz u pretrazi i na društvenim mrežama</b> — privlačniji rezultati, više klikova.</li>"
      "<li><b>Izveštaj pre/posle</b> — merljiv dokaz šta je urađeno i kako se ocena sajta promenila.</li></ul>"
      "<p class='muted'>Napomena: pozicije u Google-u zavise i od konkurencije, sadržaja i linkova sa drugih sajtova, "
      "pa ih niko ne može garantovati. Tehnička ispravnost je preduslov da bi se uloženi rad u sadržaj i marketing isplatio.</p>")

    # 5. Sledeći koraci + uslovi
    a("<h2>5. Sledeći koraci</h2><ol><li>Potvrda ponude (izbor stavki).</li><li>Dostava pristupa sajtu.</li>"
      f"<li>Realizacija — oko {tot['days']} radnih dana.</li><li>Kontrolna analiza i predaja izveštaja pre/posle.</li></ol>")
    terms = settings.get("terms") or FLUXIO_OFFER_TERMS
    a("<h3>Uslovi</h3>" + "".join(f"<p class='muted'>{fluxio_e(t)}</p>" for t in terms.split("\n") if t.strip()))
    a(f"""<p class="foot"><b>{fluxio_e(FLUXIO_COMPANY)}</b> · {fluxio_e(FLUXIO_WEBSITE)} · {fluxio_e(FLUXIO_SUPPORT_EMAIL)}<br>
Ponuda je zasnovana na automatskoj tehničkoj analizi {stats['pages']} stranica sajta ({today:%d.%m.%Y.}).</p></div></body></html>""")
    return "".join(h), {"overall": overall, "grade": grade, "label": glabel, "totals": tot}
