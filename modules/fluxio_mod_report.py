"""
fluxIO modul: Izveštaji
Tri vrste dokumenta za klijenta:
  1. Kompletan izveštaj   — sve sekcije (kao do sada)
  2. Prilagođeni izveštaj — birate sekcije, prioritete, broj redova, kratke opise
  3. Ponuda za klijenta   — „šta smo primetili“ + predlog radova sa satima i cenom (Mora / Treba / Može)
  4. Tehnički izveštaj izrade — kvalitet realizacije sajta (fluxio_quality): bezbednost, server, performanse,
                             pristupačnost WCAG 2.1, kvalitet koda, mobilni prikaz, uz standard za svaku proveru
Čuva se kao HTML ili PDF. Izgled: ui/modules/report.ui
"""
import datetime
import os
import tempfile
import webbrowser
from urllib.parse import urlparse

from PyQt6.QtCore import QMarginsF, Qt, QUrl
from PyQt6.QtGui import QBrush, QColor, QFont, QPageLayout, QPageSize, QPdfWriter, QTextDocument
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QHeaderView, QLabel, QListWidgetItem, QMessageBox, QPushButton,
                             QVBoxLayout, QWidget)

import fluxio_offer as fo
import fluxio_quality as fq
import fluxio_report as fr
from fluxio_charts import fluxio_chart_score, fluxio_image_data_uri
from fluxio_export import fluxio_export_excel
from fluxio_shared import (FLUXIO_SORT_ROLE, FluxioItem, fluxio_color, fluxio_license, fluxio_pages, fluxio_require, fluxio_status,
                           fluxio_table_enhance, fx)

KEY = "report"
TITLE = "Izveštaji"
AREA = "right"
DETAILS = False   # „Detalji reda“ se automatski sklanja dok je ovaj modul aktivan
FLUXIO_TYPES = ["full", "custom", "offer", "quality"]
FLUXIO_Q_OPTS = [("passed", "Prikaži i ispunjene provere", True), ("examples", "Primeri pogođenih stranica", True),
                  ("pagespeed", "Google PageSpeed / Lighthouse (pokreće se posebno)", True),
                  ("design", "Dizajn sistem i kod (boje, tipografija, framework-ci)", True),
                  ("manual", "Kontrolna lista za ručnu (vizuelnu) proveru", True), ("method", "Metodologija i standardi", True)]
FLUXIO_MIN_SEV = ["Info", "Upozorenje", "Kritično"]
FLUXIO_OFFER_COLS = ["✓", "Prioritet", "Paket", "Stavka", "Sati", "Iznos", "Osnov (nalaz)"]


