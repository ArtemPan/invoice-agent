import random
import re
import unicodedata

from faker import Faker

from invoice_agent.invoices.models import Party
from invoice_factory.regions import Region

CUSTOMERS = (
    Party(name="Harbour Analytics Ltd", address="2 Dock Street, Bristol BS1 6QJ, United Kingdom"),
    Party(name="Kestrel Robotics Inc.", address="410 Mission Bay Blvd, San Francisco, CA 94158, USA"),
    Party(
        name="Lumen Health B.V.", address="Keizersgracht 210, 1016 DZ Amsterdam, Netherlands", tax_id="NL861204973B01"
    ),
    Party(name="Fjord & Pine Studio GmbH", address="Torstrasse 88, 10119 Berlin, Germany", tax_id="DE318275640"),
)


def email_slug(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", ascii_name.lower())[:24] or "supplier"


def make_supplier(rng: random.Random, region: Region) -> Party:
    fake = Faker(region.locale)
    fake.seed_instance(rng.randrange(2**32))
    name = fake.company()
    return Party(
        name=name,
        address=", ".join(fake.address().splitlines()),
        tax_id=region.tax_id(rng),
        email=f"accounts@{email_slug(name)}.example",
    )


def pick_customer(rng: random.Random) -> Party:
    return rng.choice(CUSTOMERS)
