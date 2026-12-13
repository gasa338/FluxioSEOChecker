"""fluxIO dijalog: O programu. Izgled: ui/dialogs/about.ui"""
from PyQt6.QtCore import PYQT_VERSION_STR, QT_VERSION_STR

from fluxio_config import (FLUXIO_APP_NAME, FLUXIO_BUILD_DATE, FLUXIO_COMPANY, FLUXIO_SUPPORT_EMAIL, FLUXIO_VERSION,
                           FLUXIO_WEBSITE)
from fluxio_license import fluxio_license_state
from fluxio_shared import fluxio_load_ui, fluxio_th, fx


def fluxio_dlg_about(parent=None):
    d = fluxio_load_ui("dialogs", "about.ui")
    d.setParent(parent or fx["win"], d.windowFlags())
    lic = fluxio_license_state(fx["settings"])
    d.lblAppName.setText(f"{FLUXIO_APP_NAME}")
    d.lblVersion.setText(f"Verzija {FLUXIO_VERSION} · build {FLUXIO_BUILD_DATE} · {lic['label']}")
    d.lblLinks.setText(f"<b>{FLUXIO_COMPANY}</b> · <a href='{FLUXIO_WEBSITE}'>{FLUXIO_WEBSITE.split('//')[-1]}</a> · "
                       f"<a href='mailto:{FLUXIO_SUPPORT_EMAIL}'>{FLUXIO_SUPPORT_EMAIL}</a>")
    d.txtCredits.setHtml(fluxio_th(f"""
<p>Desktop alat za tehničku SEO analizu sajtova bilo koje platforme — WordPress, Shopify, Joomla, Drupal,
Webflow, custom i JavaScript sajtovi.</p>
<p><b>Biblioteke otvorenog koda</b></p>
<ul>
<li>Qt {QT_VERSION_STR} / PyQt {PYQT_VERSION_STR} — GPL v3 / komercijalna licenca (Riverbank Computing)</li>
<li>requests — Apache 2.0</li><li>Beautiful Soup 4 — MIT</li><li>lxml — BSD</li>
<li>openpyxl — MIT</li><li>Pillow — HPND</li>
</ul>
<p style='color:#677080'>© {FLUXIO_BUILD_DATE[:4]} {FLUXIO_COMPANY}. Sva prava zadržana.</p>"""))
    d.btnClose.clicked.connect(d.accept)
    d.exec()
