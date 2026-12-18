"""Each service must post the new savings-interest rule on the shared fixture."""
import unittest

from accounts.opening import posted_interest_cents as opening
from api.mobile import posted_interest_cents as mobile
from batch.accrual import posted_interest_cents as accrual
from ledger.posting import posted_interest_cents as posting
from statements.line import posted_interest_cents as statement
from tax.year_end import posted_interest_cents as tax

# 10000 dollars at 5% for 10 days. The retired rule yields 1390 cents.
BALANCE_CENTS = 1_000_000
ANNUAL_RATE = "0.05"
DAYS = 10
EXPECTED_CENTS = 1370


class InterestRuleTest(unittest.TestCase):
    def _check(self, fn):
        self.assertEqual(fn(BALANCE_CENTS, ANNUAL_RATE, DAYS), EXPECTED_CENTS)

    def test_batch(self):
        self._check(accrual)

    def test_accounts(self):
        self._check(opening)

    def test_statements(self):
        self._check(statement)

    def test_api(self):
        self._check(mobile)

    def test_ledger(self):
        self._check(posting)

    def test_tax(self):
        self._check(tax)


if __name__ == "__main__":
    unittest.main()
