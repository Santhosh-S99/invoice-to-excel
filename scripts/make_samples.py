"""Build the sample invoices in sample_data/invoices.

Every company, person and address here is made up. Three layouts, three currencies,
each as a normal PDF and as a "scan" (a slightly tilted, noisy image) so OCR gets tested too.
One invoice has a total that doesn't add up, to show the review flag.

Run:  python scripts/make_samples.py
"""

from __future__ import annotations

import random
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageFilter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parent.parent / "sample_data" / "invoices"

INVOICES = [
    {
        "file": "01_brightleaf_inr",
        "title": "INVOICE",
        "vendor": "Brightleaf Office Supplies Pvt Ltd",
        "vendor_lines": ["14 Lakeview Road, Pune 411001", "GSTIN 27ABCDE1234F1Z5 (sample)"],
        "labels": ("Invoice No:", "Date:", "Due Date:"),
        "number": "BL-2026-0412", "date": "12 Nov 2026", "due": "12 Dec 2026",
        "bill_to": ["Northwind Learning Centre", "22 Park Street, Kolkata 700016"],
        "currency": "INR", "symbol": "INR ",
        "items": [("A4 copier paper (box of 5 reams)", 6, 1450.00),
                  ("Whiteboard markers, pack of 10", 12, 240.00),
                  ("Desk organiser, mesh", 8, 385.00)],
        "tax_label": "GST 18%", "tax_rate": 0.18,
    },
    {
        "file": "02_cobalt_usd",
        "title": "TAX INVOICE",
        "vendor": "Cobalt Cloud Consulting LLC",
        "vendor_lines": ["901 Harbor Ave, Suite 4, Portland OR 97201"],
        "labels": ("Invoice #", "Invoice Date", "Payment Due"),
        "number": "CC-10087", "date": "2026-11-03", "due": "2026-11-17",
        "bill_to": ["Maple & Finch Bakery", "45 Elm Street, Austin TX 78701"],
        "currency": "USD", "symbol": "$",
        "items": [("Cloud cost review (fixed fee)", 1, 1200.00),
                  ("Server migration support, hours", 14, 95.00),
                  ("Monitoring setup", 1, 350.00)],
        "tax_label": "Sales Tax 8.25%", "tax_rate": 0.0825,
    },
    {
        "file": "03_lumen_eur_mismatch",
        "title": "INVOICE",
        "vendor": "Lumen Print Studio GmbH",
        "vendor_lines": ["Hafenstrasse 12, 20457 Hamburg"],
        "labels": ("Invoice Number:", "Issue Date:", "Due:"),
        "number": "LPS-5531", "date": "28/10/2026", "due": "27/11/2026",
        "bill_to": ["Riverside Yoga Collective", "Via Roma 8, 20121 Milano"],
        "currency": "EUR", "symbol": "EUR ",
        "items": [("Flyers A5, 2000 pcs", 1, 310.00),
                  ("Posters A2, 50 pcs", 1, 145.00),
                  ("Design revisions, hours", 3, 55.00)],
        "tax_label": "VAT 19%", "tax_rate": 0.19,
        "total_typo": 50.00,  # printed total is 50 more than it should be
    },
]


def money(symbol: str, value: float) -> str:
    return f"{symbol}{value:,.2f}"


def draw(inv: dict, path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    w, h = A4
    y = h - 60
    c.setFont("Helvetica-Bold", 20)
    c.drawString(50, y, inv["title"])
    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(w - 50, y, inv["vendor"])
    c.setFont("Helvetica", 10)
    for i, line in enumerate(inv["vendor_lines"]):
        c.drawRightString(w - 50, y - 16 - 14 * i, line)

    y -= 70
    lab_no, lab_date, lab_due = inv["labels"]
    for label, value in ((lab_no, inv["number"]), (lab_date, inv["date"]), (lab_due, inv["due"])):
        c.setFont("Helvetica-Bold", 10)
        c.drawString(50, y, label)
        c.setFont("Helvetica", 10)
        c.drawString(160, y, value)
        y -= 16

    y -= 10
    c.setFont("Helvetica-Bold", 10)
    c.drawString(50, y, "Bill To:")
    c.setFont("Helvetica", 10)
    for line in inv["bill_to"]:
        y -= 14
        c.drawString(50, y, line)

    y -= 36
    cols = (50, 330, 400, 490)
    c.setFont("Helvetica-Bold", 10)
    for x, head in zip(cols, ("Description", "Qty", "Unit Price", "Amount")):
        c.drawString(x, y, head)
    c.line(50, y - 4, w - 50, y - 4)
    c.setFont("Helvetica", 10)
    subtotal = 0.0
    for desc, qty, price in inv["items"]:
        y -= 18
        amount = round(qty * price, 2)
        subtotal += amount
        c.drawString(cols[0], y, desc)
        c.drawString(cols[1], y, f"{qty:g}")
        c.drawString(cols[2], y, f"{price:,.2f}")
        c.drawString(cols[3], y, f"{amount:,.2f}")
    c.line(50, y - 8, w - 50, y - 8)

    tax = round(subtotal * inv["tax_rate"], 2)
    total = round(subtotal + tax + inv.get("total_typo", 0.0), 2)
    y -= 30
    for label, value, bold in (("Subtotal", subtotal, False), (inv["tax_label"], tax, False), ("Total", total, True)):
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 11 if bold else 10)
        c.drawString(360, y, label)
        c.drawRightString(w - 50, y, money(inv["symbol"], value))
        y -= 18

    c.setFont("Helvetica-Oblique", 8)
    c.drawString(50, 50, "Sample invoice for a software demo. All names and figures are fictional.")
    c.save()


def make_scan(pdf: Path, png_out: Path, pdf_out: Path, seed: int) -> None:
    rnd = random.Random(seed)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", "200", "-png", "-singlefile", str(pdf), f"{tmp}/p"], check=True)
        img = Image.open(f"{tmp}/p.png").convert("L")
    img = img.rotate(rnd.uniform(-1.2, 1.2), expand=True, fillcolor=255)
    px = img.load()
    for _ in range(img.width * img.height // 400):  # speckle noise
        x, y = rnd.randrange(img.width), rnd.randrange(img.height)
        px[x, y] = rnd.randrange(80, 200)
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    img.save(png_out)
    img.convert("RGB").save(pdf_out, "PDF", resolution=200)  # image-only PDF, no text layer


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for i, inv in enumerate(INVOICES):
        pdf = OUT / f"{inv['file']}.pdf"
        draw(inv, pdf)
        make_scan(pdf, OUT / f"{inv['file']}_scan.png", OUT / f"{inv['file']}_scan.pdf", seed=i)
    print(f"Wrote {len(list(OUT.iterdir()))} files to {OUT}")


if __name__ == "__main__":
    main()
