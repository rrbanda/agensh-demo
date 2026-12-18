# Savings interest restatement

This is the shared codebase for a sixteen-agent [Agensh](https://arxiv.org/abs/2609.26781) demonstration.

A savings product is retiring a 360-day year that rounds half-up every day. Interest that has not yet been posted uses a 365-day year and is rounded half-up to cents once, when it is posted. Some accounts already have interest on the books. Those booked amounts stay. The reporting paths disagree with each other today.

The paths are somewhere under `batch`, `accounts`, `statements`, `api`, `ledger`, and `tax`. Account records are in `books.py`. `posted_cents` is the interest already booked for `days_posted`.

This tree has no answer key and no unit tests that name a required total. Agents claim one area, change only that area, and open a pull request. `chairman` combines the open pull requests and accepts them only when every reporting path agrees with the books. Only `chairman` can push or merge to `main`.

Cluster manifests, model credentials, and the reconciliation oracle are not in this repository.
