"""Withholding base. Counts the posting day, and rounds half-up on every day."""
from decimal import Decimal, ROUND_HALF_UP


def posted_interest_cents(account: dict) -> int:
    remaining = account["period_days"] - account["days_posted"] + 1
    daily = (
        Decimal(account["balance_cents"]) * Decimal(account["annual_rate"]) / Decimal(365)
    ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(account["posted_cents"]) + int(daily) * remaining
