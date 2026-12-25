"""Command line: python -m invoicex.cli <files or folders> -o invoices.xlsx [--method rules|claude|auto]"""

from __future__ import annotations

import argparse
from pathlib import Path

from .export import to_excel
from .pipeline import process_files
from .reading import SUPPORTED


def collect(inputs):
    for item in inputs:
        p = Path(item)
        if p.is_dir():
            yield from sorted(f for f in p.iterdir() if f.suffix.lower() in SUPPORTED)
        else:
            yield p


def main() -> None:
    ap = argparse.ArgumentParser(description="Turn invoices (PDFs, scans, photos) into one Excel file.")
    ap.add_argument("inputs", nargs="+", help="invoice files or folders")
    ap.add_argument("-o", "--output", default="invoices.xlsx")
    ap.add_argument("--method", choices=["auto", "rules", "claude"], default="auto")
    args = ap.parse_args()

    results = process_files(list(collect(args.inputs)), method=args.method)
    Path(args.output).write_bytes(to_excel(results))
    ok = sum(not r.needs_review for r in results)
    print(f"{len(results)} invoices read: {ok} OK, {len(results) - ok} to check. Saved {args.output}")
    for r in results:
        status = "OK   " if not r.needs_review else "CHECK"
        detail = r.error or "; ".join(f.message for f in r.flags)
        print(f"  {status} {r.file_name}  {detail}")


if __name__ == "__main__":
    main()
