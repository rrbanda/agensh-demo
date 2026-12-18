"""Interest figure returned by the mobile API. Still uses the 360-day convention."""
from decimal import Decimal, ROUND_HALF_UP


def posted_interest_cents(account: dict) -> int:
    daily = (
        Decimal(account["balance_cents"]) * Decimal(account["annual_rate"]) / Decimal(360)
    ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(daily) * account["period_days"]
