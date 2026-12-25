# Invoice to Excel

Turn a pile of invoices (normal PDFs, scanned PDFs, phone photos) into one clean Excel file.
Every total is re-added in code, and anything that doesn't add up is marked yellow for a person to check.

![Cover](docs/cover.png)

All sample invoices, companies and people in this repository are fictional.

## What it does

1. **Reads the file.** A normal PDF is read from its own text layer. A scan or photo goes through
   OCR (Tesseract).
2. **Pulls out the fields.** Vendor, invoice number, dates, customer, currency, line items,
   subtotal, tax and total. Two ways to do this:
   - **Claude (AI):** reads any layout and returns the fields in a fixed JSON format
     (structured outputs), so the result always has the same shape.
   - **Rules (no AI):** label-based rules for common layouts. Works offline with no API key.
3. **Checks the numbers in code.** For every line, quantity × unit price = amount; the lines add up
   to the subtotal; subtotal + tax = total. Missing fields and unreadable dates are flagged too.
   Nothing is quietly "fixed": a wrong number is marked for review, not overwritten.
4. **Exports to Excel** with three sheets: *Invoices* (one row each), *Line items*, and *To review*
   (what to check and why). Flagged cells are filled yellow.

![Excel output](docs/output.png)

The sample run above shows the checks earning their keep: OCR misread "12" as "42" on one scan and
skipped a line on another, and one invoice was printed with a total 50 EUR too high. All three are
caught and listed under *To review*.

## Run it

Python 3.10 or newer, plus Tesseract for scans
(`sudo apt install tesseract-ocr` on Ubuntu, `brew install tesseract` on macOS,
or the Windows installer from the Tesseract project), and `pdftoppm` from Poppler.

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

streamlit run app.py                                     # web app
python -m invoicex.cli sample_data/invoices -o invoices.xlsx --method rules   # command line
pytest                                                   # tests
```

For Claude mode, sign in or set a key:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Optional settings: `INVOICE_MODEL` (default `claude-opus-5-6`; it needs 30-day data retention on
your Anthropic organization, so under zero data retention use `claude-opus-5-5`) and
`INVOICE_FALLBACKS=off` to turn off the server-side fallback that retries a declined request on
another model.

## Project layout

```
app.py                 Streamlit web app
invoicex/reading.py    PDF text layer or OCR
invoicex/rules.py      extraction without AI
invoicex/llm.py        extraction with Claude (JSON schema output)
invoicex/checks.py     arithmetic and completeness checks
invoicex/export.py     Excel with highlights and a review sheet
invoicex/cli.py        command line
scripts/               rebuild the sample invoices and the pictures
tests/                 pytest suite
```

## Adapting it for a real client

- Add the client's own fields (PO number, GSTIN, HSN codes, cost centre) to `models.py` and the schema.
- Send the page image to Claude alongside the OCR text for hard scans and handwriting.
- Write straight to Google Sheets, a database or accounting software instead of Excel.
- Run it on a folder or inbox on a schedule.

Built by Santhosh Kumar S, AI/ML engineer.
