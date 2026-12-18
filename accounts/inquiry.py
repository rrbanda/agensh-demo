"""Balance inquiry.

Unposted days use a 365-day year. Half-up rounding happens once, when that
remainder is posted. Interest already on the books is kept.
"""
from decimal import Decimal, ROUND_HALF_UP


def posted_interest_cents(account: dict) -> int:
    remaining = account["period_days"] - account["days_posted"]
    if remaining < 0:
        remaining = 0
    fresh = (
        Decimal(account["balance_cents"])
        * Decimal(account["annual_rate"])
        * remaining
        / Decimal(365)
    )
    posted = fresh.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(account["posted_cents"]) + int(posted)
