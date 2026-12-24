"""
fluxIO systems — sadržaj korisničkog uputstva i FAQ (HTML). Menjajte slobodno; svaka sekcija = (id, naslov, html).
"""
FLUXIO_HELP_CSS = """<style>
body { font-family: 'Segoe UI'; font-size: 10pt; color: #1d222b; }
h3 { color: #12151a; font-size: 14pt; margin: 4px 0 10px 0; }
h4 { color: #12151a; font-size: 11pt; margin: 14px 0 4px 0; }
p, li { line-height: 150%; }
code { background: #f3f1ec; font-family: Consolas; }
.note { color: #677080; }
.k { background: #eef0f3; font-family: Consolas; padding: 1px 4px; }
td, th { padding: 6px 8px; border-bottom: 1px solid #e4e7ec; }
th { color: #677080; font-size: 8.5pt; text-align: left; }
.q { font-weight: bold; color: #12151a; margin-top: 12px; }
</style>"""

# Uputstvo za Google PageSpeed API ključ — jedan tekst za prozor „Uputstvo“ (kontrolna tabla PageSpeed) i Dokumentaciju.
# Video: fluxio_config.FLUXIO_GUIDE_VIDEOS["psi_key"].
FLUXIO_PSI_KEY_GUIDE = """
<p>Google PageSpeed testove izvršava Google, a za to traži <b>API ključ</b> — bez njega Google ne dozvoljava nijedan test.
Ključ je <b>besplatan</b> (25.000 testova dnevno), pravi se jednom i traje dok ga ne obrišete. Platna kartica nije potrebna.</p>

<h4>1. Prijava u Google Cloud Console</h4>
<p>Otvorite <b>console.cloud.google.com</b> i prijavite se bilo kojim Google nalogom (npr. Gmail). Pri prvom ulasku
prihvatite uslove korišćenja.</p>

<h4>2. Novi projekat</h4>
<p>Gore levo kliknite na izbor projekta → <b>New project</b> (Novi projekat). Naziv npr. <i>fluxIO PageSpeed</i> →
<b>Create</b>. Sačekajte nekoliko sekundi i proverite da je novi projekat izabran gore levo.</p>

<h4>3. Uključivanje PageSpeed Insights API-ja</h4>
<p>Meni ☰ → <b>APIs &amp; Services</b> → <b>Library</b>. U pretragu upišite <i>PageSpeed Insights API</i>, otvorite ga
i kliknite <b>Enable</b> (Omogući).</p>

<h4>4. Pravljenje ključa</h4>
<p>Meni ☰ → <b>APIs &amp; Services</b> → <b>Credentials</b> → <b>+ Create credentials</b> → <b>API key</b>.
Pojaviće se ključ (počinje sa <code>AIza…</code>) — kliknite ikonicu za kopiranje.</p>

<h4>5. Zaštita ključa (preporučeno)</h4>
<p>Kod ključa kliknite <b>Edit API key</b> (olovka) → <b>API restrictions</b> → <b>Restrict key</b> → označite samo
<i>PageSpeed Insights API</i> → <b>Save</b>. Tako ključ, ako ga neko vidi, ne može da se koristi ni za šta drugo.
<i>Application restrictions</i> ostavite na <b>None</b> (aplikacija radi sa vašeg računara).</p>

<h4>6. Unos u aplikaciju</h4>
<p><b>Brzina i monitoring → PageSpeed</b> → polje <b>API ključ</b> → nalepite ključ (<span class='k'>Ctrl+V</span>) →
<b>Proveri ključ</b>. Kada piše „Ključ je ispravan“, izaberite stranice i kliknite <b>▶ Pokreni PageSpeed</b>.
Ključ se čuva samo na ovom računaru.</p>

<h4>Ako nešto ne radi</h4>
<table cellspacing='0'>
<tr><th>Poruka</th><th>Rešenje</th></tr>
<tr><td>Ključ nije ispravan</td><td>Ključ nije ceo ili ima razmak — kopirajte ga ponovo (korak 4).</td></tr>
<tr><td>PageSpeed Insights API nije uključen</td><td>Uradite korak 3 u <b>istom</b> projektu u kome je ključ; posle
uključivanja sačekajte 1–2 minuta.</td></tr>
<tr><td>Ključ nije dozvoljen za ovaj API</td><td>U koraku 5 je izabran drugi API — označite PageSpeed Insights API.</td></tr>
<tr><td>Google je ograničio broj testova</td><td>Previše testova odjednom: smanjite „Paralelno“ na 1–2 ili sačekajte minut.
Dnevni limit (25.000) se obnavlja svakog dana.</td></tr>
<tr><td>Google nije uspeo da učita stranicu</td><td>Sajt blokira Google (zaštita, Cloudflare provera), stranica vraća grešku
ili se predugo učitava — otvorite je u pregledaču i proverite.</td></tr>
</table>
"""

