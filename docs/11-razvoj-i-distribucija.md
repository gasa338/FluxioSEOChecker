# 11 — Razvoj i distribucija

## Pokretanje

```powershell
pip install -r requirements.txt
python main.py
```

`run.bat` pravi `.venv` pri prvom pokretanju. Projekat se može otvoriti i direktno: `python main.py putanja\projekat.fxseo`.

Zavisnosti: PyQt6, requests, beautifulsoup4, lxml (brži parser; bez njega `html.parser`), openpyxl, Pillow;
opciono PyQt6-WebEngine (JS render), certifi (dolazi sa requests; TLS provera).

## Testiranje bez prozora

Ceo prozor može da se sklopi i testira bez ekrana — tako su proverene sve funkcije:

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'; $env:QT_QPA_FONTDIR = 'C:\Windows\Fonts'
python moj_test.py
```

U testu: napravite `QApplication`, postavite `fx["settings"] = QSettings("test.ini", QSettings.Format.IniFormat)`,
`fluxio_apply_theme(app, "light")`, `main.fluxio_setup_logging()`, `fx["timer"] = QTimer(singleShot=True)`,
`win = main.fluxio_build_window()` (bez prijave), pa `fluxio_core.fluxio_crawl(urls, 3, fluxio_crawl_ctrl.fluxio_on_item, …)`
i `fluxio_crawl_ctrl.fluxio_on_done({})`. Snimak: `win.grab().save("x.png")`.
Za naloge u testu preusmerite fajl: `fluxio_accounts.fluxio_accounts_path = lambda: "test_accounts.json"`.

Tip: `sys.excepthook = lambda *a: traceback.print_exception(*a)` — inače izuzetak u Qt slotu ruši proces bez poruke.

## Git

- Ne čuvati `__pycache__/` ni `.venv/` u repozitorijumu (dodati u `.gitignore`).
- `fluxio_config.py` sadrži `FLUXIO_LICENSE_SECRET` — za javni repozitorijum izdvojiti ga (npr. promenljiva okruženja).

## Pakovanje u .exe

```powershell
pyinstaller --noconsole --name "fluxIO SEO Checker" --add-data "ui;ui" main.py
```

`FLUXIO_DIR` koristi `sys._MEIPASS`, pa `ui/` (QSS, .ui, ikonice) radi i iz .exe. Za JS render uključiti QtWebEngine
(znatno veći paket).

## Kontrolna lista pre izdavanja

- [ ] `fluxio_config.py`: sve `# TODO` vrednosti (sajt, e-mail, telefon, grad, URL ažuriranja, `community_url`, cene).
- [ ] **Nov `FLUXIO_LICENSE_SECRET`** (i nov developer ključ za sebe posle promene).
- [ ] `FLUXIO_VERSION` / `FLUXIO_BUILD_DATE`; JSON za ažuriranja na `FLUXIO_UPDATE_URL`: `{"version", "url", "notes"}`.
- [ ] `tools/` i `docs/` ne idu kupcima.
- [ ] Probni rad: prvi nalog, aktivacija Pro ključa, analiza sajta, izveštaji HTML/PDF, Excel, preuzimanje slika.