def fluxio_setup(w):
    s = fx["settings"]
    w.report = None
    w.offer_items = []
    w.syncing = False
    w.txtAuthor.setText(s.value("report/author", "fluxIO systems", str))
    # prilagođeni izveštaj
    saved = s.value("report/custom_sections", "", str)
    chosen = saved.split(",") if saved else [sid for sid, _, default in fr.FLUXIO_REPORT_SECTIONS if default]
    for sid, title, _ in fr.FLUXIO_REPORT_SECTIONS:
        it = QListWidgetItem(title)
        it.setData(Qt.ItemDataRole.UserRole, sid)
        it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        it.setCheckState(Qt.CheckState.Checked if sid in chosen else Qt.CheckState.Unchecked)
        w.lstSections.addItem(it)
    w.cmbMinSev.setCurrentIndex(int(s.value("report/min_sev", 1)))
    w.spinMaxRows.setValue(int(s.value("report/max_rows", 10)))
    w.chkExamples.setChecked(s.value("report/examples", False, bool))
    w.chkBrief.setChecked(s.value("report/brief", True, bool))
    w.txtReportTitle.setText(s.value("report/custom_title", "Pregled stanja sajta", str))
    # ponuda
    w.spinRate.setValue(float(s.value("offer/rate", 30)))
    w.cmbCurrency.setCurrentText(s.value("offer/currency", "EUR", str))
    w.spinDiscount.setValue(float(s.value("offer/discount", 0)))
    w.chkVat.setChecked(s.value("offer/vat", False, bool))
    w.spinValid.setValue(int(s.value("offer/valid", 15)))
    w.txtIntro.setPlainText(s.value("offer/intro", fo.FLUXIO_OFFER_INTRO, str))
    w.txtTerms.setPlainText(s.value("offer/terms", fo.FLUXIO_OFFER_TERMS, str))
    w.txtOfferNo.setText(f"FX-{datetime.date.today():%Y%m%d}-01")
    t = w.tblOffer
    t.setColumnCount(len(FLUXIO_OFFER_COLS))
    t.setHorizontalHeaderLabels(FLUXIO_OFFER_COLS)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(34)
    for c, width in enumerate((34, 104, 140, 300, 56, 90, 260)):
        t.setColumnWidth(c, width)
    t.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
    fluxio_table_enhance(t, "offer")
    t.fx_refill = lambda: fluxio_offer_fill(w)
    t.itemChanged.connect(lambda it: fluxio_offer_changed(w, it))
    for widget in (w.spinRate, w.spinDiscount):
        widget.valueChanged.connect(lambda _: fluxio_offer_totals(w))
    w.chkVat.toggled.connect(lambda _: fluxio_offer_totals(w))
    w.cmbCurrency.currentTextChanged.connect(lambda _: fluxio_offer_fill(w))
    w.btnOfferReload.clicked.connect(lambda: fluxio_offer_load(w, force=True))
    fluxio_quality_page(w)
    fluxio_compact_bar(w)
    # zajedničko
    w.cmbReportType.currentIndexChanged.connect(lambda i: fluxio_type_changed(w, i))
    w.cmbReportType.setCurrentIndex(int(s.value("report/type", 0)))
    fluxio_type_changed(w, w.cmbReportType.currentIndex())
    w.splitReport.setSizes([380, 900])
    w.btnReportGenerate.clicked.connect(lambda: fluxio_generate(w))
    w.btnReportHtml.clicked.connect(lambda: fluxio_save_html(w))
    w.btnReportPdf.clicked.connect(lambda: fluxio_save_pdf(w))
    w.btnReportBrowser.clicked.connect(lambda: fluxio_open_browser(w))
    w.txtReport.setHtml("<div style='color:#677080;padding:30px'><h2 style='color:#12151a'>Izveštaji i ponude</h2>"
                        "<p><b>Kompletan izveštaj</b> — sve sekcije, za tehnički detaljan pregled.</p>"
                        "<p><b>Prilagođeni izveštaj</b> — levo izaberite sekcije, prioritete i dužinu tabela (kratko i jasno za klijenta).</p>"
                        "<p><b>Ponuda za klijenta</b> — šta smo primetili + predlog radova sa satima i cenom, podeljeno na "
                        "<b>Mora / Treba / Može</b>. Stavke se predlažu automatski iz analize i mogu se menjati.</p>"
                        "<p><b>Tehnički izveštaj izrade</b> — kvalitet realizacije sajta: bezbednost, server i HTTPS, brzina, "
                        "pristupačnost (WCAG 2.1), kvalitet koda i mobilni prikaz, uz standard za svaku proveru i "
                        "kontrolnu listu za vizuelnu proveru.</p></div>")


def fluxio_quality_page(w):
    """Stranica opcija za „Tehnički izveštaj izrade“ (četvrta strana u stackOptions)."""
    page = QWidget()
    page.setObjectName("pageQuality")
    lay = QVBoxLayout(page)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(8)
    title = QLabel("Tehnički izveštaj izrade sajta")
    title.setProperty("fxRole", "cardTitle")
    desc = QLabel("Revizija kvaliteta realizacije prema WCAG 2.1 AA, Google Lighthouse / Core Web Vitals, OWASP, "
                  "W3C HTML i IETF RFC standardima. Za svaku proveru: rezultat, nalaz, zašto je bitno, preporuka i standard.")
    desc.setWordWrap(True)
    desc.setProperty("fxRole", "muted")
    lay.addWidget(title)
    lay.addWidget(desc)
    w.q_opts = {}
    for key, label, default in FLUXIO_Q_OPTS:
        chk = QCheckBox(label)
        chk.setChecked(fx["settings"].value(f"report/q_{key}", default, bool))
        chk.toggled.connect(lambda on, k=key: (fx["settings"].setValue(f"report/q_{k}", on), setattr(w, "report", None)))
        lay.addWidget(chk)
        w.q_opts[key] = chk
    btn = QPushButton("Otvori provere (modul Kvalitet izrade)")
    btn.setProperty("fxVariant", "ghost")
    btn.setProperty("fxSize", "sm")
    btn.clicked.connect(lambda: __import__("fluxio_shared").fluxio_show_module("quality"))
    lay.addWidget(btn)
    lay.addStretch(1)
    w.stackOptions.addWidget(page)


