"""Draw docs/cover.png (portfolio cover) and docs/output.png (what the Excel holds) from a real run."""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from invoicex.pipeline import process_file  # noqa: E402

BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BG, ACCENT, INK = (30, 27, 46), (245, 158, 11), (255, 255, 255)
YELLOW, GRID, HEAD = (255, 242, 204), (210, 214, 220), (221, 235, 247)
SAMPLES = ROOT / "sample_data" / "invoices"
FILES = ["01_brightleaf_inr_scan.png", "02_cobalt_usd_scan.png", "03_lumen_eur_mismatch_scan.png"]


def font(path, size):
    return ImageFont.truetype(path, size)


def table(rows, widths, row_h, f, fb, flagged_rows):
    w, h = sum(widths) + 1, row_h * len(rows) + 1
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    for r, row in enumerate(rows):
        y = r * row_h
        fill = HEAD if r == 0 else (YELLOW if r in flagged_rows else "white")
        d.rectangle((0, y, w - 1, y + row_h), fill=fill, outline=GRID)
        x = 0
        for c, (val, cw) in enumerate(zip(row, widths)):
            d.line((x, y, x, y + row_h), fill=GRID)
            text = str(val)
            fnt = fb if r == 0 else f
            while d.textlength(text, font=fnt) > cw - 16 and len(text) > 3:
                text = text[:-2] + "…" if not text.endswith("…") else text[:-2] + "…"
            d.text((x + 8, y + (row_h - fnt.size) // 2 - 2), text, font=fnt, fill=(20, 20, 20))
            x += cw
    return img


def main():
    results = [process_file(SAMPLES / f, "rules") for f in FILES]
    rows = [["Status", "Vendor", "Invoice no.", "Total"]]
    flagged = set()
    for i, r in enumerate(results, start=1):
        inv = r.invoice
        rows.append(["Check" if r.needs_review else "OK", inv.vendor, inv.invoice_number,
                     f"{inv.currency} {inv.total:,.2f}"])
        if r.needs_review:
            flagged.add(i)

    # Cover, 1600 x 1200
    W, H = 1600, 1200
    cover = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(cover)
    d.ellipse((1150, -300, 1900, 450), fill=tuple(int(a * 0.3 + b * 0.7) for a, b in zip(ACCENT, BG)))
    d.rectangle((90, 90, 108, 250), fill=ACCENT)
    d.text((140, 85), "Invoice to Excel", font=font(BOLD, 84), fill=INK)
    d.text((140, 190), "Scans and PDFs in, a checked spreadsheet out", font=font(REG, 44), fill=(209, 213, 219))

    scan = Image.open(SAMPLES / FILES[1]).convert("RGB")
    scan.thumbnail((470, 665))
    framed = Image.new("RGB", (scan.width + 16, scan.height + 16), (240, 240, 240))
    framed.paste(scan, (8, 8))
    framed = framed.rotate(3, expand=True, fillcolor=BG)
    cover.paste(framed, (90, 340))
    d.text((140, 1060), "Scanned invoice", font=font(REG, 30), fill=(209, 213, 219))

    ax = 630
    d.polygon([(ax, 640), (ax + 70, 640), (ax + 70, 610), (ax + 130, 670), (ax + 70, 730), (ax + 70, 700), (ax, 700)],
              fill=ACCENT)
    t = table(rows, [110, 270, 190, 200], 64, font(REG, 22), font(BOLD, 22), flagged)
    tx = 790
    cover.paste(t, (tx, 470))
    note_y = 470 + t.height + 30
    d.text((tx, note_y), "Every total is re-added in code.", font=font(REG, 30), fill=INK)
    d.text((tx, note_y + 45), "Anything that doesn't add up", font=font(REG, 30), fill=INK)
    d.text((tx, note_y + 90), "is marked for a person to check.", font=font(REG, 30), fill=INK)
    d.rectangle((tx, note_y + 150, tx + 40, note_y + 180), fill=YELLOW)
    d.text((tx + 55, note_y + 148), "= needs review", font=font(REG, 28), fill=(209, 213, 219))
    d.text((140, 1120), "Demo project  |  Santhosh Kumar S, AI/ML Engineer", font=font(BOLD, 30), fill=ACCENT)
    cover.save(ROOT / "docs" / "cover.png")

    # Output picture: invoices + review list
    all_results = [process_file(SAMPLES / f, "rules") for f in sorted(p.name for p in SAMPLES.iterdir())]
    rows2 = [["Status", "File", "Vendor", "Invoice no.", "Total", "Read from"]]
    flagged2 = set()
    for i, r in enumerate(all_results, start=1):
        inv = r.invoice
        rows2.append(["Check" if r.needs_review else "OK", r.file_name, inv.vendor, inv.invoice_number,
                      f"{inv.currency} {inv.total:,.2f}", "OCR" if r.source == "ocr" else "PDF text"])
        if r.needs_review:
            flagged2.add(i)
    t1 = table(rows2, [100, 330, 330, 160, 160, 120], 46, font(REG, 18), font(BOLD, 18), flagged2)
    review = [["File", "What to check"]] + [[r.file_name, f.message] for r in all_results for f in r.flags]
    t2 = table(review, [330, 870], 46, font(REG, 18), font(BOLD, 18), set())
    out = Image.new("RGB", (max(t1.width, t2.width) + 80, t1.height + t2.height + 220), (248, 249, 251))
    od = ImageDraw.Draw(out)
    od.text((40, 25), "Sheet: Invoices", font=font(BOLD, 24), fill=(30, 30, 30))
    out.paste(t1, (40, 65))
    y2 = 65 + t1.height + 40
    od.text((40, y2), "Sheet: To review", font=font(BOLD, 24), fill=(30, 30, 30))
    out.paste(t2, (40, y2 + 40))
    out.save(ROOT / "docs" / "output.png")
    print("saved docs/cover.png and docs/output.png")


if __name__ == "__main__":
    main()
