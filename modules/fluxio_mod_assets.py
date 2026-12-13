"""
fluxIO modul: Asseti
Svi resursi koje stranica koristi: CSS, JS, fontovi, slike, video, iframe, ikonice.
Izgled: ui/modules/assets.ui  ·  Logika tabele: fluxio_shared.fluxio_table_*
"""
from fluxio_shared import fluxio_table_render, fluxio_table_setup

KEY = "assets"
TITLE = "Asseti"
AREA = "right"


def fluxio_setup(w):
    fluxio_table_setup(w, KEY)


def fluxio_render(w):
    fluxio_table_render(w, KEY)