def fluxio_compact_bar(w):
    """Klijent / pripremio / napomena su sklopivi — gornja traka zauzima dva reda umesto četiri."""
    fields = [w.lblClient, w.txtClient, w.lblAuthor, w.txtAuthor, w.lblNote, w.txtNote]
    btn = QPushButton()
    btn.setProperty("fxVariant", "ghost")
    btn.setProperty("fxSize", "sm")
    btn.setCheckable(True)

    def apply(on):
        for f in fields:
            f.setVisible(on)
        client = w.txtClient.text().strip()
        btn.setText(("Podaci za dokument ▴" if on else "Podaci za dokument ▾") + ("" if on or not client else f" · {client}"))
        fx["settings"].setValue("report/fields_open", on)

    btn.toggled.connect(apply)
    w.txtClient.textChanged.connect(lambda _: apply(btn.isChecked()))
    w.layReportBtns.insertWidget(w.layReportBtns.count() - 1, btn)
    btn.setChecked(fx["settings"].value("report/fields_open", False, bool))
    apply(btn.isChecked())


def fluxio_type(w):
    return FLUXIO_TYPES[w.cmbReportType.currentIndex()]


def fluxio_type_changed(w, idx):
    if FLUXIO_TYPES[idx] == "offer" and fx.get("win") and not fluxio_license()["limits"]["offer"]:
        if not fluxio_require("offer", "Ponuda za klijenta"):
            w.cmbReportType.setCurrentIndex(0)
            return
    w.stackOptions.setCurrentIndex(idx)
    w.splitReport.setSizes([640, 760] if FLUXIO_TYPES[idx] == "offer" else [380, 1020])
    if FLUXIO_TYPES[idx] == "quality":
        w.report = None
    fx["settings"].setValue("report/type", idx)
    w.report = None
    if FLUXIO_TYPES[idx] == "offer" and not w.offer_items:
        fluxio_offer_load(w)


def fluxio_render(w):
    domains = fr.fluxio_domains(fluxio_pages())
    current = w.cmbDomain.currentText()
    w.cmbDomain.blockSignals(True)
    w.cmbDomain.clear()
    w.cmbDomain.addItems(domains)
    if current in domains:
        w.cmbDomain.setCurrentText(current)
    elif fx["selected"]:
        w.cmbDomain.setCurrentText(fr.fc.fluxio_base(fx["selected"]))
    w.cmbDomain.blockSignals(False)
    if fluxio_type(w) == "offer" and not w.offer_items and domains:
        fluxio_offer_load(w)


# ---------------------------------------------------------------------------
# Ponuda — stavke
# ---------------------------------------------------------------------------

def fluxio_offer_load(w, force=False):
    pages = fluxio_pages()
    if not pages:
        return
    if force and w.offer_items and QMessageBox.question(
            fx["win"], "Stavke ponude", "Zameniti trenutne stavke (i ručne izmene) novim predlogom iz analize?") != QMessageBox.StandardButton.Yes:
        return
    site = fr.fluxio_domain_pages(pages, w.cmbDomain.currentText())
    w.offer_items = fo.fluxio_offer_items(fr.fluxio_site_issues(site, fx["robots"], fx["vitals"]),
                                          fr.fluxio_psi_for(fx["vitals"], site))
    fluxio_offer_fill(w)


def fluxio_offer_fill(w):
    t = w.tblOffer
    w.syncing = True
    t.setSortingEnabled(False)
    t.clearContents()
    t.setRowCount(len(w.offer_items))
    rate = w.spinRate.value()
    for r, x in enumerate(w.offer_items):
        chk = FluxioItem()
        chk.setData(Qt.ItemDataRole.UserRole, r)                  # indeks stavke — radi i posle sortiranja
        chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
        chk.setCheckState(Qt.CheckState.Checked if x["ukljuceno"] else Qt.CheckState.Unchecked)
        t.setItem(r, 0, chk)
        combo = QComboBox()
        combo.addItems(fo.FLUXIO_PRIORITIES)
        combo.setCurrentText(x["prioritet"])
        combo.currentTextChanged.connect(lambda v, idx=r: fluxio_offer_prio(w, idx, v))
        prio = FluxioItem()
        prio.setData(FLUXIO_SORT_ROLE, fo.FLUXIO_PRIORITIES.index(x["prioritet"]) if x["prioritet"] in fo.FLUXIO_PRIORITIES else 9)
        prio.setFlags(Qt.ItemFlag.ItemIsEnabled)
        t.setItem(r, 1, prio)
        t.setCellWidget(r, 1, combo)
        color = fo.FLUXIO_PRIORITY_INFO.get(x["prioritet"], ("#677080",))[0]
        for c, val, editable in ((2, x["paket"], True), (3, x["stavka"], True), (4, f"{x['sati']:g}", True),
                                 (5, fo.fluxio_money(x["sati"] * rate, w.cmbCurrency.currentText()), False), (6, x.get("osnov", ""), False)):
            it = FluxioItem(val)
            if not editable:
                it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                it.setForeground(QBrush(QColor(fluxio_color("muted"))))
            if c == 5:
                it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            t.setItem(r, c, it)
        t.item(r, 3).setToolTip(x["stavka"])
        t.item(r, 0).setBackground(QBrush(QColor(color)))
    t.setSortingEnabled(True)
    w.syncing = False
    fluxio_offer_totals(w)


