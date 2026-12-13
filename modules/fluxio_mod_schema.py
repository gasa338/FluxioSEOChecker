"""
fluxIO modul: Schema
Schema.org — JSON-LD i Microdata, tipovi i obavezna polja.
Izgled: ui/modules/schema.ui  ·  Logika tabele: fluxio_shared.fluxio_table_*
"""
from fluxio_shared import fluxio_table_render, fluxio_table_setup

KEY = "schema"
TITLE = "Schema"
AREA = "right"


def fluxio_setup(w):
    fluxio_table_setup(w, KEY)


def fluxio_render(w):
    fluxio_table_render(w, KEY)
