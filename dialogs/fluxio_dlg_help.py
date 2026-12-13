"""fluxIO dijalog: Korisničko uputstvo + FAQ. Sadržaj: dialogs/fluxio_help_content.py · Izgled: ui/dialogs/help.ui"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QListWidgetItem

from dialogs.fluxio_help_content import FLUXIO_HELP_CSS, FLUXIO_HELP_SECTIONS
from fluxio_config import FLUXIO_GUIDE_URL, FLUXIO_SUPPORT_URL
from fluxio_shared import fluxio_load_ui, fluxio_open_url, fluxio_th, fx


def fluxio_dlg_help(section="start", parent=None):
    d = fluxio_load_ui("dialogs", "help.ui")
    d.setParent(parent or fx["win"], d.windowFlags())
    html = FLUXIO_HELP_CSS + "".join(
        f"<a name='{sid}'></a><div class='section'><h3>{title}</h3>{body}</div>" for sid, title, body in FLUXIO_HELP_SECTIONS)
    d.txtContent.setHtml(fluxio_th(html))
    for sid, title, body in FLUXIO_HELP_SECTIONS:
        it = QListWidgetItem(title)
        it.setData(Qt.ItemDataRole.UserRole, sid)
        it.setData(Qt.ItemDataRole.UserRole + 1, (title + " " + body).lower())
        d.lstToc.addItem(it)

    def go(item):
        if item:
            d.txtContent.scrollToAnchor(item.data(Qt.ItemDataRole.UserRole))

    def search(text):
        q = text.strip().lower()
        for i in range(d.lstToc.count()):
            it = d.lstToc.item(i)
            it.setHidden(bool(q) and q not in it.data(Qt.ItemDataRole.UserRole + 1))
        if q:
            cursor = d.txtContent.textCursor()
            cursor.movePosition(cursor.MoveOperation.Start)
            d.txtContent.setTextCursor(cursor)
            d.txtContent.find(q)

    d.lstToc.currentItemChanged.connect(lambda cur, _: go(cur))
    d.txtSearch.textChanged.connect(search)
    d.btnOnline.clicked.connect(lambda: fluxio_open_url(FLUXIO_GUIDE_URL))
    d.btnSupport.clicked.connect(lambda: fluxio_open_url(FLUXIO_SUPPORT_URL))
    d.btnClose.clicked.connect(d.accept)
    d.show()
    for i in range(d.lstToc.count()):
        if d.lstToc.item(i).data(Qt.ItemDataRole.UserRole) == section:
            d.lstToc.setCurrentRow(i)
    d.exec()