def fluxio_offer_index(w, row):
    it = w.tblOffer.item(row, 0)
    idx = it.data(Qt.ItemDataRole.UserRole) if it else None
    return idx if idx is not None and idx < len(w.offer_items) else None


def fluxio_offer_row(w, idx):
    for r in range(w.tblOffer.rowCount()):
        if fluxio_offer_index(w, r) == idx:
            return r
    return -1


def fluxio_offer_prio(w, idx, value):
    if idx < len(w.offer_items):
        w.offer_items[idx]["prioritet"] = value
        row = fluxio_offer_row(w, idx)
        if row >= 0:
            w.syncing = True
            w.tblOffer.item(row, 0).setBackground(QBrush(QColor(fo.FLUXIO_PRIORITY_INFO[value][0])))
            w.tblOffer.item(row, 1).setData(FLUXIO_SORT_ROLE, fo.FLUXIO_PRIORITIES.index(value))
            w.syncing = False
        w.report = None
        fluxio_offer_totals(w)


def fluxio_offer_changed(w, item):
    idx = None if w.syncing else fluxio_offer_index(w, item.row())
    if idx is None:
        return
    x = w.offer_items[idx]
    c = item.column()
    if c == 0:
        x["ukljuceno"] = item.checkState() == Qt.CheckState.Checked
    elif c == 2:
        x["paket"] = item.text().strip()
    elif c == 3:
        x["stavka"] = item.text().strip()
    elif c == 4:
        try:
            x["sati"] = max(0.0, float(item.text().replace(",", ".")))
        except ValueError:
            pass
        w.syncing = True
        item.setText(f"{x['sati']:g}")
        w.tblOffer.item(item.row(), 5).setText(fo.fluxio_money(x["sati"] * w.spinRate.value(), w.cmbCurrency.currentText()))
        w.syncing = False
    w.report = None
    fluxio_offer_totals(w)


def fluxio_offer_settings(w):
    s = fx["settings"]
    vals = {"client": w.txtClient.text().strip(), "author": w.txtAuthor.text().strip(), "number": w.txtOfferNo.text().strip(),
            "rate": w.spinRate.value(), "currency": w.cmbCurrency.currentText(), "discount": w.spinDiscount.value(),
            "vat": w.chkVat.isChecked(), "valid_days": w.spinValid.value(),
            "intro": w.txtIntro.toPlainText(), "terms": w.txtTerms.toPlainText()}
    for k, key in (("rate", "offer/rate"), ("currency", "offer/currency"), ("discount", "offer/discount"),
                   ("vat", "offer/vat"), ("valid_days", "offer/valid"), ("intro", "offer/intro"), ("terms", "offer/terms")):
        s.setValue(key, vals[k])
    return vals


def fluxio_offer_totals(w):
    if not w.offer_items:
        w.lblOfferTotal.setText("Nema stavki — pokrenite analizu pa „Učitaj iz analize“.")
        return
    cur = w.cmbCurrency.currentText()
    t = fo.fluxio_offer_totals(w.offer_items, w.spinRate.value(), w.spinDiscount.value(), w.chkVat.isChecked())
    if not w.syncing:
        w.syncing = True
        for r in range(w.tblOffer.rowCount()):
            idx = fluxio_offer_index(w, r)
            if idx is not None and w.tblOffer.item(r, 5):
                w.tblOffer.item(r, 5).setText(fo.fluxio_money(w.offer_items[idx]["sati"] * w.spinRate.value(), cur))
        w.syncing = False
    w.lblOfferTotal.setText(
        f"<b>Ukupno: {fo.fluxio_money(t['total'], cur)}</b>{' sa PDV' if t['vat'] else ''} · {t['hours']:g} h · ~{t['days']} radnih dana<br>"
        + " · ".join(f"<span style='color:{fo.FLUXIO_PRIORITY_INFO[p][0]}'>{p}: {fo.fluxio_money(t['by_price'][p], cur)}</span>"
                     for p in fo.FLUXIO_PRIORITIES))
    w.report = None


