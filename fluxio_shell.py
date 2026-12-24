"""
fluxIO systems — okvir aplikacije: jednostavan, fiksan raspored kao web kontrolna tabla.

  ┌──────────────┬──────────────────────────────────────────────────────────────┐
  │ LOGO         │ ZAGLAVLJE: ☰ · pretraga · akciona traka · Dokumentacija ·      │
  │              │            Zajednica · obaveštenja · tema · nalog              │
  │ GLAVNI MENI  ├──────────────────────────────────────────────────────────────┤
  │ (uvek tu)    │ [Sajt …] [▶ Pokreni analizu]            [URL liste ▾]         │
  │ Kontrolna    │ [URL-ovi za analizu]  [Obrađene stranice]   (sklopivo)         │
  │  tabla       ├───────────────────────────────────────────┬──────────────────┤
  │ kategorije…  │ jezičci modula (prvi: Svi nalazi)           │ NALAZI po        │
  │              │ ───────────────────────────────             │ kategorijama +   │
  │              │ Detalji reda / analiza stranice             │ objašnjenje      │
  │ Novi projekat│                                                               │
  │ Podrška…     │                                                               │
  │ Nadogradnja  │                                                               │
  └──────────────┴──────────────────────────────────────────────────────────────┘

Nema pokretnih/plutajućih panela: meni levo je stalni deo prozora i odatle se upravlja celom aplikacijom.
Kategorije (FLUXIO_WORKSPACES) određuju koji moduli se prikazuju kao jezičci. Meni ☰ sadrži sve dosadašnje
menije (Fajl, Prikaz, Izveštaji…); sve prečice na tastaturi rade.
"""
import time

from PyQt6.QtCore import QEvent, QObject, QSize, QStringListModel, Qt, QTimer
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QButtonGroup, QComboBox, QCompleter, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton,
                             QScrollArea, QSizePolicy, QSplitter, QStackedWidget, QTabWidget, QToolButton, QVBoxLayout,
                             QWidget)

from fluxio_config import FLUXIO_BUY_URL, FLUXIO_COMPANY_INFO, FLUXIO_SUPPORT_URL, FLUXIO_VERSION, FLUXIO_WEBSITE
from fluxio_icons import fluxio_avatar, fluxio_icon
from fluxio_shared import fluxio_activity_list, fluxio_activity_unread, fluxio_license, fluxio_open_url, fx

# (ključ, naziv u meniju, ikonica, moduli, modul koji se otvara)
FLUXIO_WORKSPACES = [
    ("dashboard", "Kontrolna tabla", "dashboard", ["home"], "home"),
    ("analysis", "Analiza sajta", "activity",
     ["findings", "keywords", "meta", "structure", "all_meta", "headings", "paragraphs", "links", "images", "assets",
      "sitemap", "robots", "schema", "findpanel"], "findings"),
    ("issues", "Ocena i problemi", "gauge", ["overview", "summary"], "overview"),
    ("quality", "Kvalitet izrade", "shield", ["quality", "design"], "quality"),
    ("speed", "Brzina i monitoring", "zap", ["pagespeed", "vitals", "monitor"], "pagespeed"),
    ("visual", "Vizualizacije", "chart", ["charts"], "charts"),
    ("reports", "Izveštaji i ponude", "file", ["report"], "report"),
]
FLUXIO_WS = {k: {"title": t, "icon": i, "modules": m, "raise": r} for k, t, i, m, r in FLUXIO_WORKSPACES}
FLUXIO_SIDE_MODULES = ("input", "urls", "findpanel")   # nisu jezičci: Ulaz/URL-ovi su u traci za početak, panel nalaza desno
FLUXIO_START_WS = {"analysis", "issues", "quality", "speed", "visual"}    # strane sa trakom „Pokreni analizu“
FLUXIO_PANEL_WS = {"analysis"}                                           # strane sa panelom nalaza desno
SIDE_W, SIDE_W_MIN = 248, 76


# ---------------------------------------------------------------------------
# „Pane“ — zamena za nekadašnji dock: isti interfejs koji koristi ostatak koda
# ---------------------------------------------------------------------------

