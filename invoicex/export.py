"""Excel output: one row per invoice, one row per line item, and a review list.
Cells that need a person's eye are filled yellow."""

from __future__ import annotations

import io
from typing import List

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .checks import parse_date
from .models import Result

YELLOW = PatternFill("solid", fgColor="FFF2CC")
HEADER_FILL = PatternFill("solid", fgColor="DDEBF7")
BOLD = Font(bold=True)

INVOICE_COLUMNS = [
    ("Status", None), ("File", None), ("Vendor", "vendor"), ("Invoice number", "invoice_number"),
    ("Invoice date", "invoice_date"), ("Due date", "due_date"), ("Bill to", "bill_to"),
    ("Currency", "currency"), ("Subtotal", "subtotal"), ("Tax", "tax"), ("Total", "total"),
    ("Line items", "line_items"), ("Read by", None), ("Notes", None),
]


def _style_sheet(ws, widths: List[int]) -> None:
    for cell in ws[1]:
        cell.font = BOLD
        cell.fill = HEADER_FILL
    ws.freeze_panes = "A2"
    for i, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width


def to_excel(results: List[Result]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Invoices"
    ws.append([name for name, _ in INVOICE_COLUMNS])
    for r in results:
        inv = r.invoice
        flagged = {f.field for f in r.flags}
        dates = {k: parse_date(getattr(inv, k)) or getattr(inv, k) for k in ("invoice_date", "due_date")}
        notes = r.error or "; ".join(f.message for f in r.flags)
        row = ["Check" if r.needs_review else "OK", r.file_name, inv.vendor, inv.invoice_number,
               dates["invoice_date"], dates["due_date"], inv.bill_to, inv.currency, inv.subtotal, inv.tax,
               inv.total, len(inv.line_items), f"{r.method} ({r.source})" if r.method else "", notes]
        ws.append(row)
        excel_row = ws.max_row
        for col, (_, field) in enumerate(INVOICE_COLUMNS, start=1):
            if (field and field in flagged) or (col == 1 and r.needs_review):
                ws.cell(excel_row, col).fill = YELLOW
        for col in (9, 10, 11):
            ws.cell(excel_row, col).number_format = "#,##0.00"
        ws.cell(excel_row, 14).alignment = Alignment(wrap_text=True, vertical="top")
    _style_sheet(ws, [9, 30, 32, 16, 13, 13, 40, 9, 12, 11, 12, 10, 14, 60])

    items = wb.create_sheet("Line items")
    items.append(["File", "Invoice number", "Line", "Description", "Quantity", "Unit price", "Amount", "Currency"])
    for r in results:
        line_flags = {f.message.split(":")[0] for f in r.flags if f.field == "line_items"}
        for i, it in enumerate(r.invoice.line_items, start=1):
            items.append([r.file_name, r.invoice.invoice_number, i, it.description, it.quantity,
                          it.unit_price, it.amount, r.invoice.currency])
            if f"Line {i}" in line_flags:
                for col in range(1, 9):
                    items.cell(items.max_row, col).fill = YELLOW
            for col in (6, 7):
                items.cell(items.max_row, col).number_format = "#,##0.00"
    _style_sheet(items, [30, 16, 6, 44, 10, 12, 12, 9])

    review = wb.create_sheet("To review")
    review.append(["File", "Field", "What to check"])
    for r in results:
        if r.error:
            review.append([r.file_name, "file", r.error])
        for f in r.flags:
            review.append([r.file_name, f.field, f.message])
    _style_sheet(review, [30, 16, 80])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
