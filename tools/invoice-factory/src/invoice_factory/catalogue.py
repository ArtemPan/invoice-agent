from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class CatalogueItem:
    description: str
    min_price: Decimal
    max_price: Decimal
    max_quantity: int
    hourly: bool = False


def item(description: str, min_price: str, max_price: str, max_quantity: int, *, hourly: bool = False) -> CatalogueItem:
    return CatalogueItem(description, Decimal(min_price), Decimal(max_price), max_quantity, hourly)


INDUSTRIES: dict[str, tuple[CatalogueItem, ...]] = {
    "office": (
        item("Standing desk, 140 x 70 cm", "380", "520", 6),
        item("Ergonomic office chair", "189", "349", 10),
        item("Monitor arm, dual", "59", "95", 12),
        item("A4 copier paper, box of 5 reams", "21.50", "29.90", 40),
        item("Whiteboard markers, pack of 12", "8.40", "14.20", 30),
        item("Desk lamp, LED", "24", "48", 15),
        item("Cable management tray", "11.90", "19.50", 20),
        item("Filing cabinet, 3 drawers", "129", "210", 4),
    ),
    "print": (
        item("A5 flyers, 350gsm, double sided", "0.08", "0.16", 5000),
        item("Business cards, matt laminated", "0.04", "0.09", 2000),
        item("Roll-up banner 850 x 2000 mm", "69", "119", 5),
        item("A1 poster, satin", "9.50", "18", 50),
        item("Presentation folders with pocket", "0.85", "1.60", 500),
        item("Design proof and colour check", "35", "65", 2),
        item("Vinyl window graphics, per m2", "28", "46", 12),
    ),
    "it": (
        item("Backend development", "65", "110", 40, hourly=True),
        item("Frontend development", "60", "100", 40, hourly=True),
        item("Code review and QA", "55", "90", 16, hourly=True),
        item("Cloud hosting, monthly plan", "49", "240", 1),
        item("SSL certificate renewal", "39", "89", 2),
        item("Support retainer, monthly", "450", "900", 1),
        item("Database migration", "70", "120", 24, hourly=True),
    ),
    "catering": (
        item("Lunch buffet, per person", "14.50", "24", 60),
        item("Coffee and pastries, per person", "6.20", "9.80", 60),
        item("Fruit platter", "28", "45", 6),
        item("Still and sparkling water, case", "11", "17", 10),
        item("Event staff, per hour", "21", "32", 24, hourly=True),
        item("Equipment hire", "60", "150", 1),
    ),
    "logistics": (
        item("Pallet delivery, standard", "68", "120", 8),
        item("Same-day courier", "24", "55", 10),
        item("Warehouse storage, per pallet per week", "4.50", "8.75", 60),
        item("Packing materials", "35", "90", 3),
        item("Fuel surcharge", "12", "38", 1),
        item("Customs documentation", "45", "85", 3),
    ),
}
