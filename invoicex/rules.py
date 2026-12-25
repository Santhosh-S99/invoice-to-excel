"""Extraction without an AI model: label-based rules.

Works on common invoice layouts ("Invoice No:", "Bill To:", "Subtotal", "Total", a line-item table).
It's the fallback when no Claude credential is set, and a baseline to compare Claude against.
"""

from __future__ import annotations

import re
from typing import List, Optional

from .models import Invoice, LineItem

NUM = r"-?[\d,]+(?:\.\d+)?"
TITLE_WORDS = re.compile(r"^\s*(tax\s+invoice|commercial\s+invoice|invoice)\b[:\s]*", re.I)
NUMBER_RE = re.compile(r"invoice\s*(?:no\.?|number|num\.?|#)\s*[:#]?\s*([A-Z0-9][A-Z0-9\-/_.]*)", re.I)
DATE_LABEL_RE = re.compile(r"^(?:invoice\s+date|issue\s+date|date(?:\s+of\s+issue)?)\s*[:#]?\s*(.+)$", re.I)
DUE_LABEL_RE = re.compile(r"^(?:due\s+date|payment\s+due|due)\s*[:#]?\s*(.+)$", re.I)
ITEM_RE = re.compile(rf"^(?P<desc>.+?)\s+(?P<qty>\d+(?:\.\d+)?)\s+(?P<price>{NUM})\s+(?P<amount>{NUM})\s*$")
CURRENCY_HINTS = [("INR", r"\bINR\b|₹|\bRs\.?"), ("USD", r"\bUSD\b|\$"), ("EUR", r"\bEUR\b|€"),
                  ("GBP", r"\bGBP\b|£"), ("AED", r"\bAED\b")]


def to_number(text: str) -> Optional[float]:
    found = re.findall(NUM, text.replace(" ", ""))
    if not found:
        return None
    try:
        return float(found[-1].replace(",", ""))
    except ValueError:
        return None


def _lines(text: str) -> List[str]:
    return [ln.strip() for ln in text.splitlines()]


def _vendor(lines: List[str]) -> str:
    for ln in lines:
        if not ln:
            continue
        rest = TITLE_WORDS.sub("", ln).strip()
        if rest:
            return rest
    return ""


def _bill_to(lines: List[str]) -> str:
    for i, ln in enumerate(lines):
        m = re.match(r"^(bill(?:ed)?\s+to|customer)\s*:?\s*(.*)$", ln, re.I)
        if not m:
            continue
        out = [m.group(2)] if m.group(2) else []
        for nxt in lines[i + 1:]:
            if not nxt:
                continue  # OCR often leaves blank lines inside an address
            if re.match(r"^(description|item|qty|ship\s+to|invoice|date|due|payment)\b", nxt, re.I):
                break
            out.append(nxt)
            if len(out) >= 3:
                break
        return ", ".join(out)
    return ""


def _labelled(lines: List[str], pattern: re.Pattern) -> str:
    for ln in lines:
        m = pattern.match(ln)
        if m:
            return m.group(1).strip()
    return ""


def _currency(text: str) -> str:
    for code, pattern in CURRENCY_HINTS:
        if re.search(pattern, text):
            return code
    return ""


def extract(text: str) -> Invoice:
    lines = _lines(text)
    inv = Invoice(vendor=_vendor(lines), bill_to=_bill_to(lines), currency=_currency(text))

    m = NUMBER_RE.search(text)
    if m:
        inv.invoice_number = m.group(1).rstrip(".")
    inv.due_date = _labelled(lines, DUE_LABEL_RE)
    inv.invoice_date = _labelled(lines, DATE_LABEL_RE)

    in_table = False
    for ln in lines:
        low = ln.lower()
        if re.match(r"^(description|item)\b", low):
            in_table = True
            continue
        if re.match(r"^sub\s*-?\s*total\b", low):
            inv.subtotal = to_number(ln)
            in_table = False
            continue
        if re.match(r"^(total|amount\s+due|grand\s+total|balance\s+due)\b", low):
            if inv.total is None:
                inv.total = to_number(ln)
            continue
        if re.search(r"\b(tax|gst|vat|igst|cgst|sgst)\b", low) and inv.subtotal is not None and inv.total is None:
            value = re.sub(r"\d+(?:\.\d+)?\s*%", "", ln)  # drop the rate before reading the amount
            amount = to_number(value)
            if amount is not None:
                inv.tax = round((inv.tax or 0) + amount, 2)
            continue
        if in_table:
            item = ITEM_RE.match(ln)
            if item:
                inv.line_items.append(LineItem(
                    description=item["desc"].strip(),
                    quantity=float(item["qty"]),
                    unit_price=to_number(item["price"]),
                    amount=to_number(item["amount"]),
                ))
    return inv
