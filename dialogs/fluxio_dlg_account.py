"""fluxIO dijalozi: Nalozi — prijava, prvi nalog, Moj nalog, Upravljanje nalozima, Generator licenci (developer).
Logika: fluxio_accounts.py · Izgled se gradi ovde (jednostavne forme)."""
import datetime

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                             QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout)

import fluxio_accounts as fa
from fluxio_config import FLUXIO_COMPANY_INFO, FLUXIO_TIERS
from fluxio_shared import fx


def fluxio_btn(text, variant=None):
    b = QPushButton(text)
    if variant:
        b.setProperty("fxVariant", variant)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def fluxio_dialog(title, subtitle="", parent=None, width=440):
    d = QDialog(parent)
    d.setWindowTitle(title)
    d.setMinimumWidth(width)
    lay = QVBoxLayout(d)
    lay.setContentsMargins(24, 22, 24, 20)
    lay.setSpacing(10)
    t = QLabel(title)
    t.setProperty("fxRole", "panelTitle")
    lay.addWidget(t)
    if subtitle:
        s = QLabel(subtitle)
        s.setWordWrap(True)
        s.setProperty("fxRole", "muted")
        lay.addWidget(s)
    form = QFormLayout()
    form.setSpacing(8)
    lay.addLayout(form)
    msg = QLabel("")
    msg.setWordWrap(True)
    msg.setStyleSheet("color:#e0464c")
    lay.addWidget(msg)
    btns = QHBoxLayout()
    btns.addStretch(1)
    lay.addLayout(btns)
    return d, form, msg, btns


def fluxio_pw(placeholder=""):
    e = QLineEdit()
    e.setEchoMode(QLineEdit.EchoMode.Password)
    e.setPlaceholderText(placeholder)
    return e


# ---------------------------------------------------------------------------
# Pokretanje: prvi nalog / automatska prijava / prijava
# ---------------------------------------------------------------------------

def fluxio_account_startup():
    """Vraća True kad je korisnik prijavljen (ili je upravo napravio nalog); False = izlaz iz aplikacije."""
    data = fa.fluxio_accounts_load()
    s = fx["settings"]
    if not data["accounts"]:
        return fluxio_dlg_first_account(data)
    remember = s.value("accounts/remember", "", str)
    acc = fa.fluxio_find(data, acc_id=remember) if remember else None
    if acc:
        fluxio_login(acc, data)
        return True
    return fluxio_dlg_login(data)


def fluxio_login(acc, data):
    acc["last_login"] = datetime.datetime.now().isoformat(timespec="seconds")
    fa.fluxio_accounts_save(data)
    fx["account"] = acc
    fa.fluxio_apply_license(fx["settings"], acc)
    if fx.get("on_license"):
        fx["on_license"]()


def fluxio_dlg_first_account(data):
    s = fx["settings"]
    d, form, msg, btns = fluxio_dialog(
        f"Dobro došli u {FLUXIO_COMPANY_INFO['name']}",
        "Napravite svoj nalog. Prvi nalog na ovom računaru je administrator (upravlja nalozima). Licencni ključ je "
        "vezan za e-mail naloga; developerski ključ daje pun pristup.")
    name, email = QLineEdit(), QLineEdit(s.value("license/email", "", str))
    p1, p2 = fluxio_pw("najmanje 8 znakova, slova i brojevi"), fluxio_pw()
    key = QLineEdit(s.value("license/key", "", str))
    key.setPlaceholderText("opciono — FXSEO-…")
    remember = QCheckBox("Zapamti prijavu na ovom računaru")
    remember.setChecked(True)
    for label, w in (("Ime i prezime", name), ("E-mail", email), ("Lozinka", p1), ("Ponovite lozinku", p2), ("Licencni ključ", key)):
        form.addRow(label, w)
    form.addRow("", remember)
    ok, cancel = fluxio_btn("Napravi nalog", "accent"), fluxio_btn("Izlaz", "ghost")
    btns.addWidget(cancel)
    btns.addWidget(ok)
    cancel.clicked.connect(d.reject)

    def create():
        prob = fluxio_validate(name.text(), email.text(), p1.text(), p2.text(), key.text())
        if prob:
            msg.setText(prob)
            return
        acc = fa.fluxio_account_create(data, name.text(), email.text(), p1.text(), "admin", key.text())
        fa.fluxio_accounts_save(data)
        s.setValue("accounts/remember", acc["id"] if remember.isChecked() else "")
        fluxio_login(acc, data)
        d.accept()

    ok.clicked.connect(create)
    return d.exec() == QDialog.DialogCode.Accepted


