"""
fluxIO modul: H tagovi
H1–H6 hijerarhijski, razdvojeni po oblastima Header / Sadržaj / Footer.
Izgled: ui/modules/headings.ui  ·  Logika tabele: fluxio_shared.fluxio_table_*
"""
from fluxio_shared import fluxio_table_render, fluxio_table_setup

KEY = "headings"
TITLE = "H tagovi"
AREA = "right"


def fluxio_setup(w):
    fluxio_table_setup(w, KEY)


def fluxio_render(w):
    fluxio_table_render(w, KEY)