FLUXIO_HELP_SECTIONS = [
    ("start", "Brzi start", """
<ol>
<li><b>Ulaz</b> — u modulu <i>Ulaz</i> nalepite URL-ove (jedan po redu), učitajte <code>.txt / .xlsx</code> fajl,
ili kliknite <b>Sitemap…</b> (modul <i>Sitemap</i>): upišite domen, pronađite mape sajta i dodajte izabrane URL-ove u listu.</li>
<li><b>Analiza</b> — kliknite <b>Pokreni analizu</b> u gornjoj traci (<span class='k'>F5</span>). Tu se vide i status i napredak.</li>
<li><b>Pregled</b> — modul <i>Pregled</i> daje ocenu sajta i listu problema po prioritetu. Klik na problem prikazuje pogođene stranice;
dupli klik na stranicu je otvara u svim modulima.</li>
<li><b>Detalji</b> — izaberite stranicu u modulu <i>URL-ovi</i>; svi moduli prikazuju samo tu stranicu.
„Sve stranice“ vraća zbirni prikaz.</li>
<li><b>Izveštaj za klijenta</b> — <i>Izveštaji → Kompletan izveštaj sajta</i> (<span class='k'>Ctrl+R</span>), pa HTML ili PDF.</li>
<li><b>Sačuvajte projekat</b> (<span class='k'>Ctrl+S</span>) da biste kasnije otvorili rezultate bez ponovne analize.</li>
</ol>"""),
    ("layout", "Moduli i raspored prozora", """
<p>Svaki deo aplikacije je <b>modul</b> u posebnom prozoru (dock). Module možete:</p>
<ul>
<li>prevući na drugu stranu prozora ili jedan preko drugog (postaju tabovi),</li>
<li>odvojiti u poseban prozor (dupli klik na naslov modula) — korisno na drugom monitoru,</li>
<li>zatvoriti i ponovo uključiti iz menija <i>Prikaz → Moduli</i>.</li>
</ul>
<p><i>Prikaz → Zaključaj raspored</i> sprečava slučajno pomeranje. <i>Vrati podrazumevani raspored</i> vraća početno stanje.
Raspored se automatski pamti pri zatvaranju.</p>"""),
    ("modules", "Šta prikazuje koji modul", """
<table cellspacing='0'>
<tr><th>Modul</th><th>Sadržaj</th></tr>
<tr><td><b>Pregled</b></td><td>Ocena sajta (0–100), ključni brojevi, problemi po prioritetu sa preporukama.</td></tr>
<tr><td><b>Meta pregled</b></td><td>Status, preusmerenja, indeksabilnost, platforma, HTTPS, kompresija, težina stranice, title, description, canonical, robots, OG, lang, charset, viewport.</td></tr>
<tr><td><b>Struktura stranice</b></td><td>HTML stablo (otvara/zatvara se) i hijerarhija sadržaja po H tagovima za Header / Sadržaj / Footer.</td></tr>
<tr><td><b>Svi meta tagovi</b></td><td>Kompletan popis meta, link i title tagova.</td></tr>
<tr><td><b>H tagovi / Paragrafi</b></td><td>Naslovi sa proverom hijerarhije; paragrafi sa brojem reči i naslovom pod kojim su.</td></tr>
<tr><td><b>Linkovi</b></td><td>Interni, eksterni, kontakt (mail, tel, WhatsApp, Viber), anchor tekst, rel, nofollow, target.</td></tr>
<tr><td><b>Slike</b></td><td>Sve slike: &lt;img&gt;, &lt;picture&gt;, pozadinske slike (inline style, data-bg, &lt;style&gt;, CSS fajlovi), video poster.
Status, alt, veličina, format, lazy, dimenzije. <b>Klik na red prikazuje sliku.</b></td></tr>
<tr><td><b>Asseti</b></td><td>Svi resursi po stranici: CSS, JS, fontovi, slike, video, iframe, ikonice, resource hints — status, veličina, render-blocking, mixed content.</td></tr>
<tr><td><b>Robots.txt</b></td><td>Status fajla, sitemap-i, Googlebot i AI botovi, blokirani resursi + školski primer ispravke.</td></tr>
<tr><td><b>Schema</b></td><td>JSON-LD i Microdata, tipovi i provera obaveznih polja.</td></tr>
<tr><td><b>Web Vitals</b></td><td>Google PageSpeed (lab i stvarni korisnici). Potreban je API ključ za veći broj testova.</td></tr>
<tr><td><b>Vizualizacije</b></td><td>Grafikoni i URL struktura sajta kao stablo.</td></tr>
<tr><td><b>Izveštaj</b></td><td>Kompletan izveštaj sajta za klijenta — HTML i PDF.</td></tr>
<tr><td><b>Debug konzola</b></td><td>Log aplikacije, sistemske informacije (za podršku).</td></tr>
</table>
<p class='note'>U svakoj tabeli: desni klik = kopiranje, otvaranje URL-a, CSV izvoz; „Samo problemi“ filtrira redove sa upozorenjima i greškama.</p>"""),
    ("images", "Slike i pozadinske slike", """
<p>Alat pronalazi slike iz više izvora:</p>
<ul>
<li><b>IMG</b> — &lt;img&gt; (src, data-src, srcset, lazy plugin-ovi)</li>
<li><b>Picture source</b> — alternativni formati u &lt;picture&gt;</li>
<li><b>Pozadina (inline style)</b> — <code>style="background-image:url(...)"</code></li>
<li><b>Pozadina (lazy data-*)</b> — <code>data-bg</code>, <code>data-background</code>… (lazy load biblioteke)</li>
<li><b>Pozadina (&lt;style&gt;)</b> i <b>Pozadina (CSS fajl)</b> — pravila iz CSS-a, ali <b>samo ako selektor postoji na stranici</b></li>
<li><b>Video poster</b>, <b>Input image</b>, <b>SVG &lt;image&gt;</b></li>
</ul>
<p>Pozadinske slike nemaju alt i Google ih ne indeksira kao slike — sadržajne slike (proizvodi, ljudi, usluge) treba da budu &lt;img&gt;.</p>"""),
    ("projects", "Projekti i pravila analize", """
<p>Svaki sajt (klijent) ima svoj <b>projekat</b> sa pravilima — <i>Fajl → Podešavanja projekta</i> (<span class='k'>Ctrl+Shift+E</span>):</p>
<ul><li><b>Obim analize</b> — isključi ili analiziraj samo određene URL-ove (npr. <code>/wp-admin/*</code>, <code>*/tag/*</code>,
<code>re:\\?page=\\d+</code>), preskoči parametre, poštuj robots.txt, maksimum URL-ova, User-Agent i niti.</li>
<li><b>Namerno (nije greška)</b> — stranice koje klijent namerno drži van Google-a (korpa, nalog, zahvalnica). Ne smanjuju ocenu.</li>
<li><b>Provere</b> — isključite proveru ili promenite njen prioritet (npr. og:image nije bitan za ovaj sajt).</li>
<li><b>Pragovi</b> — dužine title/opisa, KB za slike, ms za odziv, broj reči.</li></ul>
<p>Pravila se čuvaju u <code>.fxseo</code> fajlu; <b>Sačuvaj kao šablon</b> pravi <code>.fxprofile</code> za druge slične projekte.</p>"""),
    ("analysis", "Analiza sajta — početak rada i nalazi", """
<ol>
<li>Meni levo → <b>Analiza sajta</b> → <b>▶ Nova analiza…</b> (ili upišite sajt na vrhu i Enter, <span class='k'>F5</span>).
Otvara se prozor <b>Nova analiza sajta</b>: upišite sajt → <b>Pronađi stranice</b> (čita se mapa sajta / sitemap) →
levo označite <b>grane</b> (npr. stranice i proizvodi, bez arhive bloga), desno uredite <b>listu stranica</b> (dodavanje,
fajl, prevlačenje, Delete) → proverite podešavanja (User-Agent, niti, pauza, najviše stranica, robots.txt) →
<b>▶ Pokreni analizu</b>. Otvara se prozor napretka sa stanjem servera.</li>
<li><b>↻ Ponovi analizu</b> ponovo analizira istu listu bez prozora (npr. posle ispravki na sajtu).</li>
<li>Ispod trake je panel: levo <b>Analiza</b> (sajt, broj stranica, greške, stanje servera, ključne reči), desno
<b>Stranice</b> — skenirane stranice (klik = rezultati samo za tu stranicu, „Sve stranice“ = ceo sajt).
Panel se skuplja dugmetom <b>Skupi ▴</b> ili <b>Stranice ▴</b> u traci, a visina se menja prevlačenjem granice.</li>
<li>Desno je panel <b>Nalazi</b>: svi problemi, upozorenja i informacije po kategorijama, sa filterima i pretragom.
Klik na nalaz → ispod objašnjenje i rešenje, a u centru sve pogođene stranice sa svim parametrima.</li>
<li>U centru, jezičak <b>Svi nalazi</b> prikazuje sve u jednoj listi. Klik na nalaz → tabela pogođenih stranica, a ispod
<b>analiza izabrane stranice</b> — ključni parametri i <i>svi</i> nalazi za tu stranicu, sa rešenjem.</li>
<li>Ostali jezičci (Meta pregled, Slike, Linkovi…) su detaljne tabele kao i ranije.</li>
</ol>
"""),
    ("keywords", "Ključne reči i sadržaj (Pro)", """
<p>Jezičak <b>Analiza sajta → Ključne reči</b> proverava da li sadržaj sajta odgovara onome što sajt prodaje ili nudi
(npr. prodavnica nakita: <i>nakit, zlatni prsten, ogrlica, minđuše</i>).</p>
<ol>
<li><b>Ključne reči sajta</b> — jedna po redu (fraze su dozvoljene). Prate se na svim stranicama.</li>
<li><b>Stranice i reči koje moraju da se pojave</b> — za poznate stranice upišite stranicu i reči, npr.
<code>/prstenje/</code> → <i>prsten, burma, dijamant</i>. Stranica može biti putanja, ceo URL ili šablon
(<code>*/prstenje/*</code>). <b>+ Izabrana stranica</b> dodaje stranicu izabranu u tabeli.</li>
<li>Tabela <b>Stranice</b>: status (sve reči / <span style='color:#e0464c'>nedostaje</span> /
<span style='color:#c98400'>nije u Title ili H1</span>), pronađene reči, broj pogodaka, gustina. Tabela <b>Ključne reči</b>:
na koliko stranica, u Title, u H1, pojavljivanja i oblici koji postoje na sajtu.</li>
<li>Ispod: <b>sadržaj izabrane stranice</b> (URL, Title, opis, Header / Sadržaj / Footer sa H naslovima, tekst, ALT slika)
sa označenim rečima — svaka reč svojom bojom; <b>podebljano</b> = tačan oblik, <u>podvučeno</u> = drugi oblik
(množina, padež, bez kvačica, ćirilica). U jezičku <b>Struktura stranice</b> obojeni su i naslovi i elementi sa rečima.</li>
<li><b>Sačuvaj šablon…</b> / <b>Učitaj šablon…</b> — reči i pravila kao <code>.fxkw</code> fajl (za isti sajt kasnije ili sličan
sajt). Uz projekat se čuvaju automatski.</li>
</ol>
<p class='note'>Oblici reči: prsten → prstena, prstenje, prstenovi; ogrlica → ogrlice, ogrlici; zlatni prsten → zlatnog prstena;
minđuše → minduse/mindjuse; nakit → накит. Isključite „Oblici reči“ za samo tačno upisan oblik.
Rezultat ulazi u izveštaj (sekcija „Ključne reči i sadržaj“). Nije dostupno u besplatnoj verziji.</p>"""),
    ("imagesdl", "Preuzimanje slika sa sajta (backup)", """
<p>Analiza sajta → jezičak <b>Slike</b> → <b>Preuzmi sve slike…</b> (ili ☰ → Fajl → Preuzmi sve slike sa sajta…):</p>
<ul>
<li><b>Po stranicama</b> — svaka stranica u svom folderu (<code>001-pocetna</code>, <code>002-o-nama</code>…).</li>
<li><b>Sve u jedan folder</b> — svaka slika samo jednom.</li>
<li>Uz slike se upisuje <code>slike.csv</code>: fajl, URL, stranice, tip, ALT, veličina, status.</li>
</ul>
<p>Pojedinačno: izaberite redove u tabeli (Ctrl/Shift + klik) → <b>Preuzmi izabrane</b>, ili jednu sliku → <b>Sačuvaj sliku…</b>
u panelu pregleda. Opcije: pozadinske slike, ikonice i SVG, samo izabrana stranica.</p>
"""),
    ("accounts", "Nalozi i licence", """
<p>Pri prvom pokretanju pravite <b>svoj nalog</b> (ime, e-mail, lozinka). Prvi nalog na računaru je <b>administrator</b> i može
da dodaje naloge, postavlja nove lozinke i menja uloge (Nalog → Upravljanje nalozima). Licenca je vezana za nalog.</p>
<p><b>Developer</b> nalog ima pun pristup (bez ograničenja) i <b>Generator licenci</b>. Dobija se samo developerskim ključem:
<code>python tools/fluxio_keygen.py vas@email.rs developer 3650</code>.</p>
<p>„Zapamti prijavu“ preskače prijavu na tom računaru; „Odjavi se“ je u meniju naloga (gore desno).</p>
"""),
    ("quality", "Kvalitet izrade sajta (tehnička revizija)", """
<p>Modul <b>Kvalitet izrade</b> ocenjuje kako je sajt tehnički urađen — nezavisno od SEO-a — u šest oblasti:
<b>Bezbednost</b> (HTTPS, HSTS, CSP i ostala zaglavlja, kolačići, zastarele biblioteke), <b>Server i HTTPS</b>
(TLS sertifikat, HTTP/2, preusmerenja, www/bez www, odgovor 404, TTFB, kompresija), <b>Brzina i performanse</b>
(Core Web Vitals, težina, keš, slike, fontovi, DOM), <b>Pristupačnost</b> po WCAG 2.1 AA (alt, labele, dugmad, jezik,
zoom, naslovi), <b>Kvalitet koda</b> (DOCTYPE, kodna strana, duplirani id, zastareli tagovi, pokvareni resursi i linkovi,
JS greške) i <b>Mobilni prikaz</b>. Sedma oblast je postojeća <b>SEO ocena</b>.</p>
<p>Svaka provera ima rezultat (<i>Prošlo / Delimično / Nije prošlo / Nije primenljivo</i>), težinu, nalaz sa primerima,
objašnjenje, preporuku i <b>standard</b> na koji se oslanja (WCAG, Lighthouse, OWASP, W3C, RFC). Klik na karticu oblasti
filtrira tabelu. <i>Nije primenljivo</i> znači da podatak nije meren — npr. Web Vitals (pokrenite modul Web Vitals) ili
JS konzola (Zbirni pregled → JS konzola).</p>
<p><b>Izveštaji → Tehnički izveštaj izrade sajta</b> (Ctrl+Shift+Q) pravi dokument za klijenta: rezime sa ocenama, prioritete,
nalaze po oblastima, podatke o serveru, kontrolnu listu za ručnu (vizuelnu) proveru i metodologiju. Stavke koje zavise od
izgleda (kontrast, tastatura, prikaz na telefonu) navode se kao kontrolna lista, jer ih alat ne može pouzdano izmeriti.</p>
<p class="note">Projekti analizirani starijom verzijom nemaju ove mere — pokrenite analizu ponovo.</p>
"""),
    ("design", "Dizajn i kod (napredna analiza)", """
<p>Modul <b>Dizajn i kod</b> (meni levo → Kvalitet izrade → jezičak „Dizajn i kod“) pokazuje kako je sajt tehnički izrađen,
po stranici i zbirno za ceo sajt:</p>
<ul>
<li><b>Tehnologije</b> — CSS framework (Bootstrap, Tailwind, Foundation, Bulma, UIkit, MUI…) sa verzijom kad je poznata,
page builder (Elementor, Divi, WPBakery, Gutenberg, Oxygen, Bricks…), JavaScript (React, Next.js, Vue, Angular, jQuery…),
ikonice, servisi fontova, analitika i kolačić-baner. „Custom“ znači da nije prepoznat poznat framework.</li>
<li><b>Boje</b> — paleta teksta i pozadina sa uzorcima; <b>Tipografija</b> — familije fontova, skala veličina, H1–H6, osnovni font.</li>
<li><b>Kod</b> — HTML vs. vidljiv tekst (KB i %), DOM, klase, inline stilovi, CSS pravila, !important, media upiti,
CSS promenljive i procena neiskorišćenog CSS-a.</li>
</ul>
<p>Bez renderovanja vrednosti su <i>deklarisane u CSS-u</i> (uključuju i ono što framework definiše, a stranica ne koristi).
Dugme <b>„Izmeri u pregledaču“</b> renderuje stranice u Chromium-u i daje <b>stvarne</b> veličine, boje, naslove i
<b>kontrast teksta</b> (WCAG 1.4.3). Potrebno je <code>pip install PyQt6-WebEngine</code>.</p>
<p>Provere iz ove oblasti ulaze u ocenu kvaliteta izrade, a sekcija „Dizajn sistem i kod“ u Tehnički izveštaj izrade i u Excel izvoz.</p>
"""),
    ("score", "Kako se računa ocena", """
<p>Svaka od pet oblasti (Indeksiranje, Sadržaj i meta, Slike i mediji, Performanse, Tehnička podešavanja) počinje sa 100.
Svaki problem oduzima: <b>težina × (0,4 + 0,6 × udeo pogođenih stranica)</b>; težina je 12 za kritično, 5 za upozorenje, 1,5 za preporuku.
Ukupna ocena je prosek pet oblasti. U modulu <i>Pregled</i> kolona <b>Odbitak</b> i dugme <b>Kako je izračunato?</b> pokazuju tačno
odakle dolazi svaki izgubljeni poen; ista tabela je u izveštaju (sekcija „Kako je izračunata ocena“).</p>"""),
    ("text", "Ceo tekst u tabelama", """
<p>Duži tekst u ćeliji se skraćuje sa „…“. Ceo sadržaj možete videti na četiri načina:</p>
<ul><li><b>Detalji reda</b> (donji modul) — klik na bilo koji red prikazuje sve kolone u punoj dužini, sa prelomom.</li>
<li><b>Prelomi tekst</b> (štikliranje iznad tabele) — ćelije prikazuju ceo tekst u više redova.</li>
<li><b>Dupli klik na ćeliju</b> — otvara prozor sa celim tekstom i dugmetom Kopiraj (dupli klik na URL u zbirnom prikazu otvara stranicu).</li>
<li>Zadržite miš iznad ćelije — tooltip sa celim tekstom; kolone se mogu i proširiti povlačenjem.</li></ul>"""),
    ("summary", "Zbirni pregled (ceo sajt)", """
<p>Kumulativni pregledi za ceo sajt, nezavisno od izabrane stranice:</p>
<ul><li><b>Problemi (zbir)</b> — svi problemi sa brojem i % pogođenih stranica.</li>
<li><b>Sve slike</b> — svaka slika jednom: na koliko stranica se koristi, alt varijante, veličina, format.</li>
<li><b>Svi asseti</b> — CSS/JS/fontovi/slike: na koliko stranica i koliko ukupno KB prenose.</li>
<li><b>Vreme odziva</b> — TTFB i ukupno vreme po stranici, min/prosek/medijana/p90/max.</li>
<li><b>Svi linkovi</b> — jedinstveni linkovi i anchor tekstovi.</li>
<li><b>JS konzola</b> — dugme <i>Renderuj stranice</i> otvara stranice u Chromium-u i beleži greške iz konzole i neučitane resurse
(potreban paket <code>PyQt6-WebEngine</code>).</li></ul>"""),
    ("pagespeed", "PageSpeed (Google Lighthouse) i API ključ", """
<p>Kontrolna tabla <b>Brzina i monitoring → PageSpeed</b> meri brzinu, pristupačnost, najbolje prakse i SEO po Google-u
(Lighthouse) i Core Web Vitals stvarnih korisnika. Pokreće se <b>posebno</b>, posle osnovne analize, i samo za stranice
koje izaberete (najvažnije automatski, ručno ili prvih N) — rezultati ulaze u izveštaj, tehničku specifikaciju i ponudu.
Na kontrolnoj tabli dugme <b>Uputstvo</b> otvara ovo uputstvo i video.</p>
<h4>Kako se podešava API ključ</h4>""" + FLUXIO_PSI_KEY_GUIDE),
    ("monitor", "Monitoring vremena odziva", """
<p>Modul <i>Monitoring odziva</i> periodično (1–60 min) proverava stranice: status, TTFB i ukupno vreme. Istorija se čuva
na računaru, a grafikon prikazuje kretanje odziva za izabranu stranicu (poslednji sat, 24 h, 7 ili 30 dana).
Kada stranica ne radi ili je sporija od praga, stiže obaveštenje u Windows tray-u. Praćenje radi dok je aplikacija otvorena.</p>"""),
    ("offer", "Prilagođeni izveštaj i ponuda", """
<p><b>Prilagođeni izveštaj</b>: izaberite sekcije, prioritete (npr. samo kritično i upozorenja), najveći broj redova po tabeli
i kratke opise — dobijate dokument od 1–3 strane za klijenta.</p>
<p><b>Ponuda za klijenta</b>: „Šta smo primetili“ (nalazi grupisani po poslovnim temama) + predlog radova podeljen na
<b>Mora / Treba / Može</b> sa satima i cenom. Stavke se predlažu automatski iz analize; možete ih isključiti, promeniti
prioritet, naziv i sate. Satnica, valuta, popust, PDV, uvodni tekst i uslovi se pamte.</p>"""),
    ("report", "Izveštaj za klijenta", """
<p><i>Izveštaji → Kompletan izveštaj sajta</i> otvara modul Izveštaj. Unesite naziv klijenta, autora i (opciono) napomenu,
izaberite sajt i kliknite <b>Generiši izveštaj</b>.</p>
<p>Izveštaj sadrži: ukupnu ocenu i ocene po oblastima (Indeksiranje, Sadržaj i meta, Slike i mediji, Performanse,
Tehnička podešavanja), rezime, listu problema po prioritetu sa objašnjenjem i preporukom, grafikone, detalje i pregled po stranicama.</p>
<p><b>HTML</b> je najlepši za slanje i štampu iz pregledača (Ctrl+P → Sačuvaj kao PDF). <b>PDF</b> se pravi direktno iz aplikacije.</p>
<p class='note'>Ocena je orijentaciona: kritični problemi nose više poena od upozorenja, a težina zavisi i od procenta pogođenih stranica.</p>"""),
    ("platforms", "Platforme (ne samo WordPress)", """
<p>Analiza radi za sve sajtove: WordPress, WooCommerce, Shopify, Wix, Squarespace, Webflow, Joomla, Drupal, Magento,
PrestaShop, OpenCart, Ghost, Next.js, Nuxt, Gatsby, Angular i custom sajtove. Platforma se prepoznaje automatski
(kolona <i>Platforma</i>) i preporuke za robots.txt se prilagođavaju.</p>
<p><b>JavaScript sajtovi (SPA):</b> alat čita HTML koji šalje server. Ako je sadržaj gotovo prazan, a stranica ima
<code>&lt;div id="root"&gt;</code> ili sličan kontejner, prikazuje se upozorenje „Sadržaj se verovatno renderuje JavaScript-om“.</p>
<p><b>User-Agent</b> (modul Ulaz) menja kako se alat predstavlja serveru — npr. „Googlebot Smartphone“ da vidite šta dobija Google.</p>"""),
    ("project", "Projekti i izvoz", """
<ul>
<li><b>Fajl → Sačuvaj projekat</b> — čuva sve rezultate u <code>.fxseo</code> fajl (kompresovan JSON).</li>
<li><b>Fajl → Izvezi sve u Excel</b> — svaki modul je poseban list sa stilizovanim zaglavljem, zamrznutim redom i filterom.</li>
<li><b>Izveštaji → Lista problema (Excel)</b> — problemi i svi pogođeni URL-ovi, pogodno za zadatke timu.</li>
<li><b>Vizualizacije → Sačuvaj grafikone kao PNG</b> — za prezentacije.</li>
</ul>"""),
    ("license", "Licenca", """
<p>Prvih 14 dana sve funkcije su otključane (Pro probni period). Zatim aplikacija prelazi u <b>Besplatnu</b> verziju:
3 projekta, 500 URL-ova po analizi, kompletna dijagnostika i izveštaji (sa potpisom Fluxio System). <b>Pro</b> i <b>Agency</b> dodaju
ponude za klijente, izveštaje bez potpisa, šablone projekata, veći monitoring i više URL-ova. Ključ aktivirate u meniju
<i>Licenca</i> (format <code>FXSEO-P261231-XXXXX-XXXXX-XXXXX-XXXXX</code>).</p>"""),
    ("shortcuts", "Prečice na tastaturi", """
<table cellspacing='0'>
<tr><td class='k'>F5</td><td>Pokreni analizu</td></tr><tr><td class='k'>Shift+F5</td><td>Zaustavi</td></tr>
<tr><td class='k'>Ctrl+N / Ctrl+O / Ctrl+S</td><td>Novi / otvori / sačuvaj projekat</td></tr>
<tr><td class='k'>Ctrl+E</td><td>Izvoz u Excel</td></tr><tr><td class='k'>Ctrl+R</td><td>Izveštaj</td></tr>
<tr><td class='k'>Ctrl+G</td><td>Grafikoni</td></tr><tr><td class='k'>Ctrl+Shift+D</td><td>Debug konzola</td></tr>
<tr><td class='k'>F1</td><td>Pomoć</td></tr><tr><td class='k'>F11</td><td>Ceo ekran</td></tr>
</table>"""),
    ("faq", "Česta pitanja (FAQ)", """
<p class='q'>Zašto neke stranice vraćaju 403 ili „Greška konekcije“?</p>
<p>Neki serveri/firewall-ovi (Cloudflare, Wordfence…) blokiraju automatske zahteve. Smanjite broj niti na 1–2 i
probajte drugi User-Agent u modulu Ulaz.</p>
<p class='q'>Zašto se pozadinska slika iz CSS-a ne prikazuje u tabeli?</p>
<p>Prikazuju se samo pravila čiji selektor postoji na stranici. Ako se slika dodaje JavaScript-om, alat je ne vidi u HTML-u.</p>
<p class='q'>Da li alat izvršava JavaScript?</p>
<p>Ne — analizira se HTML koji server vrati (kao prvi prolaz Google-a). Za JS sajtove prikazuje se upozorenje.</p>
<p class='q'>Koliko je ocena sajta tačna?</p>
<p>Ocena služi za prioritete i poređenje kroz vreme, ne kao Google-ov rejting. Kritični problemi (greške, HTTPS, teške slike)
najviše utiču.</p>
<p class='q'>PageSpeed javlja grešku ili „quota“.</p>
<p>Bez API ključa Google dozvoljava mali broj testova. Ključ besplatno dobijate u Google Cloud konzoli (PageSpeed Insights API).</p>
<p class='q'>Gde su podešavanja i logovi?</p>
<p><i>Pomoć → Debug konzola → Sistemske info</i> prikazuje tačne putanje.</p>
<p class='q'>Mogu li da analiziram više sajtova odjednom?</p>
<p>Da. Izveštaj se pravi za jedan sajt — izaberite ga u polju „Sajt“ u modulu Izveštaj.</p>"""),
]
