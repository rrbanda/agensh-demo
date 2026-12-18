"""Interest quoted when a savings account is opened.

Uses a 365-day year. Each day is rounded half-up so the quote does not
change during the day.
"""
from decimal import Decimal, ROUND_HALF_UP


def posted_interest_cents(account: dict) -> int:
    daily = (
        Decimal(account["balance_cents"]) * Decimal(account["annual_rate"]) / Decimal(365)
    ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    remaining = account["period_days"] - account["days_posted"]
    return int(account["posted_cents"]) + int(daily) * remaining
