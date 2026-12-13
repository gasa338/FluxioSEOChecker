"""fluxIO systems — Excel izvoz: svaki tab = poseban list, stilizovano zaglavlje, zamrznut red, autofilter."""
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from fluxio_core import FLUXIO_STATUS_COLS, fluxio_level

FLUXIO_XL_HEAD_FILL = PatternFill("solid", fgColor="12151A")
FLUXIO_XL_HEAD_FONT = Font(bold=True, color="FFFFFF", name="Segoe UI", size=10)
FLUXIO_XL_HEAD_BORDER = Border(bottom=Side(style="medium", color="FF6A3D"))
FLUXIO_XL_LEVELS = {
    "success": (PatternFill("solid", fgColor="E6F6EF"), Font(color="12A06C", bold=True)),
    "warning": (PatternFill("solid", fgColor="FDF3DF"), Font(color="C98400", bold=True)),
    "error": (PatternFill("solid", fgColor="FDECEC"), Font(color="E0464C", bold=True)),
    "info": (PatternFill("solid", fgColor="EAEFFF"), Font(color="3E63DD", bold=True)),
}


def fluxio_xl_value(v):
    if isinstance(v, (int, float)) or v is None:
        return v
    s = ILLEGAL_CHARACTERS_RE.sub("", str(v))
    return s[:32000]


def fluxio_export_excel(path, sheets):
    """sheets = [(naziv_lista, kolone, redovi_kao_dict), ...]"""
    wb = Workbook()
    wb.remove(wb.active)
    for title, cols, rows in sheets:
        ws = wb.create_sheet(title[:31])
        ws.append(cols)
        for cell in ws[1]:
            cell.fill = FLUXIO_XL_HEAD_FILL
            cell.font = FLUXIO_XL_HEAD_FONT
            cell.border = FLUXIO_XL_HEAD_BORDER
            cell.alignment = Alignment(vertical="center")
        ws.row_dimensions[1].height = 24
        widths = [len(c) + 4 for c in cols]
        status_idx = [i for i, c in enumerate(cols) if c in FLUXIO_STATUS_COLS]
        for r_i, row in enumerate(rows, start=2):
            ws.append([fluxio_xl_value(row.get(c, "")) for c in cols])
            for i, c in enumerate(cols):
                widths[i] = max(widths[i], min(len(str(row.get(c, ""))), 70))
            for i in status_idx:
                lvl = fluxio_level(row.get(cols[i], ""), cols[i])
                if lvl:
                    fill, font = FLUXIO_XL_LEVELS[lvl]
                    cell = ws.cell(row=r_i, column=i + 1)
                    cell.fill, cell.font = fill, font
        for i, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(i)].width = max(10, min(w + 2, 72))
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{max(1, len(rows) + 1)}"
    wb.save(path)
