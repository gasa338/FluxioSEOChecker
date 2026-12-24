"""
fluxIO systems — registar dock modula.
Redosled u listi = redosled tabova. Novi modul: napravite modules/fluxio_mod_x.py (KEY, TITLE, AREA,
fluxio_setup(w), opciono fluxio_render(w) i HIDDEN) + ui/modules/x.ui, pa ga dodajte ovde.
"""
from . import (fluxio_mod_findings, fluxio_mod_findpanel, fluxio_mod_all_meta, fluxio_mod_assets, fluxio_mod_charts, fluxio_mod_debug, fluxio_mod_design, fluxio_mod_details,
               fluxio_mod_headings, fluxio_mod_home, fluxio_mod_images, fluxio_mod_input, fluxio_mod_links, fluxio_mod_meta,
               fluxio_mod_monitor, fluxio_mod_overview, fluxio_mod_paragraphs, fluxio_mod_quality, fluxio_mod_report, fluxio_mod_robots,
               fluxio_mod_schema, fluxio_mod_sitemap, fluxio_mod_structure, fluxio_mod_summary, fluxio_mod_urls, fluxio_mod_vitals, fluxio_mod_pagespeed, fluxio_mod_keywords)

FLUXIO_MODULES = [
    fluxio_mod_input, fluxio_mod_urls,                                   # levo
    fluxio_mod_home, fluxio_mod_findings, fluxio_mod_keywords, fluxio_mod_findpanel, fluxio_mod_overview, fluxio_mod_quality, fluxio_mod_design, fluxio_mod_summary, fluxio_mod_sitemap, fluxio_mod_meta, fluxio_mod_structure, fluxio_mod_all_meta, fluxio_mod_headings,
    fluxio_mod_paragraphs, fluxio_mod_links, fluxio_mod_images, fluxio_mod_assets, fluxio_mod_robots,
    fluxio_mod_schema, fluxio_mod_pagespeed, fluxio_mod_vitals, fluxio_mod_monitor, fluxio_mod_charts, fluxio_mod_report,   # desno (tabovi)
    fluxio_mod_details, fluxio_mod_debug,                                # dole (Debug skriven)
]
