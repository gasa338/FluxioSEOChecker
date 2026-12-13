"""
fluxIO modul: Paragrafi
Tekst paragrafa, dužina, broj reči i naslov pod kojim se nalazi.
Izgled: ui/modules/paragraphs.ui  ·  Logika tabele: fluxio_shared.fluxio_table_*
"""
from fluxio_shared import fluxio_table_render, fluxio_table_setup

KEY = "paragraphs"
TITLE = "Paragrafi"
AREA = "right"


def fluxio_setup(w):
    fluxio_table_setup(w, KEY)


def fluxio_render(w):
    fluxio_table_render(w, KEY)
