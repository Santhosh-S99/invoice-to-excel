from pathlib import Path

import pytest
from openpyxl import load_workbook
import io

from invoicex import checks, rules
from invoicex.export import to_excel
from invoicex.models import Invoice, LineItem
from invoicex.pipeline import process_file

SAMPLES = Path(__file__).resolve().parent.parent / "sample_data" / "invoices"


@pytest.mark.parametrize("name,number,total,flag", [
    ("01_brightleaf_inr.pdf", "BL-2026-0412", 17298.80, False),
    ("02_cobalt_usd.pdf", "CC-10087", 3117.60, False),
    ("03_lumen_eur_mismatch.pdf", "LPS-5531", 787.80, True),
    ("02_cobalt_usd_scan.png", "CC-10087", 3117.60, False),
    ("03_lumen_eur_mismatch_scan.png", "LPS-5531", 787.80, True),
])
def test_samples(name, number, total, flag):
    r = process_file(SAMPLES / name, method="rules")
    assert r.invoice.invoice_number == number
    assert r.invoice.total == pytest.approx(total)
    assert r.needs_review == flag


def test_total_mismatch_is_flagged_not_fixed():
    inv = Invoice(vendor="V", invoice_number="1", invoice_date="2026-01-01",
                  subtotal=100, tax=18, total=120,
                  line_items=[LineItem(description="x", quantity=1, unit_price=100, amount=100)])
    flags = checks.check(inv)
    assert [f.field for f in flags] == ["total"]
    assert inv.total == 120


def test_missing_fields_flagged():
    fields = {f.field for f in checks.check(Invoice())}
    assert {"vendor", "invoice_number", "invoice_date", "total"} <= fields


def test_rate_is_not_read_as_tax_amount():
    inv = rules.extract("INVOICE\nAcme\nInvoice No: A1\nDate: 2026-01-01\nSubtotal 100.00\nGST 18% 18.00\nTotal 118.00")
    assert inv.tax == 18.00


def test_dates():
    assert checks.parse_date("12 Nov 2026") == "2026-11-12"
    assert checks.parse_date("28/10/2026") == "2026-10-28"
    assert checks.parse_date("soon") is None


def test_excel_marks_rows_for_review():
    results = [process_file(SAMPLES / n, method="rules") for n in ("01_brightleaf_inr.pdf", "03_lumen_eur_mismatch.pdf")]
    wb = load_workbook(io.BytesIO(to_excel(results)))
    ws = wb["Invoices"]
    assert ws["A2"].value == "OK" and ws["A3"].value == "Check"
    assert ws["K3"].fill.fgColor.rgb.endswith("FFF2CC")  # total cell highlighted
    assert wb["To review"].max_row == 2


def test_claude_mode_parses_structured_reply(monkeypatch):
    from invoicex import llm

    class Block:
        type = "text"
        text = ('{"vendor":"Acme","invoice_number":"A1","invoice_date":"1 Jan 2026","due_date":"",'
                '"bill_to":"B","currency":"USD","subtotal":100,"tax":0,"total":100,"line_items":[]}')

    class Resp:
        stop_reason = "end_turn"
        content = [Block()]

    class FakeClient:
        def __init__(self, **_):
            self.beta = self
            self.messages = self

        def create(self, **kwargs):
            assert kwargs["output_config"]["format"]["type"] == "json_schema"
            return Resp()

    monkeypatch.setattr(llm.anthropic, "Anthropic", FakeClient)
    inv = llm.extract("some invoice text")
    assert inv.vendor == "Acme" and inv.total == 100
