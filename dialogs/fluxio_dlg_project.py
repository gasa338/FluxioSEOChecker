"""fluxIO dijalog: Podešavanja projekta (obim, namerno, provere, pragovi, šabloni). Izgled: ui/dialogs/project.ui"""
import copy

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import QComboBox, QFileDialog, QHeaderView, QMessageBox, QSpinBox, QTableWidgetItem

import fluxio_report as fr
from fluxio_project import (FLUXIO_LIMIT_LABELS, FLUXIO_LIMITS_DEFAULT, fluxio_lines, fluxio_template_load,
                            fluxio_template_save)
from fluxio_shared import FLUXIO_SORT_ROLE, FluxioItem, fluxio_color, fluxio_load_ui, fluxio_require, fluxio_table_enhance, fx

FLUXIO_SEV_LIST = ["Kritično", "Upozorenje", "Info"]


def fluxio_dlg_project(parent=None, title=None):
    """Otvara podešavanja aktivnog projekta. Vraća True ako je sačuvano."""
    d = fluxio_load_ui("dialogs", "project.ui")
    d.setParent(parent or fx["win"], d.windowFlags())
    if title:
        d.lblTitle.setText(title)
    d.project = copy.deepcopy(fx["project"])
    fluxio_add_delay_spin(d)
    d.limit_spins = {}
    for key, label in FLUXIO_LIMIT_LABELS.items():
        sp = QSpinBox()
        sp.setRange(0, 100000)
        sp.setSingleStep(10 if key.endswith(("kb", "ms")) else 1)
        sp.setToolTip(f"Podrazumevano: {FLUXIO_LIMITS_DEFAULT[key]}")
        d.layLimits.addRow(label, sp)
        d.limit_spins[key] = sp
    t = d.tblChecks
    t.setColumnCount(4)
    t.setHorizontalHeaderLabels(["✓", "Provera", "Oblast", "Prioritet"])
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(32)
    fluxio_table_enhance(t, "project-checks")
    t.fx_refill = lambda: fluxio_fill(d)
    t.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
    for c, w in ((0, 34), (2, 170), (3, 130)):
        t.setColumnWidth(c, w)
    fluxio_fill(d)
    d.btnChecksAll.clicked.connect(lambda: [t.item(r, 0).setCheckState(Qt.CheckState.Checked) for r in range(t.rowCount())])
    d.btnChecksReset.clicked.connect(lambda: fluxio_reset_checks(d))
    d.btnTplSave.clicked.connect(lambda: fluxio_tpl_save(d))
    d.btnTplLoad.clicked.connect(lambda: fluxio_tpl_load(d))
    d.btnCancel.clicked.connect(d.reject)
    d.btnSave.clicked.connect(lambda: (fluxio_collect(d), d.accept()))
    if d.exec():
        fx["project"].clear()
        fx["project"].update(d.project)
        fr.fluxio_set_project(fx["project"])
        return True
    return False


def fluxio_add_delay_spin(d):
    """„Pauza (ms)“ odmah iza broja niti (u istom redu .ui rasporeda)."""
    from PyQt6.QtWidgets import QBoxLayout, QLabel
    d.spinThreadsP.setToolTip("Stranice paralelno (zahteva prema sajtu najviše niti × 3). Za osetljiv deljeni hosting 1–2.")
    d.spinDelayP = QSpinBox()
    d.spinDelayP.setRange(0, 10000)
    d.spinDelayP.setSingleStep(100)
    d.spinDelayP.setSuffix(" ms")
    d.spinDelayP.setToolTip("Pauza između zahteva istom sajtu. 0 = bez pauze; za osetljiv/deljeni hosting 500–1000 ms.\n"
                            "Ako server javi opterećenje (429/503/508), aplikacija sama usporava.")
    lbl = QLabel("Pauza")
    lbl.setProperty("fxRole", "fieldLabel")
    for lay in d.findChildren(QBoxLayout):
        i = lay.indexOf(d.spinThreadsP)
        if i >= 0:
            lay.insertWidget(i + 1, lbl)
            lay.insertWidget(i + 2, d.spinDelayP)
            return
    d.layLimits.addRow("Pauza između zahteva", d.spinDelayP)


