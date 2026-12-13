"""
fluxIO modul: Pregled (dashboard)
Kartice sa ključnim brojevima, ocena sajta i lista problema po prioritetu sa pogođenim stranicama.
Izgled: ui/modules/overview.ui
"""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor, QFont
from PyQt6.QtWidgets import QListWidgetItem

import fluxio_report as fr
from fluxio_shared import FLUXIO_COLORS, FLUXIO_SORT_ROLE, FluxioItem, fluxio_pages, fluxio_select_url, fluxio_table_style, fx

KEY = "overview"
TITLE = "Pregled"
AREA = "right"
FLUXIO_SEV_LEVEL = {"Kritično": "error", "Upozorenje": "warning", "Info": "info"}
FLUXIO_SEV_RANK = {"Kritično": 0, "Upozorenje": 1, "Info": 2}


def fluxio_setup(w):
    fluxio_table_style(w.tblIssues, "overview-issues")
    w.tblIssues.setColumnCount(5)
    w.tblIssues.setHorizontalHeaderLabels(["Prioritet", "Problem", "Stranica", "Odbitak", "Oblast"])
    for c, width in enumerate((110, 400, 90, 80, 160)):
        w.tblIssues.setColumnWidth(c, width)
    w.tblIssues.horizontalHeader().setStretchLastSection(True)
    w.tblIssues.fx_refill = lambda: fluxio_render(w)
    w.tblIssues.currentCellChanged.connect(lambda r, *_: fluxio_show_issue(w, r))
    w.lstAffected.itemDoubleClicked.connect(lambda it: fluxio_select_url(it.text()) if it.text() in fx["pages"] else None)
    w.splitIssues.setSizes([700, 380])
    w.issues = []
    from PyQt6.QtWidgets import QPushButton
    btn = QPushButton("Kako je izračunato?")
    btn.setProperty("fxVariant", "ghost")
    btn.setProperty("fxSize", "xs")
    btn.clicked.connect(lambda: fluxio_explain(w))
    w.layStatScore.addWidget(btn)


def fluxio_render(w):
    pages = fluxio_pages()
    stats = fr.fluxio_site_stats(pages, fx["robots"], fx["vitals"])
    issues = fr.fluxio_site_issues(pages, fx["robots"], fx["vitals"]) if pages else []
    score, cats = fr.fluxio_scores(issues, stats["pages"])
    w.cats, w.score = cats, score
    grade, label = fr.fluxio_grade(score)
    intentional = fr.fluxio_intentional(pages, fx["project"])
    w.lblStatScoreValue.setText(f"{score}  {grade}" if pages else "—")
    w.lblStatScoreDesc.setText((label + (f" · {len(intentional)} namerno isključenih" if intentional else "")) if pages else "0–100, kao u izveštaju")
    w.lblStatPagesValue.setText(str(stats["pages"]))
    w.lblStatIndexableValue.setText(str(stats["indexable"]))
    w.lblStatErrorsValue.setText(str(stats["errors"]))
    w.lblStatWarningsValue.setText(str(sum(1 for p in pages if p.get("meta") and p["meta"][0].get("Problemi"))))
    w.lblStatSpeedValue.setText(f"{stats['avg_ms']} ms" if pages else "—")
    w.issues = issues
    t = w.tblIssues
    t.setSortingEnabled(False)
    t.clearContents()
    t.setRowCount(len(issues))
    for r, i in enumerate(issues):
        fg, bg = FLUXIO_COLORS[FLUXIO_SEV_LEVEL[i["sev"]]]
        sev = FluxioItem(i["sev"])
        sev.setData(Qt.ItemDataRole.UserRole, r)                  # indeks u w.issues — radi i posle sortiranja
        sev.setData(FLUXIO_SORT_ROLE, FLUXIO_SEV_RANK.get(i["sev"], 9))
        sev.setForeground(QBrush(QColor(fg)))
        sev.setBackground(QBrush(QColor(bg)))
        f = sev.font()
        f.setWeight(QFont.Weight.DemiBold)
        sev.setFont(f)
        t.setItem(r, 0, sev)
        title = FluxioItem(i["title"])
        title.setToolTip(i["why"])
        t.setItem(r, 1, title)
        cnt = FluxioItem()
        cnt.setData(Qt.ItemDataRole.DisplayRole, i["count"])
        t.setItem(r, 2, cnt)
        pen = FluxioItem()
        pen.setData(Qt.ItemDataRole.DisplayRole, -i.get("penalty", 0))
        pen.setToolTip(f"{i['count']} od {i.get('base')} stranica ({round(100 * i.get('share', 0))}%) — oduzima {i.get('penalty', 0):g} od 100 poena u oblasti {i['cat']}")
        t.setItem(r, 3, pen)
        t.setItem(r, 4, FluxioItem(i["cat"]))
    t.setSortingEnabled(True)
    if not issues:
        w.lstAffected.clear()
        w.lblAffectedFix.setText("Nema problema za prikaz." if pages else "Pokrenite analizu.")


def fluxio_show_issue(w, row):
    it = w.tblIssues.item(row, 0) if row >= 0 else None
    idx = it.data(Qt.ItemDataRole.UserRole) if it else None
    if idx is None or idx >= len(w.issues):
        return
    i = w.issues[idx]
    w.lblAffectedTitle.setText(f"{i['title']} ({i['count']})")
    w.lblAffectedFix.setText(f"Zašto: {i['why']}\n\nPreporuka: {i['fix']}\n\nUticaj na ocenu: −{i.get('penalty', 0):g} poena u oblasti „{i['cat']}“ "
                             f"({i['count']} od {i.get('base')} stranica). Ako je ovo namerno, isključite proveru ili označite stranice u Podešavanjima projekta.")
    w.lstAffected.clear()
    for u in i["urls"][:2000]:
        w.lstAffected.addItem(QListWidgetItem(u))


def fluxio_explain(w):
    """Prozor sa obrazloženjem ocene (isto kao sekcija u izveštaju)."""
    from PyQt6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout
    pages = fluxio_pages()
    if not pages:
        return
    dlg = QDialog(fx["win"])
    dlg.setWindowTitle(f"Kako je izračunata ocena {w.score}/100")
    lay = QVBoxLayout(dlg)
    tb = QTextBrowser()
    tb.setObjectName("txtReportDoc")          # „papir“ — isti izgled u svetloj i tamnoj temi
    css = fr.fluxio_report_head("", False).split("<style>")[1].split("</style>")[0]
    tb.document().setDefaultStyleSheet(css)
    tb.setHtml(fr.fluxio_score_html(w.issues, w.cats, w.score, fx["project"], pages))
    lay.addWidget(tb)
    dlg.resize(820, 680)
    dlg.exec()
