from pydantic import BaseModel, Field

from invoice_agent.invoices.statuses import DocumentKind

AMOUNT_HINT = "Plain number with a dot for decimals, no currency symbol or thousands separator, for example 1234.56."
DATE_HINT = "Date in ISO format YYYY-MM-DD."


class ExtractedParty(BaseModel):
    name: str | None = Field(default=None, description="Legal or trading name.")
    address: str | None = Field(default=None, description="Full postal address on one line.")
    tax_id: str | None = Field(default=None, description="VAT number, EIN or other tax identifier.")
    email: str | None = None


class ExtractedLineItem(BaseModel):
    description: str | None = None
    quantity: str | None = Field(default=None, description=AMOUNT_HINT)
    unit_price: str | None = Field(default=None, description=AMOUNT_HINT)
    amount: str | None = Field(default=None, description=f"Line total before tax. {AMOUNT_HINT}")
    tax_rate: str | None = Field(
        default=None,
        description="Tax rate printed on this line in percent, e.g. 20. Empty when the rate is only in the totals.",
    )


class ExtractedInvoice(BaseModel):
    invoice_number: str | None = None
    issue_date: str | None = Field(default=None, description=DATE_HINT)
    due_date: str | None = Field(default=None, description=DATE_HINT)
    currency: str | None = Field(default=None, description="ISO 4217 code: USD, EUR or GBP.")
    purchase_order: str | None = Field(default=None, description="Customer purchase order number, if shown.")
    supplier: ExtractedParty | None = Field(default=None, description="The company that issued the invoice.")
    customer: ExtractedParty | None = Field(default=None, description="The company being billed.")
    line_items: list[ExtractedLineItem] = Field(default_factory=list[ExtractedLineItem])
    subtotal: str | None = Field(
        default=None, description=f"Sum of the line amounts, before any discount and tax. {AMOUNT_HINT}"
    )
    discount: str | None = Field(
        default=None,
        description=(
            f"Discount on the whole invoice shown in the totals, as a positive amount. Empty when there is none. "
            f"{AMOUNT_HINT}"
        ),
    )
    tax_rate: str | None = Field(
        default=None,
        description="Tax rate printed in the totals in percent, e.g. 19. Empty when the totals show no rate.",
    )
    tax_total: str | None = Field(default=None, description=f"Total tax. {AMOUNT_HINT}")
    total: str | None = Field(default=None, description=f"Amount due including tax. {AMOUNT_HINT}")


class ReadPayload(BaseModel):
    kind: DocumentKind = Field(
        description="invoice for a bill requesting payment; credit_note; other for anything else."
    )
    invoice: ExtractedInvoice | None = Field(default=None, description="Filled only when kind is invoice.")