def fluxio_validate(name, email, p1, p2, key, need_password=True):
    from fluxio_license import fluxio_license_parse
    if not name.strip():
        return "Upišite ime."
    if "@" not in email or "." not in email.split("@")[-1]:
        return "Upišite ispravnu e-mail adresu."
    if need_password or p1:
        if p1 != p2:
            return "Lozinke se ne poklapaju."
        prob = fa.fluxio_password_problem(p1)
        if prob:
            return prob
    if key.strip():
        tier, info = fluxio_license_parse(email.strip(), key)
        if not tier:
            return f"Licencni ključ: {info} (ključ mora biti izdat za ovu e-mail adresu)"
    return ""


def fluxio_dlg_login(data, parent=None):
    s = fx["settings"]
    d, form, msg, btns = fluxio_dialog("Prijava", "Prijavite se svojim nalogom.", parent)
    email = QComboBox()
    email.setEditable(True)
    email.addItems([a["email"] for a in sorted(data["accounts"], key=lambda a: a.get("last_login") or "", reverse=True)])
    pw = fluxio_pw()
    remember = QCheckBox("Zapamti prijavu na ovom računaru")
    form.addRow("E-mail", email)
    form.addRow("Lozinka", pw)
    form.addRow("", remember)
    hint = QLabel("Zaboravljena lozinka: administrator ili developer može da postavi novu (Nalog → Upravljanje nalozima).")
    hint.setWordWrap(True)
    hint.setProperty("fxRole", "muted")
    form.addRow("", hint)
    ok, cancel = fluxio_btn("Prijavi se", "accent"), fluxio_btn("Izlaz" if parent is None else "Otkaži", "ghost")
    btns.addWidget(cancel)
    btns.addWidget(ok)
    cancel.clicked.connect(d.reject)
    ok.setDefault(True)
    pw.setFocus()

    def login():
        acc = fa.fluxio_find(data, email.currentText())
        if not acc or not fa.fluxio_check_password(pw.text(), acc["password"]):
            msg.setText("Pogrešan e-mail ili lozinka.")
            pw.selectAll()
            return
        s.setValue("accounts/remember", acc["id"] if remember.isChecked() else "")
        fluxio_login(acc, data)
        d.accept()

    ok.clicked.connect(login)
    pw.returnPressed.connect(login)
    return d.exec() == QDialog.DialogCode.Accepted


def fluxio_logout():
    """Odjava → prozor za prijavu; ako se ne prijavi, aplikacija se zatvara."""
    fx["settings"].setValue("accounts/remember", "")
    fx["account"] = None
    if not fluxio_dlg_login(fa.fluxio_accounts_load(), fx["win"]):
        fx["win"].close()


# ---------------------------------------------------------------------------
# Moj nalog / Upravljanje nalozima / Generator licenci
# ---------------------------------------------------------------------------