class FluxioPane:
    def __init__(self, key):
        self.key = key

    def isVisible(self):
        return fx["modules"][self.key]["w"].isVisible()

    def show(self):
        fluxio_open_module(self.key)

    raise_ = show

    def hide(self):
        if self.key == "details":
            fx["modules"]["details"]["w"].hide()

    def setVisible(self, visible):
        self.show() if visible else self.hide()

    def isFloating(self):
        return False


class FluxioShowFilter(QObject):
    """Kad modul postane vidljiv (izbor u meniju, jezičak): iscrtaj ga ako ima novih podataka i podesi Detalje reda."""

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.Show:
            key = obj.property("fxKey")
            if key:
                from fluxio_shared import fluxio_on_dock_visible
                fluxio_on_dock_visible(key, True)
                fluxio_details_follow(key)
        return False


# ---------------------------------------------------------------------------
# Sadržaj: strane po kategorijama
# ---------------------------------------------------------------------------

def fluxio_content(win):
    mods = fx["modules"]
    flt = FluxioShowFilter(win)
    fx["show_filter"] = flt
    for key, m in mods.items():
        m["w"].setProperty("fxKey", key)
        m["w"].installEventFilter(flt)
        m["dock"] = FluxioPane(key)
        fluxio_compact(m["w"])

    from fluxio_startbar import fluxio_startbar
    start = fluxio_startbar(win)
    stack = QStackedWidget()
    stack.setObjectName("fxPages")
    pages = {}
    used = set(FLUXIO_SIDE_MODULES) | {"details", "debug"}
    for key, title, _, mlist, _ in FLUXIO_WORKSPACES:
        own = [k for k in mlist if k not in used and k in mods]
        if key == "dashboard":
            page = mods["home"]["w"]
        else:
            page = QTabWidget()
            page.setObjectName("fxPageTabs")
            page.setDocumentMode(True)
            page.tabBar().setElideMode(Qt.TextElideMode.ElideNone)
            page.tabBar().setUsesScrollButtons(True)
            for k in own:
                page.addTab(mods[k]["w"], mods[k]["mod"].TITLE)
            page.tabBar().setVisible(len(own) > 1)
        used |= set(own)
        stack.addWidget(page)
        pages[key] = page
    for k, m in mods.items():                              # moduli koji nisu ni u jednoj kategoriji → Vizualizacije
        if k not in used:
            pages["visual"].addTab(m["w"], m["mod"].TITLE)
            pages["visual"].tabBar().setVisible(True)
    right = QSplitter(Qt.Orientation.Vertical)
    right.setObjectName("fxRightSplit")
    right.addWidget(stack)
    right.addWidget(mods["details"]["w"])
    right.setStretchFactor(0, 1)
    right.setStretchFactor(1, 0)
    content = QSplitter(Qt.Orientation.Horizontal)
    content.setObjectName("fxContentSplit")
    content.setChildrenCollapsible(False)
    content.addWidget(right)
    content.addWidget(mods["findpanel"]["w"])
    content.setStretchFactor(0, 1)
    content.setStretchFactor(1, 0)
    root = QWidget()
    root.setObjectName("fxContentRoot")
    rv = QVBoxLayout(root)
    rv.setContentsMargins(0, 0, 0, 0)
    rv.setSpacing(0)
    rv.addWidget(start)
    # panel „Analiza + skenirane stranice“ iznad sadržaja — visina se menja prevlačenjem, skuplja se dugmetom
    top = QSplitter(Qt.Orientation.Vertical)
    top.setObjectName("fxTopSplit")
    top.addWidget(fx["startbar"]["panel"])
    top.addWidget(content)
    top.setCollapsible(0, False)
    top.setCollapsible(1, False)
    top.setStretchFactor(0, 0)
    top.setStretchFactor(1, 1)
    rv.addWidget(top, 1)

    # Debug konzola — poseban prozor (Pomoć → Debug konzola, „Prikaži log“)
    dbg = QDialog(win)
    dbg.setWindowTitle("Debug konzola")
    dl = QVBoxLayout(dbg)
    dl.setContentsMargins(0, 0, 0, 0)
    dl.addWidget(mods["debug"]["w"])
    dbg.resize(980, 520)
    fx["layout"] = {"start": start, "right": right, "content": content, "stack": stack, "pages": pages, "debug": dbg, "top": top}
    s = fx["settings"]
    for name, sp, default in (("main", content, [1060, 340]), ("right", right, [760, 150]), ("top", top, [230, 700])):
        st = s.value(f"ui/split2_{name}")
        if st is None or not sp.restoreState(st):
            sp.setSizes(default)
    return root


