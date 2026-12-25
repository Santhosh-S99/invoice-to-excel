"""Invoice to Excel (Streamlit UI).

Run:  streamlit run app.py
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from invoicex import llm
from invoicex.export import to_excel
from invoicex.pipeline import process_file
from invoicex.reading import SUPPORTED

SAMPLES = Path(__file__).parent / "sample_data" / "invoices"

st.set_page_config(page_title="Invoice to Excel", page_icon="🧾", layout="wide")
st.title("🧾 Invoice to Excel")
st.caption("Upload invoices as PDFs, scans or phone photos. Get one clean spreadsheet back, "
           "with every total checked and anything doubtful marked for review.")

with st.sidebar:
    st.header("Settings")
    options = ["Claude (AI)", "Rules only (no AI)"] if llm.has_credentials() else ["Rules only (no AI)"]
    mode = st.radio("How to read the fields", options)
    if not llm.has_credentials():
        st.info("Add an Anthropic credential to read any invoice layout with Claude. "
                "Rules mode handles common layouts without an AI model.")
    use_samples = st.checkbox("Use the sample invoices", value=True)

uploads = st.file_uploader("Invoices", type=[s.lstrip(".") for s in SUPPORTED], accept_multiple_files=True)

if st.button("Read invoices", type="primary"):
    method = "claude" if mode.startswith("Claude") else "rules"
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for up in uploads or []:
            p = Path(tmp) / Path(up.name).name
            p.write_bytes(up.getvalue())
            paths.append(p)
        if use_samples and not paths:
            paths = sorted(f for f in SAMPLES.iterdir() if f.suffix.lower() in SUPPORTED)
        progress = st.progress(0.0)
        for i, p in enumerate(paths, start=1):
            results.append(process_file(p, method))
            progress.progress(i / len(paths), text=f"Read {i} of {len(paths)}")
    st.session_state["results"] = results

results = st.session_state.get("results")
if results:
    ok = sum(not r.needs_review for r in results)
    c1, c2, c3 = st.columns(3)
    c1.metric("Invoices read", len(results))
    c2.metric("All checks passed", ok)
    c3.metric("To review", len(results) - ok)

    table = pd.DataFrame([{
        "Status": "⚠️ Check" if r.needs_review else "✅ OK",
        "File": r.file_name,
        "Vendor": r.invoice.vendor,
        "Invoice no.": r.invoice.invoice_number,
        "Date": r.invoice.invoice_date,
        "Currency": r.invoice.currency,
        "Total": r.invoice.total,
        "Read from": "OCR" if r.source == "ocr" else "PDF text",
        "Notes": r.error or "; ".join(f.message for f in r.flags),
    } for r in results])
    st.dataframe(table, width="stretch", hide_index=True)

    for r in results:
        with st.expander(f"{'⚠️' if r.needs_review else '✅'} {r.file_name}"):
            inv = r.invoice
            st.write(f"**{inv.vendor}** · invoice {inv.invoice_number} · {inv.invoice_date} · bill to {inv.bill_to}")
            if inv.line_items:
                st.dataframe(pd.DataFrame([it.model_dump() for it in inv.line_items]), hide_index=True)
            st.write(f"Subtotal {inv.subtotal} · Tax {inv.tax} · **Total {inv.total} {inv.currency}**")
            for f in r.flags:
                st.warning(f.message)

    st.download_button("Download Excel", to_excel(results), file_name="invoices.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