def fluxio_dlg_my_account(parent=None):
    data = fa.fluxio_accounts_load()
    acc = fa.fluxio_find(data, acc_id=(fx.get("account") or {}).get("id"))
    if not acc:
        QMessageBox.information(parent, "Nalog", "Niste prijavljeni.")
        return
    role = fa.FLUXIO_ROLES.get(fa.fluxio_effective_role(acc), "")
    d, form, msg, btns = fluxio_dialog("Moj nalog", f"{acc['email']} · {role} · napravljen {acc['created'][:10]}", parent)
    name = QLineEdit(acc["name"])
    key = QLineEdit(acc.get("license_key", ""))
    key.setPlaceholderText("FXSEO-… (vezan za e-mail naloga)")
    old, p1, p2 = fluxio_pw("samo za promenu lozinke"), fluxio_pw(), fluxio_pw()
    for label, w in (("Ime i prezime", name), ("Licencni ključ", key), ("Trenutna lozinka", old), ("Nova lozinka", p1),
                     ("Ponovite novu", p2)):
        form.addRow(label, w)
    ok, cancel = fluxio_btn("Sačuvaj", "accent"), fluxio_btn("Zatvori", "ghost")
    btns.addWidget(cancel)
    btns.addWidget(ok)
    cancel.clicked.connect(d.reject)

    def save():
        if p1.text() and not fa.fluxio_check_password(old.text(), acc["password"]):
            msg.setText("Trenutna lozinka nije tačna.")
            return
        prob = fluxio_validate(name.text(), acc["email"], p1.text(), p2.text(), key.text(), need_password=False)
        if prob:
            msg.setText(prob)
            return
        acc["name"] = name.text().strip()
        acc["license_key"] = key.text().strip().upper()
        if p1.text():
            acc["password"] = fa.fluxio_hash(p1.text())
        acc["sync"] = {"updated": __import__("time").time(), "pending": True}
        fa.fluxio_accounts_save(data)
        fluxio_login(acc, data)
        d.accept()

    ok.clicked.connect(save)
    d.exec()


def fluxio_dlg_accounts(parent=None):
    if not fa.fluxio_can(fx.get("account"), "manage_accounts"):
        QMessageBox.information(parent, "Nalozi", "Upravljanje nalozima je dostupno administratoru i developeru.")
        return
    data = fa.fluxio_accounts_load()
    d, form, msg, btns = fluxio_dialog("Upravljanje nalozima", "Nalozi na ovom računaru. Uloga „Developer“ se dobija "
                                       "samo developerskim licencnim ključem.", parent, 720)
    t = QTableWidget(0, 5)
    t.setHorizontalHeaderLabels(["Ime", "E-mail", "Uloga", "Licenca", "Poslednja prijava"])
    t.horizontalHeader().setStretchLastSection(True)
    t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.verticalHeader().setVisible(False)
    form.addRow(t)

    def fill():
        from fluxio_license import fluxio_license_parse
        t.setRowCount(len(data["accounts"]))
        for r, a in enumerate(data["accounts"]):
            tier, until = fluxio_license_parse(a["email"], a["license_key"]) if a.get("license_key") else (None, None)
            lic = f"{FLUXIO_TIERS[tier]['label']} do {until:%d.%m.%Y.}" if tier else "—"
            for c, v in enumerate((a["name"], a["email"], fa.FLUXIO_ROLES.get(fa.fluxio_effective_role(a), ""), lic,
                                   (a.get("last_login") or "")[:16].replace("T", " "))):
                it = QTableWidgetItem(v)
                it.setData(Qt.ItemDataRole.UserRole, a["id"])
                t.setItem(r, c, it)
        t.resizeColumnsToContents()

    def selected():
        r = t.currentRow()
        return fa.fluxio_find(data, acc_id=t.item(r, 0).data(Qt.ItemDataRole.UserRole)) if r >= 0 and t.item(r, 0) else None

    def add():
        dd, f2, m2, b2 = fluxio_dialog("Novi nalog", "", d)
        n, e, p1, p2 = QLineEdit(), QLineEdit(), fluxio_pw("najmanje 8 znakova"), fluxio_pw()
        role = QComboBox()
        role.addItems(["Korisnik", "Administrator"])
        for label, w in (("Ime i prezime", n), ("E-mail", e), ("Lozinka", p1), ("Ponovite lozinku", p2), ("Uloga", role)):
            f2.addRow(label, w)
        okb = fluxio_btn("Dodaj", "accent")
        b2.addWidget(okb)

        def go():
            prob = fluxio_validate(n.text(), e.text(), p1.text(), p2.text(), "")
            if prob or fa.fluxio_find(data, e.text()):
                m2.setText(prob or "Nalog sa ovom e-mail adresom već postoji.")
                return
            fa.fluxio_account_create(data, n.text(), e.text(), p1.text(), "admin" if role.currentIndex() else "user")
            fa.fluxio_accounts_save(data)
            dd.accept()
        okb.clicked.connect(go)
        if dd.exec():
            fill()

    def reset_pw():
        a = selected()
        if not a:
            return
        dd, f2, m2, b2 = fluxio_dialog("Nova lozinka", a["email"], d)
        p1, p2 = fluxio_pw(), fluxio_pw()
        f2.addRow("Nova lozinka", p1)
        f2.addRow("Ponovite", p2)
        okb = fluxio_btn("Postavi", "accent")
        b2.addWidget(okb)

        def go():
            prob = "Lozinke se ne poklapaju." if p1.text() != p2.text() else fa.fluxio_password_problem(p1.text())
            if prob:
                m2.setText(prob)
                return
            a["password"] = fa.fluxio_hash(p1.text())
            fa.fluxio_accounts_save(data)
            dd.accept()
        okb.clicked.connect(go)
        dd.exec()

    def toggle_role():
        a = selected()
        if not a or fa.fluxio_effective_role(a) == "developer":
            return
        if a["role"] == "admin" and sum(1 for x in data["accounts"] if x["role"] == "admin") == 1:
            msg.setText("Mora ostati bar jedan administrator.")
            return
        a["role"] = "user" if a["role"] == "admin" else "admin"
        fa.fluxio_accounts_save(data)
        fill()

    def delete():
        a = selected()
        if not a:
            return
        if a["id"] == (fx.get("account") or {}).get("id"):
            msg.setText("Ne možete obrisati nalog kojim ste prijavljeni.")
            return
        if a["role"] == "admin" and sum(1 for x in data["accounts"] if x["role"] == "admin") == 1:
            msg.setText("Mora ostati bar jedan administrator.")
            return
        if QMessageBox.question(d, "Brisanje naloga", f"Trajno obrisati nalog {a['email']}? Ovo se ne može vratiti.") \
                == QMessageBox.StandardButton.Yes:
            data["accounts"] = [x for x in data["accounts"] if x["id"] != a["id"]]
            fa.fluxio_accounts_save(data)
            fill()

    for text, slot in (("Novi nalog", add), ("Nova lozinka", reset_pw), ("Administrator / korisnik", toggle_role), ("Obriši", delete)):
        b = fluxio_btn(text, "ghost")
        b.clicked.connect(slot)
        btns.insertWidget(btns.count() - 1, b)
    close = fluxio_btn("Zatvori", "accent")
    close.clicked.connect(d.accept)
    btns.addWidget(close)
    fill()
    d.resize(760, 420)
    d.exec()


