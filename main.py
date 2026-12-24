"""
fluxIO systems — Technical SEO Checker
Pokretanje:  python main.py
Glavni prozor: glavni meni levo, zaglavlje i strane po kategorijama (fluxio_shell); funkcije su moduli (modules/).
"""
import logging
import logging.handlers
import os
import sys
import traceback

from PyQt6.QtCore import QSettings, Qt, QTimer
from PyQt6.QtGui import QAction, QActionGroup, QGuiApplication
from PyQt6.QtWidgets import QApplication, QMenu, QMessageBox, QToolButton, QTreeWidget

import fluxio_crawl_ctrl as ctrl
from dialogs.fluxio_dlg_about import fluxio_dlg_about
from dialogs.fluxio_dlg_feedback import fluxio_dlg_feedback
from dialogs.fluxio_dlg_help import fluxio_dlg_help
from dialogs.fluxio_dlg_license import fluxio_dlg_license, fluxio_license_refresh, fluxio_license_remove_ask
from dialogs.fluxio_dlg_updates import fluxio_check_updates
from fluxio_config import FLUXIO_BUY_URL, FLUXIO_SUPPORT_URL, FLUXIO_VERSION
from fluxio_project import fluxio_project_new
from fluxio_shared import (FluxioLogBridge, FluxioLogHandler, fluxio_inspect_tree, fluxio_load_ui, fluxio_open_url,
                           fluxio_refresh, fluxio_show_module, fx)
from fluxio_icons import fluxio_icon
from fluxio_theme import FLUXIO_ACTIVE, FLUXIO_THEME_MODES, fluxio_apply_theme
from fluxio_shared import fluxio_status as fluxio_status_msg
from modules import FLUXIO_MODULES
from modules.fluxio_mod_debug import fluxio_log_dir


# ---------------------------------------------------------------------------
# Logovanje i greške
# ---------------------------------------------------------------------------

