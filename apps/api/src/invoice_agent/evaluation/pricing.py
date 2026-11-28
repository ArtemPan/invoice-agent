from dataclasses import dataclass
from decimal import Decimal

from invoice_agent.llm.reader import TokenUsage

MILLION = Decimal(1_000_000)


@dataclass(frozen=True)
class ModelPrice:
    input_per_million: Decimal
    output_per_million: Decimal

    def cost(self, usage: TokenUsage) -> Decimal:
        return (
            Decimal(usage.input_tokens) * self.input_per_million
            + Decimal(usage.output_tokens) * self.output_per_million
        ) / MILLION


LIST_PRICES_USD: dict[str, ModelPrice] = {
    "gemini-3.5-flash-lite": ModelPrice(Decimal("0.30"), Decimal("2.50")),
    "gemini-3.5-flash": ModelPrice(Decimal("1.50"), Decimal("9.00")),
}


def price_for(model: str) -> ModelPrice | None:
    matches = [name for name in LIST_PRICES_USD if model.startswith(name)]
    return LIST_PRICES_USD[max(matches, key=len)] if matches else None