def fluxio_compact(w):
    """Da prozor stane i na manji ekran (1366 px): opisi i polja u trakama modula se skraćuju umesto da šire prozor."""
    for lbl in w.findChildren(QLabel):
        par = lbl.parentWidget()
        if lbl.property("fxRole") in ("muted", "statDesc", "cardTitle") and par is not None and par.property("fxRole") in ("modbar", "panel", "panel2"):
            lbl.setSizePolicy(QSizePolicy.Policy.Ignored, lbl.sizePolicy().verticalPolicy())
            lbl.setMinimumWidth(40)
    for cb in w.findChildren(QComboBox):
        par = cb.parentWidget()
        if par is not None and par.property("fxRole") == "modbar":
            cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(5)
    for ed in w.findChildren(QLineEdit):
        if ed.objectName().startswith("txtFilter") and ed.minimumWidth() > 140:
            ed.setMinimumWidth(140)


def fluxio_save_splitters():
    lay = fx.get("layout")
    if lay:
        for name, key in (("main", "content"), ("right", "right"), ("top", "top")):
            fx["settings"].setValue(f"ui/split2_{name}", lay[key].saveState())


def fluxio_workspace(key, raise_key=None, save=True):
    ws = FLUXIO_WS.get(key) or FLUXIO_WS["dashboard"]
    lay = fx["layout"]
    fx["workspace"] = key
    page = lay["pages"][key]
    mods = fx["modules"]
    lay["start"].setVisible(key in FLUXIO_START_WS)
    mods["findpanel"]["w"].setVisible(key in FLUXIO_PANEL_WS)
    lay["stack"].setCurrentWidget(page)
    from fluxio_startbar import fluxio_startbar_sync
    fluxio_startbar_sync()
    target = raise_key if raise_key in ws["modules"] else ws["raise"]
    if isinstance(page, QTabWidget) and target in mods and page.indexOf(mods[target]["w"]) >= 0:
        page.setCurrentWidget(mods[target]["w"])
    cur = page.currentWidget() if isinstance(page, QTabWidget) else page
    if cur is not None and cur.property("fxKey"):
        fluxio_details_follow(cur.property("fxKey"))
    for k, btn in fx.get("nav_buttons", {}).items():
        btn.setChecked(k == key)
    if save:
        fx["settings"].setValue("ui/workspace", key)


def fluxio_open_module(key):
    """Prikaži modul: prebaci na kategoriju koja ga sadrži (prvo aktivnu) i izaberi njegov jezičak."""
    if key == "debug":
        d = fx["layout"]["debug"]
        d.show()
        d.raise_()
        return
    if key == "details":
        fx["modules"]["details"]["w"].show()
        return
    if key in ("input", "urls"):                         # liste su u traci za početak analize
        if fx.get("workspace") not in FLUXIO_START_WS:
            fluxio_workspace("analysis")
        fx["startbar"]["lists_btn"].setChecked(True)
        return
    cur = fx.get("workspace", "dashboard")
    if key in FLUXIO_WS[cur]["modules"]:
        fluxio_workspace(cur, key)
        return
    for k, _, _, mods, _ in FLUXIO_WORKSPACES:
        if key in mods:
            fluxio_workspace(k, key)
            return
    for k, page in fx["layout"]["pages"].items():
        if isinstance(page, QTabWidget) and page.indexOf(fx["modules"][key]["w"]) >= 0:
            fluxio_workspace(k)
            page.setCurrentWidget(fx["modules"][key]["w"])
            return


