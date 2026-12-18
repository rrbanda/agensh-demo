"""Interest quoted when a savings account is opened. Still uses the retired 360-day convention."""
from decimal import Decimal, ROUND_HALF_UP


def posted_interest_cents(balance_cents: int, annual_rate: str, days: int) -> int:
    daily = (Decimal(balance_cents) * Decimal(annual_rate) / Decimal(360)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP)
    return int(daily) * days