def fluxio_dlg_keygen(parent=None):
    """Generator licenci — samo za developer nalog (isto što radi tools/fluxio_keygen.py)."""
    if not fa.fluxio_can(fx.get("account"), "keygen"):
        QMessageBox.information(parent, "Generator licenci", "Dostupno samo developer nalogu.")
        return
    from fluxio_license import fluxio_license_key, fluxio_license_parse
    d, form, msg, btns = fluxio_dialog("Generator licenci", "Ključ se vezuje za e-mail kupca i važi do izabranog datuma.",
                                       parent, 520)
    email = QLineEdit()
    tier = QComboBox()
    tiers = [("pro", "Pro"), ("agency", "Agency"), ("developer", "Developer (pun pristup)")]
    tier.addItems([t[1] for t in tiers])
    days = QSpinBox()
    days.setRange(1, 3650)
    days.setValue(365)
    days.setSuffix(" dana")
    out = QLineEdit()
    out.setReadOnly(True)
    for label, w in (("E-mail kupca", email), ("Nivo", tier), ("Trajanje", days), ("Ključ", out)):
        form.addRow(label, w)
    gen, copy = fluxio_btn("Generiši", "accent"), fluxio_btn("Kopiraj", "ghost")
    btns.addWidget(copy)
    btns.addWidget(gen)

    def go():
        e = email.text().strip()
        if "@" not in e:
            msg.setText("Upišite e-mail kupca.")
            return
        k = fluxio_license_key(e, tiers[tier.currentIndex()][0], days.value())
        t, until = fluxio_license_parse(e, k)
        out.setText(k)
        msg.setStyleSheet("color:#12a06c")
        msg.setText(f"{FLUXIO_TIERS[t]['label']} za {e} — važi do {until:%d.%m.%Y.}")

    gen.clicked.connect(go)
    copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(f"{email.text().strip()}\t{out.text()}") if out.text() else None)
    d.exec()
