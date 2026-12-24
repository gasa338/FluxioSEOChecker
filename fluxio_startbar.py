"""
fluxIO systems — traka na vrhu strana „Analiza sajta“, „Ocena“, „Kvalitet“, „Brzina“, „Vizualizacije“.

  [ Sajt: primer.rs ] [▶ Nova analiza…] [↻ Ponovi analizu] [Zaustavi]                        [Stranice (120) ▴]
  ┌ Analiza ────────────────────────────┐ ┌ Stranice (120) — klik = podaci stranice, „Sve stranice“ = ceo sajt ─┐
  │ primer.rs                           │ │ filter · lista sa statusom                                        │
  │ 120 stranica · 3 greške · 5 preusm. │ │                                                                    │
  │ Server: ● normalno (240 ms)         │ │                                                                    │
  │ Ključne reči: 4 · 2 str. bez reči   │ │                                                                    │
  │ [Nova analiza…] [Napredak]          │ │                                                                    │
  └─────────────────────────────────────┘ └────────────────────────────────────────────────────────────────────┘
  (panel se skuplja dugmetom „Stranice ▴“ ili ▴ u panelu; visina se menja prevlačenjem granice — fluxio_shell)

Izbor sajta, mapa sajta, lista URL-ova i podešavanja su u prozoru „Nova analiza sajta“ (dialogs/fluxio_dlg_start.py).
Lista URL-ova ostaje u Ulaz.txtUrls (isti podaci koje koriste analiza, projekat i Sitemap modul).
"""
import datetime

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

import fluxio_core as fc
from fluxio_shared import fluxio_color, fx


