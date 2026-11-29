from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Currency(StrEnum):
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"


class DomainModel(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True)


class Party(DomainModel):
    name: str = Field(min_length=1)
    address: str | None = None
    tax_id: str | None = None
    email: str | None = None


class LineItem(DomainModel):
    description: str
    quantity: Decimal
    unit_price: Decimal
    amount: Decimal
    tax_rate: Decimal | None = None


class Invoice(DomainModel):
    invoice_number: str = Field(min_length=1)
    issue_date: date
    due_date: date | None = None
    currency: Currency
    purchase_order: str | None = None
    supplier: Party
    customer: Party
    line_items: tuple[LineItem, ...] = Field(min_length=1)
    subtotal: Decimal
    discount: Decimal | None = None
    tax_rate: Decimal | None = None
    tax_total: Decimal
    total: Decimal

    @property
    def taxable_amount(self) -> Decimal:
        return self.subtotal - (self.discount or Decimal(0))
