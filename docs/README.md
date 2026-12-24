# fluxIO Technical SEO Checker — dokumentacija

Desktop aplikacija (Python 3 + PyQt6) za tehničku SEO analizu i reviziju kvaliteta izrade sajtova, sa izveštajima i
ponudama za klijente. Ova dokumentacija je za **developera/vlasnika** aplikacije: kako je napravljena, gde se šta menja
i kako se rade licence.

| # | Dokument | Sadržaj |
|---|---|---|
| 01 | [Arhitektura](01-arhitektura.md) | slojevi, fajlovi, globalno stanje `fx`, tok podataka |
| 02 | [Interfejs](02-interfejs.md) | glavni meni, kategorije, zaglavlje, traka „Pokreni analizu“, nalazi, teme, dodavanje modula |
| 03 | [Analiza (jezgro)](03-analiza.md) | kako radi crawl, šta se meri po stranici, provere servera, model podataka |
| 04 | [Nalazi i ocene](04-nalazi-i-ocene.md) | SEO provere, kvalitet izrade, bodovanje, spojeni „Nalazi“ |
| 05 | [Dizajn i kod](05-dizajn-i-kod.md) | framework-ci, boje, tipografija, kontrast, JS render |
| 06 | [Izveštaji, ponuda, izvoz](06-izvestaji.md) | vrste izveštaja, HTML/PDF, pravila ponude, Excel/CSV |
| 07 | [Preuzimanje slika](07-slike.md) | backup slika po stranicama ili u jedan folder, pojedinačno |
| 08 | [Nalozi i licence](08-nalozi-i-licence.md) | uloge, ključevi, **licenca za administratora/developera**, plan za web licence |
| 09 | [Projekti i podaci](09-projekti-i-podaci.md) | `.fxseo`, podešavanja (`QSettings`), fajlovi u AppData |
| 10 | [Monitoring, PageSpeed, JS render](10-monitoring-i-js.md) | praćenje odziva, Web Vitals, Chromium render |
| 11 | [Razvoj i distribucija](11-razvoj-i-distribucija.md) | pokretanje, testiranje, pakovanje u .exe, kontrolna lista pre izdavanja |
| 12 | [PageSpeed (Lighthouse)](12-pagespeed.md) | kontrolna tabla, izbor stranica, API ključ, PageSpeed u izveštajima i ponudi |
| 13 | [Ključne reči i sadržaj](13-kljucne-reci.md) | reči sajta i po stranicama, oblici reči (srpski), označavanje, šablon .fxkw, licenca |

## Brzi start

```powershell
pip install -r requirements.txt
python main.py
```

Pri prvom pokretanju aplikacija traži da napravite **nalog** (prvi nalog je administrator). Za pun pristup napravite
sebi developerski ključ i unesite ga pri pravljenju naloga — vidi [08 — Nalozi i licence](08-nalozi-i-licence.md):

```powershell
python tools/fluxio_keygen.py vas@email.rs developer 3650
```

Rad: meni levo → **Analiza sajta** → upišite sajt → **▶ Pokreni analizu**. Desno su nalazi po kategorijama, u centru
„Svi nalazi“ i detaljne tabele. Izveštaji su u meniju levo → **Izveštaji i ponude**.

> Korisničko uputstvo (za kupce) je u aplikaciji: zaglavlje → **Dokumentacija** (`dialogs/fluxio_help_content.py`).
> Kratak tehnički pregled je i u [`PROJECT_OVERVIEW.md`](../PROJECT_OVERVIEW.md).