# ---------------------------------------------------------------------------
# Generisanje
# ---------------------------------------------------------------------------

def fluxio_custom_opts(w):
    s = fx["settings"]
    sections = [w.lstSections.item(i).data(Qt.ItemDataRole.UserRole) for i in range(w.lstSections.count())
                if w.lstSections.item(i).checkState() == Qt.CheckState.Checked]
    s.setValue("report/custom_sections", ",".join(sections))
    s.setValue("report/min_sev", w.cmbMinSev.currentIndex())
    s.setValue("report/max_rows", w.spinMaxRows.value())
    s.setValue("report/examples", w.chkExamples.isChecked())
    s.setValue("report/brief", w.chkBrief.isChecked())
    s.setValue("report/custom_title", w.txtReportTitle.text())
    return {"sections": sections or ["cover"], "min_sev": FLUXIO_MIN_SEV[w.cmbMinSev.currentIndex()],
            "max_rows": w.spinMaxRows.value() or None, "examples": w.chkExamples.isChecked(),
            "brief": w.chkBrief.isChecked(), "title": w.txtReportTitle.text().strip() or "Pregled stanja sajta"}


def fluxio_build(w):
    """Vraća (vrsta, domen, slike, make(img_src, pdf) → (html, info))."""
    pages = fluxio_pages()
    if not pages:
        QMessageBox.information(fx["win"], "Izveštaj", "Nema rezultata — prvo pokrenite analizu.")
        return None
    fluxio_render(w)
    kind = fluxio_type(w)
    fr.FLUXIO_BRAND["cta"] = not fluxio_license()["limits"]["white_label"]
    fr.FLUXIO_FEATURES["keywords"] = bool(fluxio_license()["limits"].get("keywords"))
    if kind == "offer" and not fluxio_require("offer", "Ponuda za klijenta"):
        return None
    domain = w.cmbDomain.currentText()
    site = fr.fluxio_domain_pages(pages, domain)
    stats = fr.fluxio_site_stats(site, fx["robots"], fx["vitals"])
    issues = fr.fluxio_site_issues(site, fx["robots"], fx["vitals"])
    score, _ = fr.fluxio_scores(issues, stats["pages"])
    if kind == "quality":
        score = fq.fluxio_quality(site, fx["site"], fx["vitals"], fx["robots"])["overall"]
    grade, label = fr.fluxio_grade(score)
    images = {"score": fluxio_chart_score(score, grade, label)}
    if kind not in ("offer", "quality"):
        images.update(fr.fluxio_chart_images(site, stats, issues, 560))
    fx["settings"].setValue("report/author", w.txtAuthor.text())
    client, author, note = w.txtClient.text().strip(), w.txtAuthor.text().strip(), w.txtNote.text().strip()

    if kind == "offer":
        if not w.offer_items:
            fluxio_offer_load(w)
        settings = fluxio_offer_settings(w)
        items = [dict(x) for x in w.offer_items]
        make = lambda src, pdf=False: fo.fluxio_offer_html(domain, pages, fx["robots"], fx["vitals"], items, settings, src, pdf)
    elif kind == "quality":
        opts = {k: chk.isChecked() for k, chk in w.q_opts.items()}
        make = lambda src, pdf=False: fq.fluxio_quality_html(domain, pages, fx["site"], fx["vitals"], fx["robots"],
                                                             client, author, note, src, pdf, opts)
    else:
        opts = fluxio_custom_opts(w) if kind == "custom" else None
        make = lambda src, pdf=False: fr.fluxio_report_html(domain, pages, fx["robots"], fx["vitals"], client, author, note, src, pdf, opts)
    return kind, domain, images, make


def fluxio_document(images, html_text, pdf=False):
    doc = QTextDocument()
    doc.setDefaultFont(QFont("Segoe UI", 8 if pdf else 9))
    for key, img in images.items():
        doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl(f"fluxio-chart://{key}"), img)
    doc.setHtml(html_text)
    return doc