def fluxio_fill(d):
    p = d.project
    d.txtName.setText(p.get("name", ""))
    d.txtClient.setText(p.get("client", ""))
    d.txtSite.setText(p.get("site", ""))
    d.txtNotes.setPlainText(p.get("notes", ""))
    sc, it = p["scope"], p["intent"]
    d.txtExclude.setPlainText("\n".join(sc.get("exclude", [])))
    d.txtInclude.setPlainText("\n".join(sc.get("include", [])))
    d.chkIgnoreParams.setChecked(sc.get("ignore_params", False))
    d.chkRespectRobots.setChecked(sc.get("respect_robots", False))
    d.spinMaxUrls.setValue(int(sc.get("max_urls", 0)))
    d.cmbUa.setCurrentText(sc.get("user_agent", "Chrome (desktop)"))
    d.spinThreadsP.setValue(int(sc.get("threads", 4)))
    d.spinDelayP.setValue(int(sc.get("delay_ms", 0)))
    d.txtNoindex.setPlainText("\n".join(it.get("noindex_patterns", [])))
    d.chkAllNoindex.setChecked(it.get("all_noindex_intentional", False))
    d.chkSkipContent.setChecked(it.get("skip_content_for_intentional", True))
    for key, sp in d.limit_spins.items():
        sp.setValue(int(p["limits"].get(key, FLUXIO_LIMITS_DEFAULT[key])))
    t = d.tblChecks
    t.setSortingEnabled(False)
    t.clearContents()
    t.setRowCount(len(fr.FLUXIO_CHECKS))
    lim = {**FLUXIO_LIMITS_DEFAULT, **p["limits"]}
    for r, (cid, (sev, cat, title, why, fix)) in enumerate(fr.FLUXIO_CHECKS.items()):
        c = p["checks"].get(cid, {})
        chk = FluxioItem()
        chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
        chk.setCheckState(Qt.CheckState.Checked if c.get("enabled", True) else Qt.CheckState.Unchecked)
        chk.setData(Qt.ItemDataRole.UserRole, cid)
        t.setItem(r, 0, chk)
        it_title = FluxioItem(title.format(**lim))
        it_title.setToolTip(why)
        it_title.setFlags(it_title.flags() & ~Qt.ItemFlag.ItemIsEditable)
        t.setItem(r, 1, it_title)
        it_cat = FluxioItem(cat)
        it_cat.setFlags(it_cat.flags() & ~Qt.ItemFlag.ItemIsEditable)
        it_cat.setForeground(QBrush(QColor(fluxio_color("muted"))))
        t.setItem(r, 2, it_cat)
        combo = QComboBox()
        combo.addItems(FLUXIO_SEV_LIST)
        combo.setCurrentText(c.get("sev", sev))
        it_sev = FluxioItem()
        it_sev.setFlags(Qt.ItemFlag.ItemIsEnabled)
        it_sev.setData(FLUXIO_SORT_ROLE, FLUXIO_SEV_LIST.index(combo.currentText()))
        combo.currentTextChanged.connect(lambda v, it=it_sev: it.setData(FLUXIO_SORT_ROLE, FLUXIO_SEV_LIST.index(v)))
        t.setItem(r, 3, it_sev)
        t.setCellWidget(r, 3, combo)
    t.setSortingEnabled(True)


def fluxio_reset_checks(d):
    d.project["checks"] = {}
    fluxio_fill(d)


def fluxio_collect(d):
    p = d.project
    p["name"] = d.txtName.text().strip()
    p["client"] = d.txtClient.text().strip()
    p["site"] = d.txtSite.text().strip()
    p["notes"] = d.txtNotes.toPlainText()
    p["scope"].update({"exclude": fluxio_lines(d.txtExclude.toPlainText()), "include": fluxio_lines(d.txtInclude.toPlainText()),
                       "ignore_params": d.chkIgnoreParams.isChecked(), "respect_robots": d.chkRespectRobots.isChecked(),
                       "max_urls": d.spinMaxUrls.value(), "user_agent": d.cmbUa.currentText(), "threads": d.spinThreadsP.value(),
                       "delay_ms": d.spinDelayP.value()})
    p["intent"].update({"noindex_patterns": fluxio_lines(d.txtNoindex.toPlainText()),
                        "all_noindex_intentional": d.chkAllNoindex.isChecked(),
                        "skip_content_for_intentional": d.chkSkipContent.isChecked()})
    p["limits"] = {k: sp.value() for k, sp in d.limit_spins.items()}
    checks = {}
    for r in range(d.tblChecks.rowCount()):
        cid = d.tblChecks.item(r, 0).data(Qt.ItemDataRole.UserRole)
        enabled = d.tblChecks.item(r, 0).checkState() == Qt.CheckState.Checked
        sev = d.tblChecks.cellWidget(r, 3).currentText()
        if not enabled or sev != fr.FLUXIO_CHECKS[cid][0]:
            checks[cid] = {"enabled": enabled, "sev": sev}
    p["checks"] = checks


def fluxio_tpl_save(d):
    if not fluxio_require("templates", "Čuvanje šablona projekta"):
        return
    fluxio_collect(d)
    path, _ = QFileDialog.getSaveFileName(d, "Sačuvaj šablon", "fluxio-sablon.fxprofile", "fluxIO šablon (*.fxprofile)")
    if path:
        fluxio_template_save(path, d.project)


def fluxio_tpl_load(d):
    path, _ = QFileDialog.getOpenFileName(d, "Učitaj šablon", "", "fluxIO šablon (*.fxprofile)")
    if not path:
        return
    try:
        fluxio_collect(d)
        d.project = fluxio_template_load(path, d.project)
        fluxio_fill(d)
    except (OSError, ValueError) as e:
        QMessageBox.warning(d, "Šablon", f"Šablon nije moguće učitati:\n{e}")
