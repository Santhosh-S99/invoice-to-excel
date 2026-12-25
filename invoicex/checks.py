"""Checks done in code, after extraction. Anything doubtful is flagged for a person to look at,
never quietly "fixed"."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from .models import Flag, Invoice

TOLERANCE = 0.02  # money values may differ by rounding up to 2 cents/paise
DATE_FORMATS = ["%Y-%m-%d", "%d %b %Y", "%d %B %Y", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%Y",
                "%b %d, %Y", "%B %d, %Y", "%m/%d/%Y"]


def parse_date(text: str) -> Optional[str]:
    """ISO date (YYYY-MM-DD) for a printed date, or None. Day-first formats are tried before
    US month-first, so 03/04/2026 reads as 3 April; such dates are worth a glance."""
    text = (text or "").strip().rstrip(".")
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= TOLERANCE


def check(inv: Invoice) -> List[Flag]:
    flags: List[Flag] = []
    for field, label in (("vendor", "Vendor"), ("invoice_number", "Invoice number"),
                         ("invoice_date", "Invoice date"), ("total", "Total")):
        value = getattr(inv, field)
        if value in ("", None):
            flags.append(Flag(field=field, message=f"{label} not found"))

    for field in ("invoice_date", "due_date"):
        value = getattr(inv, field)
        if value and parse_date(value) is None:
            flags.append(Flag(field=field, message=f"Couldn't read the date '{value}'"))

    for i, item in enumerate(inv.line_items, start=1):
        if None not in (item.quantity, item.unit_price, item.amount):
            if not _close(item.quantity * item.unit_price, item.amount):
                flags.append(Flag(field="line_items",
                                  message=f"Line {i}: {item.quantity:g} x {item.unit_price:,.2f} is not {item.amount:,.2f}"))

    amounts = [it.amount for it in inv.line_items if it.amount is not None]
    if amounts and inv.subtotal is not None and not _close(sum(amounts), inv.subtotal):
        flags.append(Flag(field="subtotal",
                          message=f"Line items add up to {sum(amounts):,.2f}, but the subtotal says {inv.subtotal:,.2f}"))

    if None not in (inv.subtotal, inv.total):
        expected = inv.subtotal + (inv.tax or 0)
        if not _close(expected, inv.total):
            flags.append(Flag(field="total",
                              message=f"Subtotal + tax = {expected:,.2f}, but the total says {inv.total:,.2f}"))
    return flags