def fluxio_details_follow(key):
    """Detalji reda se vide samo uz module sa tabelama (Prikaz → „Prikaži Detalji reda“ ih potpuno isključuje)."""
    from fluxio_shared import fluxio_details_sync
    m = fx["modules"].get(key)
    if not m or key in ("details", "debug") or key in FLUXIO_SIDE_MODULES or not fx.get("layout"):
        return
    det = fx["modules"]["details"]["w"]
    want = getattr(m["mod"], "DETAILS", True) and fx["settings"].value("details/follow", True, bool)
    det.setVisible(want)
    if want:
        QTimer.singleShot(0, lambda: fluxio_details_sync(key))


# ---------------------------------------------------------------------------
# Glavni meni (levo)
# ---------------------------------------------------------------------------

def fluxio_nav_button(text, icon, checkable=True):
    b = QPushButton(text)
    b.setProperty("fxNav", True)
    b.setProperty("fxLabel", text)
    b.setProperty("fxIconName", icon)
    b.setCheckable(checkable)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setIconSize(QSize(18, 18))
    b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    return b


def fluxio_sidebar(win):
    import fluxio_crawl_ctrl as ctrl
    side = QFrame()
    side.setObjectName("fxSidebar")
    side.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
    outer = QVBoxLayout(side)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)

    # --- logo (kao na slici: gore levo, iznad menija)
    brand = QWidget()
    brand.setObjectName("fxSideBrand")
    bl = QHBoxLayout(brand)
    bl.setContentsMargins(16, 14, 10, 14)
    bl.setSpacing(10)
    logo = QLabel()
    logo.setObjectName("fxSideLogo")
    logo.setFixedSize(38, 38)
    logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
    names = QWidget()
    nl = QVBoxLayout(names)
    nl.setContentsMargins(0, 0, 0, 0)
    nl.setSpacing(0)
    n1 = QLabel(FLUXIO_COMPANY_INFO["name"])
    n1.setObjectName("fxSideName")
    n2 = QLabel(f"SEO CHECKER · v{FLUXIO_VERSION}")
    n2.setObjectName("fxSideSub")
    nl.addWidget(n1)
    nl.addWidget(n2)
    btn_collapse = QToolButton()
    btn_collapse.setObjectName("btnSideCollapse")
    btn_collapse.setProperty("fxIcon", True)
    btn_collapse.setCursor(Qt.CursorShape.PointingHandCursor)
    btn_collapse.setToolTip("Skupi / proširi meni")
    bl.addWidget(logo)
    bl.addWidget(names, 1)
    bl.addWidget(btn_collapse)
    outer.addWidget(brand)

    scroll = QScrollArea()
    scroll.setObjectName("fxSideScroll")
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    host = QWidget()
    host.setObjectName("fxSideHost")
    lay = QVBoxLayout(host)
    lay.setContentsMargins(12, 6, 12, 14)
    lay.setSpacing(4)

    group = QButtonGroup(side)
    group.setExclusive(True)
    fx["nav_buttons"] = {}
    sections = []
    for i, (key, title, icon, _, _) in enumerate(FLUXIO_WORKSPACES):
        b = fluxio_nav_button(title, icon)
        b.clicked.connect(lambda _, k=key: fluxio_workspace(k))
        group.addButton(b)
        lay.addWidget(b)
        fx["nav_buttons"][key] = b
        if i == 0:
            lay.addSpacing(8)
            sec = QLabel("PROJEKAT")
            sec.setProperty("fxRole", "navSection")
            lay.addWidget(sec)
            sections.append(sec)

    lay.addSpacing(16)
    btn_new = QPushButton("Novi projekat")
    btn_new.setObjectName("btnSideNew")
    btn_new.setProperty("fxLabel", "Novi projekat")
    btn_new.setCursor(Qt.CursorShape.PointingHandCursor)
    btn_new.setIconSize(QSize(18, 18))
    btn_new.setToolTip("Novi projekat: sajt, obim analize i pravila — pa pokrenite analizu")
    btn_new.clicked.connect(lambda: (fluxio_workspace("analysis"), ctrl.fluxio_new_project()))
    lay.addWidget(btn_new)
    lay.addSpacing(12)
    plain = []
    for title, icon, slot in (("Podešavanja projekta", "server", lambda: win.actProjectSettings.trigger()),
                              ("Podrška", "help", lambda: fluxio_open_url(FLUXIO_SUPPORT_URL)),
                              ("Nalog i licenca", "user", lambda: win.actLicense.trigger())):
        b = fluxio_nav_button(title, icon, checkable=False)
        b.setProperty("fxNavPlain", True)
        b.clicked.connect(slot)
        lay.addWidget(b)
        plain.append(b)
    lay.addStretch(1)

    # --- nadogradnja (dno)
    card = QFrame()
    card.setObjectName("fxUpgrade")
    cl = QVBoxLayout(card)
    cl.setContentsMargins(16, 18, 16, 16)
    cl.setSpacing(6)
    crown = QLabel()
    crown.setObjectName("fxUpgradeCrown")
    crown.setFixedSize(40, 40)
    crown.setAlignment(Qt.AlignmentFlag.AlignCenter)
    t = QLabel("Nadogradite na Pro")
    t.setObjectName("fxUpgradeTitle")
    d = QLabel("Ponude za klijente, izveštaji bez potpisa, do 10.000 URL-ova i šabloni projekata.")
    d.setWordWrap(True)
    d.setObjectName("fxUpgradeText")
    bu = QPushButton("Nadogradi")
    bu.setCursor(Qt.CursorShape.PointingHandCursor)
    bu.clicked.connect(lambda: fluxio_open_url(FLUXIO_BUY_URL))
    cl.addWidget(crown, 0, Qt.AlignmentFlag.AlignHCenter)
    cl.addWidget(t, 0, Qt.AlignmentFlag.AlignHCenter)
    cl.addWidget(d)
    cl.addWidget(bu)
    lay.addWidget(card)
    mini = QToolButton()
    mini.setObjectName("btnSideUpgradeMini")
    mini.setToolTip("Nadogradite na Pro")
    mini.setCursor(Qt.CursorShape.PointingHandCursor)
    mini.clicked.connect(lambda: fluxio_open_url(FLUXIO_BUY_URL))
    lay.addWidget(mini, 0, Qt.AlignmentFlag.AlignHCenter)

    scroll.setWidget(host)
    outer.addWidget(scroll, 1)
    fx["side"] = {"frame": side, "collapse": btn_collapse, "sections": sections, "new": btn_new, "plain": plain,
                  "upgrade": card, "mini": mini, "crown": crown, "logo": logo, "names": names}
    btn_collapse.clicked.connect(lambda: fluxio_side_collapse(not fx["settings"].value("ui/sidebar_collapsed", False, bool)))
    return side


