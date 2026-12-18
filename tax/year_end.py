"""Interest total used for tax reporting.

The tax day count includes the posting day as well as the days since the last posting.
"""
from decimal import Decimal, ROUND_HALF_UP


def posted_interest_cents(account: dict) -> int:
    remaining = account["period_days"] - account["days_posted"] + 1
    fresh = (
        Decimal(account["balance_cents"])
        * Decimal(account["annual_rate"])
        * remaining
        / Decimal(365)
    )
    posted = fresh.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(account["posted_cents"]) + int(posted)
