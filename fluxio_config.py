"""
fluxIO systems — Technical SEO Checker
Centralna podešavanja. PROMENITE vrednosti označene sa  # TODO  pre distribucije.
"""
FLUXIO_APP_NAME = "Technical SEO Checker"
FLUXIO_COMPANY = "fluxIO systems"
FLUXIO_VERSION = "1.3.0"
FLUXIO_BUILD_DATE = "2026-11-29"

FLUXIO_WEBSITE = "https://fluxiosystem.com"                                 # TODO
FLUXIO_SUPPORT_EMAIL = "support@fluxiosystem.com"                           # TODO
FLUXIO_SUPPORT_URL = FLUXIO_WEBSITE + "/podrska"                            # TODO
FLUXIO_GUIDE_URL = FLUXIO_WEBSITE + "/seo-checker/uputstvo"                 # TODO (opciono, online verzija)
FLUXIO_UPDATE_URL = FLUXIO_WEBSITE + "/updates/seo-checker.json"            # TODO
# JSON na FLUXIO_UPDATE_URL:  {"version": "1.2.0", "url": "https://.../download", "notes": "Šta je novo…"}
FLUXIO_FEEDBACK_URL = ""   # TODO opciono: endpoint koji prima POST JSON; prazno = šalje se e-mailom
FLUXIO_BUY_URL = FLUXIO_WEBSITE + "/seo-checker/licenca"                    # TODO

# Licenca — tajni ključ za potpisivanje (PROMENITE i čuvajte van javnog repozitorijuma)
FLUXIO_LICENSE_SECRET = b"fluxio-change-this-secret-2026"                   # TODO
FLUXIO_TRIAL_DAYS = 14

# Nivoi licence. None = bez ograničenja. Menjajte slobodno — sve provere u aplikaciji čitaju ove vrednosti.
FLUXIO_TIERS = {
    "free": {"label": "Besplatna", "projects": 3, "urls": 500, "monitor_urls": 5, "monitor_min": 15, "js_pages": 25,
             "offer": False, "custom_report": True, "white_label": False, "templates": False, "keywords": False, "devices": 1},
    "trial": {"label": "Pro — probni period", "projects": 25, "urls": 10000, "monitor_urls": 100, "monitor_min": 1,
              "js_pages": None, "offer": True, "custom_report": True, "white_label": True, "templates": True, "keywords": True, "devices": 1},
    "pro": {"label": "Pro", "projects": 25, "urls": 10000, "monitor_urls": 100, "monitor_min": 1,
            "js_pages": None, "offer": True, "custom_report": True, "white_label": True, "templates": True, "keywords": True, "devices": 1},
    "agency": {"label": "Agency", "projects": None, "urls": 50000, "monitor_urls": 500, "monitor_min": 1,
               "js_pages": None, "offer": True, "custom_report": True, "white_label": True, "templates": True, "keywords": True, "devices": 3},
}
# Developer: pun pristup za autora aplikacije (ključ se pravi samo alatom tools/fluxio_keygen.py … developer)
FLUXIO_TIERS["developer"] = {"label": "Developer", "projects": None, "urls": None, "monitor_urls": None, "monitor_min": 1,
                             "js_pages": None, "offer": True, "custom_report": True, "white_label": True, "templates": True,
                             "keywords": True, "devices": None}
FLUXIO_TIER_CODES = {"P": "pro", "A": "agency", "D": "developer"}       # slovo u ključu → nivo
FLUXIO_ACCOUNT_API_URL = ""   # TODO (sledeća faza): web servis za naloge i licence — prazno = samo lokalni nalozi

# Video uputstva (prozor „Uputstvo“ → jezičak Video). Prednost ima lokalni fajl (pušta se u aplikaciji, radi bez interneta);
# ako ga nema, „url“ se otvara u pregledaču (npr. YouTube). Oba prazna/nepostojeća = „Video uputstvo uskoro“.
# Fajl: putanja u odnosu na folder aplikacije — ui/video/ ide u .exe (pyinstaller --add-data "ui;ui"). Format: MP4 (H.264 + AAC).
FLUXIO_GUIDE_VIDEOS = {
    "psi_key": {"file": "ui/video/pagespeed-api-kljuc.mp4", "url": ""},   # TODO snimiti video / upisati YouTube link
}
FLUXIO_PRICES = {"pro": "79 € / godišnje", "agency": "199 € / godišnje"}   # TODO prilagodite
FLUXIO_FREE_URL_LIMIT = FLUXIO_TIERS["free"]["urls"]

# Podaci o firmi — Početna strana aplikacije i potpis u izveštajima (besplatna verzija)
FLUXIO_COMPANY_INFO = {
    "name": "Fluxio System",
    "tagline": "Web development · tehnički SEO · održavanje",
    "headline": "Sajtovi koji rade brzo, vidljivo i bez grešaka.",
    "description": ("Pravimo i održavamo WordPress i WooCommerce sajtove, custom rešenja i alate za automatizaciju. "
                    "Ovaj alat koristimo svakog dana da pronađemo šta koči sajt — i da to popravimo."),
    "city": "Beograd, Srbija",                                               # TODO
    "phone": "+381 6x xxx xxxx",                                             # TODO
    "services": [
        ("Izrada sajtova", "WordPress i WooCommerce sajtovi po meri — brzi, pregledni i laki za uređivanje."),
        ("Tehnički SEO", "Analiza, ispravka indeksiranja, meta podataka, strukture i Schema podataka."),
        ("Brzina sajta", "Optimizacija slika, keširanje, Core Web Vitals i podešavanje servera."),
        ("Održavanje i monitoring", "Ažuriranja, bekap, praćenje dostupnosti i vremena odziva."),
        ("Custom plugin-ovi", "Admin alati, integracije i blok arhitektura (ACF, Gutenberg, Tailwind)."),
        ("Desktop alati i automatizacija", "Python aplikacije za analizu, izveštaje i obradu podataka."),
    ],
    "community_url": "https://fluxiosystem.com/blog",                        # TODO — link „Zajednica“ u zaglavlju
    "cta": "Želite da vam sredimo ove probleme? Pošaljite izveštaj — odgovaramo sa ponudom u roku od 24 h.",
}

FLUXIO_LAYOUT_VERSION = 7     # povećajte kad dodate/uklonite dock module (resetuje sačuvan raspored)
