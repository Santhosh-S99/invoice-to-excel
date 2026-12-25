from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    amount: Optional[float] = None


class Invoice(BaseModel):
    vendor: str = ""
    invoice_number: str = ""
    invoice_date: str = ""          # as printed on the invoice
    due_date: str = ""
    bill_to: str = ""
    currency: str = ""
    subtotal: Optional[float] = None
    tax: Optional[float] = None
    total: Optional[float] = None
    line_items: List[LineItem] = Field(default_factory=list)


class Flag(BaseModel):
    field: str
    message: str


class Result(BaseModel):
    file_name: str
    source: str                     # "text" (PDF text layer) or "ocr"
    method: str                     # "rules" or "claude"
    invoice: Invoice
    flags: List[Flag] = Field(default_factory=list)
    error: str = ""

    @property
    def needs_review(self) -> bool:
        return bool(self.flags or self.error)
