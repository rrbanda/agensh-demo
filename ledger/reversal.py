"""Restatement entry. Replaces booked interest with the current convention for the whole period."""
from decimal import Decimal, ROUND_HALF_UP


def posted_interest_cents(account: dict) -> int:
    fresh = (
        Decimal(account["balance_cents"])
        * Decimal(account["annual_rate"])
        * account["period_days"]
        / Decimal(365)
    )
    return int(fresh.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