def fluxio_btn(text, variant="ghost", size="sm", tip=""):
    b = QPushButton(text)
    if variant:
        b.setProperty("fxVariant", variant)
    if size:
        b.setProperty("fxSize", size)
    b.setToolTip(tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def fluxio_open_wizard(site=None, discover=None):
    """Prozor „Nova analiza sajta“. discover=None → sam odluči (sajt upisan, a lista prazna ili za drugi sajt)."""
    from dialogs.fluxio_dlg_start import fluxio_dlg_start
    st = fx.get("startbar") or {}
    if site is None:
        site = st["site"].text().strip() if st.get("site") else ""
    if discover is None:
        inp = fx["modules"]["input"]["w"]
        cur = fc.fluxio_normalize_input(inp.txtUrls.toPlainText().splitlines())
        host = fc.fluxio_host(site if site.startswith("http") else "https://" + site) if site else ""
        discover = bool(site) and (not cur or fc.fluxio_host(cur[0]) != host)
    return fluxio_dlg_start(site, discover)


def fluxio_startbar(win):
    import fluxio_crawl_ctrl as ctrl
    inp = fx["modules"]["input"]["w"]
    urls_w = fx["modules"]["urls"]["w"]
    box = QWidget()
    box.setObjectName("fxStartBox")
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(0)

    # --- red 1
    bar = QFrame()
    bar.setObjectName("fxStartBar")
    h = QHBoxLayout(bar)
    h.setContentsMargins(14, 10, 14, 10)
    h.setSpacing(8)
    lbl = QLabel("Sajt")
    lbl.setProperty("fxRole", "fieldLabel")
    site = QLineEdit()
    site.setObjectName("txtStartSite")
    site.setPlaceholderText("primer.rs — Enter otvara „Nova analiza“ i traži stranice sajta")
    site.setClearButtonEnabled(True)
    site.setMinimumWidth(180)
    site.setMaximumWidth(460)
    btn_go = fluxio_btn("▶  Nova analiza…", "accent", None,
                        "Otvara prozor: sajt, mapa sajta (sitemap), izbor stranica i podešavanja, pa pokretanje (F5)")
    btn_go.setObjectName("btnStartGo")
    btn_again = fluxio_btn("↻ Ponovi analizu", tip="Ponovo analizira istu listu stranica, bez prozora (npr. posle ispravki na sajtu)")
    btn_stop = fluxio_btn("Zaustavi", tip="Zaustavi analizu")
    btn_lists = fluxio_btn("Stranice ▴", tip="Prikaži / sakrij panel sa skeniranim stranicama")
    btn_lists.setCheckable(True)
    for wdg, st_ in ((lbl, 0), (site, 1), (btn_go, 0), (btn_again, 0), (btn_stop, 0)):
        h.addWidget(wdg, st_)
    h.addStretch(1)
    h.addWidget(btn_lists)
    v.addWidget(bar)
    # User-Agent i niti se biraju u prozoru „Nova analiza“; kontrole ostaju (koriste ih analiza i projekat), ali sakrivene
    for hidden in (inp.cmbUserAgent, fx["savebar"].spinThreads):
        hidden.setParent(box)
        hidden.hide()
    inp.setParent(box)
    inp.hide()

    # --- panel: pregled analize (levo) + skenirane stranice (desno)
    panel = QFrame()
    panel.setObjectName("fxUrlPanel")
    ph = QHBoxLayout(panel)
    ph.setContentsMargins(14, 8, 14, 10)
    ph.setSpacing(12)
    card = QFrame()
    card.setProperty("fxDash", "list")
    card.setMinimumWidth(300)
    card.setMaximumWidth(430)
    cv = QVBoxLayout(card)
    cv.setContentsMargins(14, 10, 14, 10)
    cv.setSpacing(4)
    top = QHBoxLayout()
    t = QLabel("Analiza")
    t.setProperty("fxRole", "cardTitle")
    btn_min = fluxio_btn("Skupi ▴", size="xs", tip="Skupi panel — sadržaj ispod dobija ceo prostor (ponovo: „Stranice“ u traci)")
    top.addWidget(t, 1)
    top.addWidget(btn_min)
    cv.addLayout(top)
    summary = QLabel("")
    summary.setTextFormat(Qt.TextFormat.RichText)
    summary.setWordWrap(True)
    summary.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
    cv.addWidget(summary, 1)
    brow = QHBoxLayout()
    b_new = fluxio_btn("Nova analiza…", size="xs")
    b_edit = fluxio_btn("Uredi listu…", size="xs", tip="Isti sajt: izmeni listu stranica i podešavanja, pa pokreni")
    b_prog = fluxio_btn("Napredak", size="xs", tip="Prozor napretka: stanje servera, stranice, log")
    for b in (b_new, b_edit, b_prog):
        brow.addWidget(b)
    brow.addStretch(1)
    cv.addLayout(brow)
    ph.addWidget(card, 0)
    urls_w.setParent(panel)
    urls_w.setProperty("fxDash", "list")
    ph.addWidget(urls_w, 1)
    panel.setMinimumHeight(110)

    def toggle(on):
        panel.setVisible(on and fx.get("workspace", "analysis") in fluxio_start_ws())
        btn_lists.setText(f"Stranice ({len(fx['order'])}) " + ("▴" if on else "▾"))
        fx["settings"].setValue("ui/url_panel", on)

    def go():
        fluxio_open_wizard()

    def again():
        cur = fc.fluxio_normalize_input(inp.txtUrls.toPlainText().splitlines())
        if cur:
            ctrl.fluxio_start()
        else:
            fluxio_open_wizard()

    def progress():
        from dialogs.fluxio_dlg_progress import fluxio_progress_dialog, fluxio_progress_show
        if fluxio_progress_dialog(create=False) is not None:
            fluxio_progress_show()

    site.returnPressed.connect(lambda: fluxio_open_wizard(discover=True))
    btn_go.clicked.connect(go)
    btn_again.clicked.connect(again)
    btn_stop.clicked.connect(ctrl.fluxio_stop)
    btn_lists.toggled.connect(toggle)
    btn_min.clicked.connect(lambda: btn_lists.setChecked(False))
    b_new.clicked.connect(lambda: fluxio_open_wizard(discover=True))
    b_edit.clicked.connect(lambda: fluxio_open_wizard(discover=False))
    b_prog.clicked.connect(progress)
    fx["startbar"] = {"box": box, "site": site, "go": btn_go, "again": btn_again, "stop": btn_stop, "lists_btn": btn_lists,
                      "panel": panel, "summary": summary, "toggle": toggle}
    btn_lists.setChecked(fx["settings"].value("ui/url_panel", True, bool))
    toggle(btn_lists.isChecked())
    btn_stop.setEnabled(False)
    timer = QTimer(box)
    timer.setInterval(1200)
    timer.timeout.connect(fluxio_startbar_summary)
    timer.start()
    fx["startbar"]["timer"] = timer
    return box


def fluxio_start_ws():
    from fluxio_shell import FLUXIO_START_WS
    return FLUXIO_START_WS


def fluxio_startbar_summary(force=False):
    """Pregled analize u panelu: sajt, stranice, greške, server, ključne reči (osvežava se samo kad se nešto promeni)."""
    st = fx.get("startbar")
    if not st or not st["panel"].isVisible() and not force:
        if st:
            st["lists_btn"].setText(f"Stranice ({len(fx['order'])}) " + ("▴" if st["lists_btn"].isChecked() else "▾"))
        return
    running = bool(fx.get("worker") and fx["worker"].isRunning())
    key = (len(fx["order"]), len(fx["site"]), running, id(fx.get("project")), fx.get("server_alert"),
           str(((fx.get("project") or {}).get("keywords") or "")))
    if key == st.get("key") and not force:
        return
    st["key"] = key
    st["lists_btn"].setText(f"Stranice ({len(fx['order'])}) " + ("▴" if st["lists_btn"].isChecked() else "▾"))
    mut, err, warn, ok = (fluxio_color(c) for c in ("muted", "error", "warning", "success"))
    project = fx.get("project") or {}
    host = fc.fluxio_host(project["site"]) if project.get("site") else (
        fc.fluxio_host(fx["order"][0]) if fx["order"] else "")
    if not fx["order"] and not running:
        st["summary"].setText(f"<span style='color:{mut}'>Još nema analize. Kliknite <b>▶ Nova analiza…</b> — upišite sajt, "
                              "aplikacija pronalazi stranice iz mape sajta, a vi birate šta se analizira.</span>")
        return
    metas = [(fx["pages"][u].get("meta") or [{}])[0] for u in fx["order"] if u in fx["pages"]]
    errors = sum(1 for m in metas if not isinstance(m.get("Status"), int) or m["Status"] >= 400)
    redir = sum(1 for m in metas if m.get("Redirect"))
    lines = [f"<b style='font-size:13px'>{host or '—'}</b>" + (f" <span style='color:{warn}'>· analiza u toku…</span>" if running else "")]
    lines.append(f"{len(metas)} stranica · <span style='color:{err if errors else mut}'>{errors} sa greškom</span> · {redir} preusmerenja")
    ld = next((v.get("load") for k, v in fx["site"].items() if v.get("load") and (not host or fc.fluxio_host(k) == host)), None)
    if running and fx.get("server_alert"):
        lines.append(f"<span style='color:{warn}'>⚠ Server javlja opterećenje — analiza je usporena</span>")
    elif ld:
        if ld.get("blocked"):
            lines.append(f"<span style='color:{err}'>✗ Server preopterećen — analiza zaustavljena</span>")
        elif ld.get("overloads"):
            lines.append(f"<span style='color:{warn}'>⚠ Server {ld['overloads']}× javio opterećenje</span>"
                         f" <span style='color:{mut}'>(u izveštaju)</span>")
        elif ld.get("slow"):
            lines.append(f"<span style='color:{warn}'>⚠ Server sporo odgovara ({ld.get('avg_ms')} ms)</span>")
        else:
            lines.append(f"<span style='color:{ok}'>●</span> Server odgovara normalno"
                         + (f" <span style='color:{mut}'>({ld['avg_ms']} ms)</span>" if ld.get("avg_ms") is not None else ""))
    try:
        from modules.fluxio_mod_keywords import fluxio_kw_result, fluxio_licensed
        if fluxio_licensed():
            res = fluxio_kw_result()
            if res:
                miss = sum(1 for p in res["pages"] if p["missing"])
                lines.append(f"Ključne reči: {len(res['keywords'])}"
                             + (f" · <span style='color:{err}'>{miss} str. bez traženih reči</span>" if miss else ""))
    except Exception:
        pass
    if ld and ld.get("date"):
        try:
            d = datetime.datetime.fromisoformat(ld["date"])
            lines.append(f"<span style='color:{mut}'>Analizirano {d:%d.%m.%Y. u %H:%M}</span>")
        except ValueError:
            pass
    st["summary"].setText("<br>".join(lines))


def fluxio_startbar_sync():
    """Posle novog/otvorenog projekta: polje „Sajt“ prati projekat; dugmad prate da li analiza radi."""
    sb = fx.get("startbar")
    if not sb:
        return
    site = fx["project"].get("site", "") if fx.get("project") else ""
    if site and not sb["site"].hasFocus():
        sb["site"].setText(site.split("://", 1)[-1].rstrip("/"))
    busy = bool(fx.get("worker") and fx["worker"].isRunning())
    sb["go"].setEnabled(not busy)
    sb["again"].setEnabled(not busy)
    sb["stop"].setEnabled(busy)
    sb["toggle"](sb["lists_btn"].isChecked())
    fluxio_startbar_summary(force=True)


def fluxio_quick_site(site, start=True):
    """Ceo sajt (Kontrolna tabla, pretraga): otvara „Nova analiza sajta“ sa upisanim sajtom i odmah traži stranice."""
    site = (site or "").strip()
    if not site:
        return
    st = fx.get("startbar")
    if st:
        st["site"].setText(site.split("://", 1)[-1].rstrip("/"))
    fluxio_open_wizard(site, discover=True)