def fluxio_side_collapse(collapsed, save=True):
    s = fx["side"]
    s["frame"].setFixedWidth(SIDE_W_MIN if collapsed else SIDE_W)
    s["names"].setVisible(not collapsed)
    for b in list(fx["nav_buttons"].values()) + s["plain"] + [s["new"]]:
        label = b.property("fxLabel")
        b.setText("" if collapsed else label)
        b.setToolTip(label if collapsed else "")
        b.setProperty("fxCollapsed", collapsed)
        b.style().unpolish(b)
        b.style().polish(b)
    for sec in s["sections"]:
        sec.setVisible(not collapsed)
    tier = fluxio_license()["tier"]
    s["upgrade"].setVisible(not collapsed and tier in ("free", "trial"))
    s["mini"].setVisible(collapsed and tier in ("free", "trial"))
    s["collapse"].setIcon(fluxio_icon("expand" if collapsed else "collapse", "muted", size=16))
    if save:
        fx["settings"].setValue("ui/sidebar_collapsed", collapsed)


# ---------------------------------------------------------------------------
# Zaglavlje
# ---------------------------------------------------------------------------

def fluxio_icon_button(name, tip, slot=None):
    b = QToolButton()
    b.setProperty("fxIcon", True)
    b.setProperty("fxIconName", name)
    b.setToolTip(tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setIconSize(QSize(18, 18))
    if slot:
        b.clicked.connect(slot)
    return b


def fluxio_link_button(text, slot, tip=""):
    b = QPushButton(text)
    b.setProperty("fxVariant", "link")
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setToolTip(tip)
    b.clicked.connect(slot)
    return b


def fluxio_all_actions(menu, prefix=""):
    out = []
    for a in menu.actions():
        if a.isSeparator() or not a.isVisible():
            continue
        if a.menu():
            out += fluxio_all_actions(a.menu(), (prefix + " › " if prefix else "") + a.text().replace("&", ""))
        elif a.text():
            out.append(((prefix + " › " if prefix else "") + a.text().replace("&", "").rstrip("…"), a))
    return out


def fluxio_header(win):
    h = fx["header"]
    lay = h.layout()
    lay.setSpacing(8)
    lay.setContentsMargins(14, 8, 16, 8)
    h.lblStatus.setSizePolicy(QSizePolicy.Policy.Ignored, h.lblStatus.sizePolicy().verticalPolicy())
    h.lblStatus.setMinimumWidth(60)
    h.lblStatus.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    h.progressBar.setMinimumWidth(50)
    h.lblThreads.setVisible(False)                          # broj niti je u traci „Pokreni analizu“ (fluxio_startbar)
    h.btnAnalyze.setVisible(False)                          # pokretanje je dole, u traci; gore ostaje napredak i „Zaustavi“
    for wdg in (h.fxLogo, h.fxBrandName, h.fxBrandSep, h.fxProductName, h.fxVersion, h.lblLicense,
                h.btnHeaderReport, h.btnHeaderExport):
        wdg.setVisible(False)                               # logo je sada u glavnom meniju levo
    # ☰ — svi dosadašnji meniji (traka sa menijima je sakrivena; prečice rade jer su akcije dodate prozoru)
    app_menu = QMenu(win)
    for a in win.menuBar().actions():
        if a.menu():
            app_menu.addMenu(a.menu())
    for _, act in fluxio_all_actions(win.menuBar()):
        win.addAction(act)
    win.menuBar().setVisible(False)
    btn_menu = fluxio_icon_button("menu", "Svi meniji: Fajl, Prikaz, Izveštaji, Vizualizacije, Licenca, Pomoć")
    btn_menu.setMenu(app_menu)
    btn_menu.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    lay.insertWidget(0, btn_menu)

    search = QLineEdit()
    search.setObjectName("txtCommand")
    search.setPlaceholderText("Pretraži funkcije ili upiši domen…   Ctrl+K")
    search.setClearButtonEnabled(True)
    search.setMinimumWidth(160)
    search.setMaximumWidth(360)
    fx["search_action"] = search.addAction(fluxio_icon("search", "faint", size=16), QLineEdit.ActionPosition.LeadingPosition)
    lay.insertWidget(1, search)
    lay.insertSpacing(2, 10)
    fluxio_commands(win, search)
    QShortcut(QKeySequence("Ctrl+K"), win, activated=lambda: (search.setFocus(), search.selectAll()))

    import dialogs.fluxio_dlg_help as dh
    community = FLUXIO_COMPANY_INFO.get("community_url") or FLUXIO_WEBSITE
    right = [fluxio_link_button("Dokumentacija", lambda: dh.fluxio_dlg_help("start", win), "Korisničko uputstvo i FAQ"),
             fluxio_link_button("Zajednica", lambda: fluxio_open_url(community), "Blog, saveti i zajednica korisnika")]
    bell = fluxio_icon_button("bell", "Obaveštenja")
    bell_menu = QMenu(win)
    bell_menu.aboutToShow.connect(lambda: fluxio_bell_menu(bell_menu))
    bell.setMenu(bell_menu)
    bell.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    account = QToolButton()
    account.setObjectName("btnAccount")
    account.setCursor(Qt.CursorShape.PointingHandCursor)
    account.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    account.setIconSize(QSize(34, 34))
    account.setLayoutDirection(Qt.LayoutDirection.RightToLeft)       # tekst levo, avatar desno (kao na slici)
    import dialogs.fluxio_dlg_account as da
    acc_menu = QMenu(win)
    acc_items = {"my": acc_menu.addAction("Moj nalog…", lambda: da.fluxio_dlg_my_account(win)),
                 "manage": acc_menu.addAction("Upravljanje nalozima…", lambda: da.fluxio_dlg_accounts(win)),
                 "keygen": acc_menu.addAction("Generator licenci…", lambda: da.fluxio_dlg_keygen(win))}
    acc_menu.addSeparator()
    for act in (win.actLicense, win.actLicenseBuy, None, win.actProjectSettings, win.actUpdates, None, win.actAbout,
                win.actDebug, None):
        acc_menu.addSeparator() if act is None else acc_menu.addAction(act)
    acc_items["logout"] = acc_menu.addAction("Odjavi se", da.fluxio_logout)
    acc_menu.addAction(win.actExit)

    def acc_visibility():
        import fluxio_accounts as fa
        a = fx.get("account")
        acc_items["my"].setVisible(bool(a))
        acc_items["logout"].setVisible(bool(a))
        acc_items["manage"].setVisible(fa.fluxio_can(a, "manage_accounts"))
        acc_items["keygen"].setVisible(fa.fluxio_can(a, "keygen"))
    acc_menu.aboutToShow.connect(acc_visibility)
    account.setMenu(acc_menu)
    account.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    sep = QFrame()
    sep.setObjectName("fxHeaderSep")
    sep.setFixedSize(1, 28)
    for wdg in right + [bell, fx["theme_btn"], sep, account]:
        lay.addWidget(wdg)
    fx["shell"] = {"menu": btn_menu, "bell": bell, "account": account, "search": search}


def fluxio_commands(win, search):
    """Pretraga: akcije iz svih menija, kategorije i moduli. Ako ništa ne odgovara, a upisan je domen → brza analiza."""
    cmds = {}
    for title, act in fluxio_all_actions(win.menuBar()):
        cmds[title] = act.trigger
    for key, title, *_ in FLUXIO_WORKSPACES:
        cmds[f"Meni › {title}"] = lambda k=key: fluxio_workspace(k)
    for key, m in fx["modules"].items():
        cmds[f"Modul › {m['mod'].TITLE}"] = lambda k=key: fluxio_open_module(k)
    model = QStringListModel(sorted(cmds), search)
    comp = QCompleter(model, search)
    comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    comp.setFilterMode(Qt.MatchFlag.MatchContains)
    comp.setMaxVisibleItems(12)
    comp.popup().setObjectName("fxCommandPopup")
    search.setCompleter(comp)

    def run(text):
        text = text.strip()
        if not text:
            return
        fn = cmds.get(text) or next((f for t, f in cmds.items() if text.lower() in t.lower()), None)
        if fn is None and "." in text and " " not in text:
            home = fx["modules"]["home"]
            home["w"].txtQuickDomain.setText(text)
            fluxio_workspace("dashboard")
            home["mod"].fluxio_quick(home["w"])
        elif fn:
            fn()
        QTimer.singleShot(0, search.clear)

    comp.activated.connect(run)
    search.returnPressed.connect(lambda: run(search.text()) if not comp.popup().isVisible() else None)


def fluxio_ago(ts):
    d = time.time() - ts
    return ("upravo" if d < 60 else f"pre {int(d // 60)} min" if d < 3600 else f"pre {int(d // 3600)} h" if d < 86400
            else time.strftime("%d.%m.", time.localtime(ts)))


def fluxio_bell_menu(menu):
    menu.clear()
    items = fluxio_activity_list()[:8]
    if not items:
        a = menu.addAction("Nema obaveštenja")
        a.setEnabled(False)
    seen = float(fx["settings"].value("activity/seen", 0) or 0)
    kinds = {"done": ("check", "success"), "warn": ("alert", "warning"), "error": ("alert", "error"), "info": ("sparkles", "accent")}
    for it in items:
        icon, color = kinds.get(it.get("kind"), kinds["info"])
        a = menu.addAction(fluxio_icon(icon, color, size=16),
                           f"{'● ' if it['t'] > seen else ''}{it['title']}  ·  {fluxio_ago(it['t'])}"
                           + (f"\n{it['text'][:90]}" if it.get("text") else ""))
        a.triggered.connect(lambda: fluxio_workspace("dashboard"))
    menu.addSeparator()
    menu.addAction("Otvori kontrolnu tablu", lambda: fluxio_workspace("dashboard"))
    fx["settings"].setValue("activity/seen", time.time())
    QTimer.singleShot(0, fluxio_shell_icons)


def fluxio_account_refresh():
    sh = fx.get("shell")
    if not sh:
        return
    import fluxio_accounts as fa
    lic = fluxio_license()
    acc = fx.get("account")
    email = (acc or {}).get("email") or lic.get("email") or ""
    name = (acc or {}).get("name") or (email.split("@")[0].replace(".", " ").replace("_", " ").title() if email
                                       else FLUXIO_COMPANY_INFO["name"])
    initials = "".join(x[0] for x in name.split()[:2]) or "FX"
    short = {"free": "Besplatna", "trial": "Pro · probni", "pro": "Pro", "agency": "Agency",
             "developer": "Developer"}.get(lic["tier"], lic["label"])
    role = fa.fluxio_effective_role(acc)
    if role == "admin":
        short += " · admin"
    sh["account"].setText(f"{name}\n{short}")
    sh["account"].setIcon(QIcon(fluxio_avatar(initials, 34)))
    sh["account"].setToolTip(f"{name} · {lic['label']}" + (f" · {email}" if email else ""))
    if fx.get("side"):
        fluxio_side_collapse(fx["settings"].value("ui/sidebar_collapsed", False, bool), save=False)


# ---------------------------------------------------------------------------
# Ikonice (boje teme) i sklapanje prozora
# ---------------------------------------------------------------------------

def fluxio_shell_icons():
    for b in fx.get("nav_buttons", {}).values():
        b.setIcon(fluxio_icon(b.property("fxIconName"), "muted", on="#ffffff"))
    s = fx.get("side")
    if s:
        for b in s["plain"]:
            b.setIcon(fluxio_icon(b.property("fxIconName"), "muted"))
        s["new"].setIcon(fluxio_icon("plus", "#ffffff"))
        s["mini"].setIcon(fluxio_icon("crown", "#ffffff", size=20))
        s["mini"].setIconSize(QSize(20, 20))
        s["crown"].setPixmap(fluxio_icon("crown", "#5b3df5", size=20).pixmap(20, 20))
        s["logo"].setPixmap(fluxio_icon("layers", "#ffffff", size=20).pixmap(20, 20))
        s["collapse"].setIcon(fluxio_icon("expand" if fx["settings"].value("ui/sidebar_collapsed", False, bool) else "collapse",
                                          "muted", size=16))
    sh = fx.get("shell")
    if sh:
        sh["menu"].setIcon(fluxio_icon("menu", "muted"))
        sh["bell"].setIcon(fluxio_icon("bell", "muted", badge=min(9, fluxio_activity_unread())))
        if fx.get("search_action"):
            fx["search_action"].setIcon(fluxio_icon("search", "faint", size=16))
    fluxio_account_refresh()


def fluxio_shell_build(win):
    """Sklapa prozor: [glavni meni | zaglavlje + sadržaj]. Poziva se posle kreiranja modula, pre menija."""
    root = QWidget()
    root.setObjectName("fxRoot")
    h = QHBoxLayout(root)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(0)
    h.addWidget(fluxio_sidebar(win))
    col = QVBoxLayout()
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(0)
    col.addWidget(fx["header"])
    col.addWidget(fluxio_content(win), 1)
    h.addLayout(col, 1)
    win.setCentralWidget(root)


def fluxio_shell_setup(win):
    """Posle menija i teme: zaglavlje, ikonice, prečice, početna strana."""
    from fluxio_shared import fluxio_refresh
    fluxio_header(win)
    for act in (win.actLockLayout, win.actResetLayout):    # nema više pokretnih panela
        act.setVisible(False)
    win.menuModules.clear()
    for key, m in fx["modules"].items():
        win.menuModules.addAction(m["mod"].TITLE, lambda k=key: fluxio_open_module(k))
    fx["open_module"] = fluxio_open_module
    fx.setdefault("theme_hooks", []).append(fluxio_shell_icons)
    fx.setdefault("activity_hooks", []).append(lambda: (fluxio_shell_icons(), fluxio_refresh(["home"])))
    fx["on_license"] = fluxio_account_refresh
    win.actHome.triggered.connect(lambda: fluxio_workspace("dashboard"))
    fluxio_shell_icons()
    fluxio_side_collapse(fx["settings"].value("ui/sidebar_collapsed", False, bool), save=False)
    fluxio_workspace("dashboard", save=False)