def fluxio_generate(w):
    built = fluxio_build(w)
    if not built:
        return
    kind, domain, images, make = built
    html_text, info = make(lambda k: f"fluxio-chart://{k}")
    w.report = built
    w.txtReport.setDocument(fluxio_document(images, html_text))
    if kind == "offer":
        t = info["totals"]
        w.lblReportScore.setText(f"Ocena {info['overall']}/100 · ponuda {fo.fluxio_money(t['total'], w.cmbCurrency.currentText())}")
    else:
        w.lblReportScore.setText(f"Ocena {info['overall']}/100 · {info['grade']} {info['label']} · {len(info['issues'])} stavki")
    fluxio_status(f"{w.cmbReportType.currentText()} generisan za {domain}.", "done")


def fluxio_default_name(w, domain, ext):
    host = urlparse(domain).netloc.replace("www.", "") or "sajt"
    prefix = {"full": "SEO-izvestaj", "custom": "SEO-pregled", "offer": "Ponuda-SEO", "quality": "Tehnicki-izvestaj-izrade"}[fluxio_type(w)]
    return f"{prefix}-{host}-{datetime.date.today()}.{ext}"


def fluxio_ensure(w):
    if not w.report:
        fluxio_generate(w)
    return w.report


def fluxio_html_file(w, path):
    if not fluxio_ensure(w):
        return False
    kind, domain, images, make = w.report
    html_text, _ = make(lambda k: fluxio_image_data_uri(images[k]))
    with open(path, "w", encoding="utf-8") as f:
        f.write(html_text)
    return True


def fluxio_save_html(w):
    if not fluxio_ensure(w):
        return
    path, _ = QFileDialog.getSaveFileName(fx["win"], "Sačuvaj (HTML)", fluxio_default_name(w, w.report[1], "html"), "HTML (*.html)")
    if path and fluxio_html_file(w, path):
        fluxio_status(f"Sačuvano: {path}", "done")


def fluxio_save_pdf(w):
    if not fluxio_ensure(w):
        return
    path, _ = QFileDialog.getSaveFileName(fx["win"], "Sačuvaj (PDF)", fluxio_default_name(w, w.report[1], "pdf"), "PDF (*.pdf)")
    if path:
        fluxio_pdf_file(w, path)
        fluxio_status(f"PDF sačuvan: {path}", "done")


def fluxio_pdf_file(w, path):
    if not fluxio_ensure(w):
        return
    kind, domain, images, make = w.report
    html_text, _ = make(lambda k: f"fluxio-chart://{k}", True)
    doc = fluxio_document(images, html_text, pdf=True)
    writer = QPdfWriter(path)
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
                                     QMarginsF(14, 14, 14, 14), QPageLayout.Unit.Millimeter))
    writer.setResolution(96)
    writer.setTitle(f"{w.cmbReportType.currentText()} — {urlparse(domain).netloc}")
    writer.setCreator("fluxIO systems Technical SEO Checker")
    doc.print(writer)


def fluxio_open_browser(w):
    path = os.path.join(tempfile.gettempdir(), f"fluxio-{fluxio_type(w)}.html")
    if fluxio_html_file(w, path):
        webbrowser.open("file:///" + path.replace("\\", "/"))


def fluxio_open_type(w, kind):
    """Iz menija: otvori modul sa izabranom vrstom dokumenta."""
    w.cmbReportType.setCurrentIndex(FLUXIO_TYPES.index(kind))
    if fluxio_pages():
        fluxio_generate(w)


def fluxio_export_issues():
    """Izveštaji → Lista problema (Excel): problemi + pogođeni URL-ovi."""
    pages = fluxio_pages()
    if not pages:
        QMessageBox.information(fx["win"], "Lista problema", "Nema rezultata — prvo pokrenite analizu.")
        return
    path, _ = QFileDialog.getSaveFileName(fx["win"], "Lista problema", f"fluxio-problemi-{datetime.date.today()}.xlsx", "Excel (*.xlsx)")
    if not path:
        return
    issues = fr.fluxio_site_issues(pages, fx["robots"], fx["vitals"])
    rows = [{"Prioritet": i["sev"], "Oblast": i["cat"], "Problem": i["title"], "Stranica": i["count"],
             "Zašto je bitno": i["why"], "Preporuka": i["fix"]} for i in issues]
    urls = [{"Prioritet": i["sev"], "Problem": i["title"], "URL": u} for i in issues for u in i["urls"]]
    fluxio_export_excel(path, [("Problemi", ["Prioritet", "Oblast", "Problem", "Stranica", "Zašto je bitno", "Preporuka"], rows),
                               ("Pogođeni URL-ovi", ["Prioritet", "Problem", "URL"], urls)])
    fluxio_status(f"Lista problema sačuvana: {path}", "done")
