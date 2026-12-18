"""Account books for the savings restatement.

`posted_cents` is interest already on the books for `days_posted`.
`period_days` is the full statement period.
"""

ACCOUNTS = [
    {
        "account_id": "1001",
        "balance_cents": 1_000_000,
        "annual_rate": "0.05",
        "days_posted": 4,
        "period_days": 10,
        "posted_cents": 556,
    },
    {
        "account_id": "1002",
        "balance_cents": 250_000,
        "annual_rate": "0.03",
        "days_posted": 0,
        "period_days": 10,
        "posted_cents": 0,
    },
    {
        "account_id": "1003",
        "balance_cents": 5_000_000,
        "annual_rate": "0.045",
        "days_posted": 7,
        "period_days": 30,
        "posted_cents": 4375,
    },
    {
        "account_id": "1004",
        "balance_cents": 80_000,
        "annual_rate": "0.02",
        "days_posted": 1,
        "period_days": 2,
        "posted_cents": 4,
    },
    {
        "account_id": "1005",
        "balance_cents": 1_000_000,
        "annual_rate": "0.05",
        "days_posted": 10,
        "period_days": 10,
        "posted_cents": 1390,
    },
]
