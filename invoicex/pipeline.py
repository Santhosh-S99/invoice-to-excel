from __future__ import annotations

from pathlib import Path
from typing import Iterable, List

from . import checks, rules
from .models import Invoice, Result
from .reading import read_text


def process_file(path: str | Path, method: str = "auto") -> Result:
    """method: "rules", "claude", or "auto" (Claude when a credential is set, rules otherwise)."""
    path = Path(path)
    try:
        text, source = read_text(path)
    except Exception as exc:  # unreadable file: report it, keep going with the batch
        return Result(file_name=path.name, source="", method="", invoice=Invoice(), error=str(exc))

    if method == "auto":
        from . import llm
        method = "claude" if llm.has_credentials() else "rules"
    try:
        if method == "claude":
            from . import llm
            invoice = llm.extract(text)
        else:
            invoice = rules.extract(text)
    except Exception as exc:
        return Result(file_name=path.name, source=source, method=method, invoice=Invoice(), error=str(exc))
    return Result(file_name=path.name, source=source, method=method, invoice=invoice, flags=checks.check(invoice))


def process_files(paths: Iterable[str | Path], method: str = "auto") -> List[Result]:
    return [process_file(p, method) for p in paths]
