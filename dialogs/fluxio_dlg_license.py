"""fluxIO dijalog: Licenca — aktivacija, status i deaktivacija. Izgled: ui/dialogs/license.ui"""
from PyQt6.QtWidgets import QMessageBox

from fluxio_config import FLUXIO_BUY_URL, FLUXIO_PRICES, FLUXIO_TIERS
from fluxio_license import fluxio_license_remove, fluxio_license_save, fluxio_license_state
from fluxio_shared import fluxio_load_ui, fluxio_open_url, fluxio_th, fx


def fluxio_license_refresh():
    lic = fluxio_license_state(fx["settings"])
    if fx["header"]:
        fx["header"].lblLicense.setText(lic["label"])
        fx["header"].lblLicense.setProperty("fxState", "ok" if lic["licensed"] else "trial" if lic["tier"] == "trial" else "free")
        fx["header"].lblLicense.style().unpolish(fx["header"].lblLicense)
        fx["header"].lblLicense.style().polish(fx["header"].lblLicense)
    from fluxio_shared import fluxio_refresh
    fluxio_refresh(["home"])
    if fx.get("on_license"):
        fx["on_license"]()            # nalog u zaglavlju + kartica „Nadogradi“ u bočnom meniju
    return lic


def fluxio_tiers_html(current):
    fmt = lambda v: "∞" if v is None else (("✓" if v else "—") if isinstance(v, bool) else f"{v:,}".replace(",", "."))
    rows = [("Projekata", "projects"), ("URL-ova po analizi", "urls"), ("Monitoring URL-ova", "monitor_urls"),
            ("JS render stranica", "js_pages"), ("Ponude za klijente", "offer"), ("Izveštaj bez Fluxio potpisa", "white_label"),
            ("Šabloni projekata", "templates"), ("Ključne reči i sadržaj", "keywords"), ("Računara", "devices")]
    tiers = ["free", "pro", "agency"]
    head = "".join(f"<th style='padding:4px 10px;{'color:#ff6a3d' if t == current or (current == 'trial' and t == 'pro') else ''}'>"
                   f"{FLUXIO_TIERS[t]['label']}</th>" for t in tiers)
    body = "".join("<tr><td style='color:#677080;padding:3px 10px 3px 0'>" + label + "</td>"
                   + "".join(f"<td align='center' style='padding:3px 12px'>{fmt(FLUXIO_TIERS[t][k])}</td>" for t in tiers) + "</tr>" for label, k in rows)
    price = (f"<tr><td style='color:#677080'>Cena</td><td align='center'>besplatno</td><td align='center' style='padding:3px 12px'><b>{FLUXIO_PRICES['pro']}</b></td>"
             f"<td align='center' style='padding:3px 12px'><b>{FLUXIO_PRICES['agency']}</b></td></tr>")
    return f"<table cellspacing='0'><tr><th></th>{head}</tr>{body}{price}</table>"


def fluxio_dlg_license(parent=None):
    d = fluxio_load_ui("dialogs", "license.ui")
    d.setParent(parent or fx["win"], d.windowFlags())
    from PyQt6.QtCore import Qt
    d.lblDesc.setTextFormat(Qt.TextFormat.RichText)
    from PyQt6.QtWidgets import QSizePolicy
    d.lblState.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
    d.txtKey.setPlaceholderText("FXSEO-P261231-XXXXX-XXXXX-XXXXX-XXXXX")
    d.resize(620, 560)

    def show_state():
        lic = fluxio_license_state(fx["settings"])
        d.lblState.setText(lic["label"])
        d.txtEmail.setText(lic["email"])
        d.txtKey.setText(lic["key"])
        d.btnRemove.setEnabled(bool(lic["key"]))
        d.lblDesc.setText(fluxio_th(fluxio_tiers_html(lic["tier"]) + (f"<p style='color:#e0464c'>{lic['message']}</p>" if lic.get("message") else "")))

    def activate():
        ok, msg = fluxio_license_save(fx["settings"], d.txtEmail.text(), d.txtKey.text())
        if ok:
            from fluxio_accounts import fluxio_account_set_license
            fluxio_account_set_license(d.txtEmail.text(), d.txtKey.text())
            d.lblMsg.setText(fluxio_th(f"<span style='color:#12a06c'><b>{msg}. Hvala!</b></span>"))
            show_state()
            fluxio_license_refresh()
        else:
            d.lblMsg.setText(fluxio_th(f"<span style='color:#e0464c'><b>{msg}</b> Proverite da li ste uneli isti e-mail kao pri kupovini.</span>"))

    def remove():
        if QMessageBox.question(d, "Deaktiviraj", "Ukloniti licencu sa ovog računara?") == QMessageBox.StandardButton.Yes:
            fluxio_license_remove(fx["settings"])
            from fluxio_accounts import fluxio_account_set_license
            fluxio_account_set_license("", "")
            show_state()
            fluxio_license_refresh()
            d.lblMsg.setText("Licenca je uklonjena.")

    d.btnActivate.clicked.connect(activate)
    d.btnRemove.clicked.connect(remove)
    d.btnBuy.clicked.connect(lambda: fluxio_open_url(FLUXIO_BUY_URL))
    d.btnClose.clicked.connect(d.accept)
    show_state()
    d.exec()


def fluxio_license_remove_ask():
    if QMessageBox.question(fx["win"], "Deaktiviraj licencu", "Ukloniti licencu sa ovog računara?") == QMessageBox.StandardButton.Yes:
        fluxio_license_remove(fx["settings"])
        from fluxio_accounts import fluxio_account_set_license
        fluxio_account_set_license("", "")
        fluxio_license_refresh()