def fluxio_setup_logging():
    fx["log_bridge"] = FluxioLogBridge()
    log = logging.getLogger("fluxio")
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s  %(levelname)-7s %(message)s", "%H:%M:%S")
    bridge = FluxioLogHandler()
    bridge.setFormatter(fmt)
    log.addHandler(bridge)
    try:
        fh = logging.handlers.RotatingFileHandler(os.path.join(fluxio_log_dir(), "fluxio.log"), maxBytes=2_000_000,
                                                  backupCount=3, encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s  %(levelname)-7s %(message)s"))
        log.addHandler(fh)
    except OSError:
        pass

    def hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        log.error("Neobrađena greška:\n%s", text)
        if fx["win"]:
            QMessageBox.critical(fx["win"], "Neočekivana greška",
                                 f"{exc_type.__name__}: {exc}\n\nDetalji su u Pomoć → Debug konzola.")
    sys.excepthook = hook


# ---------------------------------------------------------------------------
# Moduli (sadržaj prozora slaže fluxio_shell: glavni meni levo, zaglavlje, strane po kategorijama)
# ---------------------------------------------------------------------------

def fluxio_create_modules(win):
    from fluxio_shell import FluxioPane
    for mod in FLUXIO_MODULES:
        w = fluxio_load_ui("modules", f"{mod.KEY}.ui")
        w.setProperty("fxModule", True)
        w.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        fx["modules"][mod.KEY] = {"mod": mod, "w": w, "dock": FluxioPane(mod.KEY)}
    for m in fx["modules"].values():
        m["mod"].fluxio_setup(m["w"])
    for m in fx["modules"].values():                      # stabla takođe šalju izabrani čvor u „Detalji reda“
        if m["mod"].KEY != "details":
            for tree in m["w"].findChildren(QTreeWidget):
                tree.currentItemChanged.connect(lambda cur, _prev, t=tree: fluxio_inspect_tree(t, cur))


def fluxio_save_layout():
    from fluxio_shell import fluxio_save_splitters
    s, win = fx["settings"], fx["win"]
    s.setValue("geometry", win.saveGeometry())
    s.setValue("threads", fx["savebar"].spinThreads.value())
    fluxio_save_splitters()


# ---------------------------------------------------------------------------
# Tema: prema sistemu / svetla / tamna
# ---------------------------------------------------------------------------

def fluxio_set_theme(mode, save=True):
    if save:
        fx["settings"].setValue("ui/theme", mode)
    name = fluxio_apply_theme(QApplication.instance(), mode)
    fx["icons"].clear()                                       # tačkice statusa se crtaju bojama teme
    for act in fx.get("theme_actions", {}).values():
        act.setChecked(act.data() == mode)
    btn = fx.get("theme_btn")
    if btn:
        btn.setIcon(fluxio_icon("sun" if name == "dark" else "moon", "muted", size=18))
        btn.setToolTip(f"Tema: {dict(FLUXIO_THEME_MODES)[mode]} ({'tamna' if name == 'dark' else 'svetla'}) — "
                       f"klik prebacuje na {'svetlu' if name == 'dark' else 'tamnu'}. Prikaz → Tema za „Prema sistemu“.")
    if fx["win"] and fx["modules"]:
        urls = fx["modules"].get("urls")
        if urls and hasattr(urls["mod"], "fluxio_rebuild"):
            urls["mod"].fluxio_rebuild(urls["w"])
        fx["dirty"].update(k for k, m in fx["modules"].items() if hasattr(m["mod"], "fluxio_render"))
        fluxio_refresh()
    for hook in fx.get("theme_hooks", []):                     # ikonice bočnog menija i zaglavlja (boje teme)
        hook()


def fluxio_details_ui(win):
    act = QAction("Prikaži „Detalji reda“ ispod tabela", win.menuView)
    win.menuView.insertAction(win.menuView.actions()[2], act)
    act.setCheckable(True)
    act.setChecked(fx["settings"].value("details/follow", True, bool))
    act.setToolTip("Ceo sadržaj izabranog reda ispod tabela; kod strana bez tabela (Kontrolna tabla, Izveštaji) se ne prikazuje")

    def toggled(on):
        from fluxio_shell import fluxio_workspace
        fx["settings"].setValue("details/follow", on)
        fluxio_workspace(fx.get("workspace", "dashboard"), save=False)
    act.toggled.connect(toggled)


def fluxio_on_system_theme(*_):
    if FLUXIO_ACTIVE["mode"] == "system":
        fluxio_set_theme("system", save=False)


def fluxio_theme_ui(win):
    """Prikaz → Tema (3 opcije) + dugme ☀/☾ u zaglavlju (brzo prebacivanje svetla ↔ tamna)."""
    menu = QMenu("Tema", win.menuView)
    win.menuView.insertMenu(win.menuView.actions()[1], menu)       # odmah ispod „Moduli“
    group = QActionGroup(win)
    fx["theme_actions"] = {}
    for mode, label in FLUXIO_THEME_MODES:
        act = menu.addAction(label)
        act.setCheckable(True)
        act.setData(mode)
        group.addAction(act)
        act.triggered.connect(lambda _, m=mode: fluxio_set_theme(m))
        fx["theme_actions"][mode] = act
    btn = QToolButton()                                          # zaglavlje ga postavlja na mesto (fluxio_shell)
    btn.setObjectName("btnTheme")
    btn.setProperty("fxIcon", True)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.clicked.connect(lambda: fluxio_set_theme("light" if FLUXIO_ACTIVE["name"] == "dark" else "dark"))
    fx["theme_btn"] = btn
    try:
        QGuiApplication.styleHints().colorSchemeChanged.connect(fluxio_on_system_theme)
    except AttributeError:
        pass
    fluxio_set_theme(FLUXIO_ACTIVE["mode"], save=False)


# ---------------------------------------------------------------------------
# Meniji
# ---------------------------------------------------------------------------

def fluxio_connect_menus(win):
    from modules.fluxio_mod_charts import fluxio_save_png
    from modules.fluxio_mod_report import FLUXIO_TYPES as FLUXIO_REPORT_TYPES
    from modules.fluxio_mod_report import fluxio_export_issues, fluxio_open_type, fluxio_save_html, fluxio_save_pdf
    from modules.fluxio_mod_summary import fluxio_run_js
    from modules.fluxio_mod_monitor import fluxio_toggle
    from modules.fluxio_mod_input import fluxio_load_file
    rep = lambda: fx["modules"]["report"]["w"]
    charts = lambda: fx["modules"]["charts"]["w"]

    def open_report(kind="full"):
        fluxio_show_module("report")
        fluxio_open_type(rep(), kind)

    def open_js():
        fluxio_show_module("summary")
        sw = fx["modules"]["summary"]["w"]
        sw.tabsSummary.setCurrentIndex(sw.tabsSummary.count() - 1)
        fluxio_run_js(sw)

    def open_tab(key, idx):
        fluxio_show_module(key)
        charts().tabsCharts.setCurrentIndex(idx)

    def full_screen(on):
        win.showFullScreen() if on else win.showNormal()

    a = win
    # Fajl
    a.actNew.triggered.connect(ctrl.fluxio_new_project)
    a.actHome.triggered.connect(lambda: fluxio_show_module("home"))

    def project_settings():
        from dialogs.fluxio_dlg_project import fluxio_dlg_project
        if fluxio_dlg_project(win):
            ctrl.fluxio_apply_project_ui()
            ctrl.fluxio_title()
            fluxio_refresh()
            fluxio_status_msg("Podešavanja projekta sačuvana — ocena i izveštaji su preračunati. Obim i pragovi važe od sledeće analize.")
    a.actProjectSettings.triggered.connect(project_settings)
    a.actOpenUrls.triggered.connect(lambda: fluxio_load_file(fx["modules"]["input"]["w"]))
    a.actSitemap.triggered.connect(lambda: fx["modules"]["sitemap"]["mod"].fluxio_focus(fx["modules"]["sitemap"]["w"]))
    a.actOpenProject.triggered.connect(lambda: ctrl.fluxio_open_project())
    a.actSaveProject.triggered.connect(lambda: ctrl.fluxio_save_project())
    a.actSaveProjectAs.triggered.connect(lambda: ctrl.fluxio_save_project(True))
    a.actExportExcel.triggered.connect(ctrl.fluxio_export_excel_all)
    from fluxio_startbar import fluxio_open_wizard
    a.actStart.triggered.connect(lambda: fluxio_open_wizard())      # F5 / meni: prozor „Nova analiza sajta“
    a.actStop.triggered.connect(ctrl.fluxio_stop)
    a.actExit.triggered.connect(win.close)
    # Prikaz
    a.actFullScreen.toggled.connect(full_screen)
    # Izveštaji
    a.actReport.triggered.connect(lambda: open_report("full"))
    a.actReportCustom.triggered.connect(lambda: open_report("custom"))
    a.actOffer.triggered.connect(lambda: open_report("offer"))
    a.actQualityReport.triggered.connect(lambda: open_report("quality"))
    a.actQuality.triggered.connect(lambda: fluxio_show_module("quality"))
    a.actSummary.triggered.connect(lambda: fluxio_show_module("summary"))
    a.actMonitor.triggered.connect(lambda: fluxio_show_module("monitor"))
    a.actJsRender.triggered.connect(open_js)
    a.actReportHtml.triggered.connect(lambda: (fluxio_show_module("report"), fluxio_save_html(rep())))
    a.actReportPdf.triggered.connect(lambda: (fluxio_show_module("report"), fluxio_save_pdf(rep())))
    a.actIssuesExcel.triggered.connect(fluxio_export_issues)
    # Vizualizacije
    a.actCharts.triggered.connect(lambda: open_tab("charts", 0))
    a.actUrlTree.triggered.connect(lambda: open_tab("charts", 1))
    a.actChartsSave.triggered.connect(lambda: fluxio_save_png(charts()))
    # Licenca
    a.actLicense.triggered.connect(lambda: fluxio_dlg_license(win))
    a.actLicenseBuy.triggered.connect(lambda: fluxio_open_url(FLUXIO_BUY_URL))
    a.actLicenseRemove.triggered.connect(fluxio_license_remove_ask)
    # Pomoć
    a.actGuide.triggered.connect(lambda: fluxio_dlg_help("start", win))
    a.actFaq.triggered.connect(lambda: fluxio_dlg_help("faq", win))
    a.actSupport.triggered.connect(lambda: fluxio_open_url(FLUXIO_SUPPORT_URL))
    a.actFeedback.triggered.connect(lambda: fluxio_dlg_feedback(win))
    a.actUpdates.triggered.connect(lambda: fluxio_check_updates(False))
    a.actDebug.triggered.connect(lambda: fluxio_show_module("debug"))
    a.actAbout.triggered.connect(lambda: fluxio_dlg_about(win))
    # Header i donja traka
    fx["header"].btnHeaderReport.clicked.connect(lambda: open_report(FLUXIO_REPORT_TYPES[rep().cmbReportType.currentIndex()]))
    fx["header"].btnHeaderExport.clicked.connect(ctrl.fluxio_export_excel_all)
    fx["header"].lblLicense.mousePressEvent = lambda e: fluxio_dlg_license(win)
    fx["savebar"].btnAnalyze.clicked.connect(ctrl.fluxio_start)
    fx["savebar"].btnStop.clicked.connect(ctrl.fluxio_stop)


# ---------------------------------------------------------------------------
# Pokretanje
# ---------------------------------------------------------------------------

def fluxio_build_window():
    win = fluxio_load_ui("fluxio_main.ui")
    fx["win"] = win

    ctrl.fluxio_set_project(fluxio_project_new())
    fx["header"] = fluxio_load_ui("fluxio_header.ui")
    fx["header"].fxVersion.setText(f"v{FLUXIO_VERSION}")
    fx["savebar"] = fx["header"]          # akciona traka (status, napredak, niti, start/stop) je u zaglavlju
    fx["savebar"].spinThreads.setValue(int(fx["settings"].value("threads", 4)))
    fx["savebar"].btnStop.setEnabled(False)
    win.actStop.setEnabled(False)

    from fluxio_shell import fluxio_shell_build, fluxio_shell_setup
    fluxio_create_modules(win)
    fluxio_shell_build(win)                               # [glavni meni | zaglavlje + sadržaj]
    s = fx["settings"]
    if s.value("geometry") is not None:
        win.restoreGeometry(s.value("geometry"))
    else:
        win.resize(1440, 900)
    fluxio_connect_menus(win)
    fluxio_theme_ui(win)
    fluxio_details_ui(win)
    fluxio_shell_setup(win)                               # zaglavlje, ikonice; otvara se Kontrolna tabla
    fluxio_license_refresh()
    ctrl.fluxio_title()
    return win


def fluxio_main():
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)   # potrebno za QtWebEngine (JS konzola)
    try:
        import PyQt6.QtWebEngineCore  # noqa: F401  — mora pre QApplication
    except ImportError:
        pass
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("TechnicalSEOChecker")
    app.setOrganizationName("fluxIO systems")
    fx["settings"] = QSettings("fluxIO systems", "TechnicalSEOChecker")
    fluxio_apply_theme(app, fx["settings"].value("ui/theme", "system", str))
    fluxio_setup_logging()
    fx["timer"] = QTimer(singleShot=True)
    fx["timer"].timeout.connect(fluxio_refresh)
    from dialogs.fluxio_dlg_account import fluxio_account_startup
    if not fluxio_account_startup():                     # nalog: prvi nalog / zapamćena prijava / prijava
        sys.exit(0)

    win = fluxio_build_window()
    app.aboutToQuit.connect(fluxio_save_layout)
    win.show()
    fluxio_refresh()
    logging.getLogger("fluxio").info("fluxIO Technical SEO Checker %s pokrenut", FLUXIO_VERSION)
    if len(sys.argv) > 1 and sys.argv[1].endswith(".fxseo"):
        ctrl.fluxio_open_project(sys.argv[1])
    if fx["settings"].value("updates/auto", True, bool):
        QTimer.singleShot(4000, lambda: fluxio_check_updates(True))
    sys.exit(app.exec())


if __name__ == "__main__":
    fluxio_main()
