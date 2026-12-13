"""
fluxIO modul: Meta pregled
Pregled svih stranica: status, indeksabilnost, title, description, canonical, platforma, težina.
Izgled: ui/modules/meta.ui  ·  Logika tabele: fluxio_shared.fluxio_table_*
"""
from fluxio_shared import fluxio_table_render, fluxio_table_setup

KEY = "meta"
TITLE = "Meta pregled"
AREA = "right"


def fluxio_setup(w):
    fluxio_table_setup(w, KEY)


def fluxio_render(w):
    fluxio_table_render(w, KEY)
