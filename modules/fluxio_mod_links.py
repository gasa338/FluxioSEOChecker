"""
fluxIO modul: Linkovi
Interni / eksterni / kontakt linkovi, anchor tekst, rel, nofollow, target.
Izgled: ui/modules/links.ui  ·  Logika tabele: fluxio_shared.fluxio_table_*
"""
from fluxio_shared import fluxio_table_render, fluxio_table_setup

KEY = "links"
TITLE = "Linkovi"
AREA = "right"


def fluxio_setup(w):
    fluxio_table_setup(w, KEY)


def fluxio_render(w):
    fluxio_table_render(w, KEY)
