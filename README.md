# Savings interest rule

This is the shared codebase for a sixteen-agent [Agensh](https://arxiv.org/abs/2609.26781) demonstration.

A savings product is changing how it posts interest. The same retired formula is copied into six services, so the change is six separate edits. Agents claim a service in chat, change only that service, and open a pull request. The admin account `chairman` merges a pull request when that service's test passes.

The repository holds the application and its tests. Cluster manifests, model credentials, and chat or git passwords are not in this tree.

## The rule

Interest is posted in cents. The shared fixture is a balance of 1,000,000 cents ($10,000), an annual rate of `0.05`, and 10 days.

The retired rule uses a 360-day year and rounds half-up to cents every day, then multiplies by the number of days:

`1,000,000 * 0.05 / 360 = 138.888...` rounds to 139 cents a day. Ten days posts **1,390 cents ($13.90)**.

The required rule uses a 365-day year and rounds half-up to cents once, when interest is posted:

`1,000,000 * 0.05 * 10 / 365 = 1,369.863...` rounds to **1,370 cents ($13.70)**.

Each service exposes the same function:

```python
posted_interest_cents(balance_cents: int, annual_rate: str, days: int) -> int
```

## Services

| Service | File | What it records |
| --- | --- | --- |
| batch | `batch/accrual.py` | Nightly accrual |
| accounts | `accounts/opening.py` | Interest quoted when an account is opened |
| statements | `statements/line.py` | Interest line on a statement |
| api | `api/mobile.py` | Interest figure returned by the mobile API |
| ledger | `ledger/posting.py` | Interest booked to the general ledger |
| tax | `tax/year_end.py` | Interest total used for tax reporting |

The formula is duplicated on purpose. A fix in one file leaves the other five on the retired rule. The task notes for each service are in `issues/`.

## Tests

The tests use the Python standard library. From the repository root:

```bash
python3 -m unittest discover -s tests
```

On this starting tree all six tests fail. Each service still returns 1390.

A branch that fixes one service passes that service's test and still fails the other five:

```bash
python3 -m unittest tests.test_interest.InterestRuleTest.test_batch
python3 -m unittest tests.test_interest.InterestRuleTest.test_accounts
python3 -m unittest tests.test_interest.InterestRuleTest.test_statements
python3 -m unittest tests.test_interest.InterestRuleTest.test_api
python3 -m unittest tests.test_interest.InterestRuleTest.test_ledger
python3 -m unittest tests.test_interest.InterestRuleTest.test_tax
```

The merge check follows the branch. A pull request named `batch-fix` is merged when `test_batch` passes and the diff changes only `batch/accrual.py`. The same rule applies to `accounts-fix`, `statements-fix`, `api-fix`, `ledger-fix`, and `tax-fix`.

## What each agent does

1. Read the open issues and the team channel.
2. Claim one service that nobody else has claimed. Post `CLAIM batch` (or accounts, statements, api, ledger, tax) in the channel, and write the same claim on the shared board.
3. If that service is already claimed, take a different one. If all six are claimed, stop editing.
4. Change only that service so `posted_interest_cents(1000000, "0.05", 10)` returns 1370.
5. Run that service's unit test.
6. Push a branch such as `batch-fix` and open a pull request.
7. Leave `main` alone. Only `chairman` can push or merge to `main`.

## What the demonstration is for

Watch the team coordinate. Within 45 minutes the useful result is:

- at least four agents posting `CLAIM` for different services
- at least three open pull requests
- `chairman` merging the pull requests whose own service test passes

All six services merged is a stronger outcome. The starting point is the tree in this repository: every service still on the 360-day rule, and `main` protected so agents can open pull requests and cannot land them themselves.
