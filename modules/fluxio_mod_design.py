"""
fluxIO modul: Dizajn i kod
Napredna analiza tehničke realizacije po stranici i zbirno: CSS framework / page builder / JS, boje i pozadine,
tipografija (fontovi, skala, H1–H6), HTML vs. tekst, klase, CSS (pravila, !important, neiskorišćeno), kontrast.
Logika: fluxio_design.py · Izgled: ui/modules/design.ui
"""
from fluxio_design import FLUXIO_DESIGN_COLUMNS, fluxio_design_html_section, fluxio_design_rows, fluxio_design_site
from fluxio_shared import fluxio_pages, fluxio_table_bind, fluxio_table_refresh, fluxio_th, fx

KEY = "design"
TITLE = "Dizajn i kod"
AREA = "right"


def fluxio_site_pages():
    pages = fluxio_pages()
    if fx["selected"]:
        import fluxio_core as fc
        dom = fc.fluxio_base(fx["selected"])
        pages = [p for p in pages if fc.fluxio_base(p["url"]) == dom]
    return pages


def fluxio_setup(w):
    fluxio_table_bind(w.table, FLUXIO_DESIGN_COLUMNS, lambda: fluxio_rows(w), w.txtFilter, None, w.btnCsv, w.lblCount,
                      w.chkWrap, "dizajn-i-kod")
    w.splitDesign.setStretchFactor(0, 1)
    w.splitDesign.setStretchFactor(1, 0)
    w.splitDesign.setSizes([760, 440])
    w.btnRender.clicked.connect(lambda: fluxio_measure(w))
    w.rows = []


def fluxio_rows(w):
    w.rows = fluxio_design_rows(fluxio_site_pages())
    return w.rows


def fluxio_render(w):
    fluxio_table_refresh(w.table)
    pages = fluxio_site_pages()
    s = fluxio_design_site(pages)
    if not pages:
        w.txtDesignSite.setHtml(fluxio_th("<p style='color:#677080'>Pokrenite analizu da biste videli dizajn i kod sajta.</p>"))
        return
    css = ("body{font-family:'Segoe UI';font-size:9.5pt} h3{font-size:11pt;margin:14px 0 4px 0} p{margin:3px 0 6px 0} "
           "td{padding:4px 6px;border-bottom:1px solid #e4e7ec;vertical-align:top} .muted{color:#677080} .url{color:#3e63dd}")
    w.txtDesignSite.document().setDefaultStyleSheet(fluxio_th(css))
    head = (f"<h3>Ceo sajt — {s['pages']} stranica</h3><p class='muted'>" +
            ("Boje, fontovi i naslovi su izračunati u pregledaču." if s and s["rendered"] else
             "Vrednosti su iz CSS-a (deklarisane). Za stvarne veličine, boje i kontrast kliknite „Izmeri u pregledaču“.") + "</p>"
            if s else "")
    w.txtDesignSite.setHtml(fluxio_th(head + fluxio_design_html_section(s, swatch_cols=6)))


def fluxio_measure(w):
    """Isti JS render kao u Zbirnom pregledu (JS konzola) — dopunjuje izračunate stilove i kontrast."""
    from modules.fluxio_mod_summary import fluxio_run_js
    fluxio_run_js(fx["modules"]["summary"]["w"])
