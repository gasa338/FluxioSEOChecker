"""
fluxIO modul: Svi meta tagovi
Kompletan popis <meta>, <link> i <title> tagova.
Izgled: ui/modules/all_meta.ui  ·  Logika tabele: fluxio_shared.fluxio_table_*
"""
from fluxio_shared import fluxio_table_render, fluxio_table_setup

KEY = "all_meta"
TITLE = "Svi meta tagovi"
AREA = "right"


def fluxio_setup(w):
    fluxio_table_setup(w, KEY)


def fluxio_render(w):
    fluxio_table_render(w, KEY)
