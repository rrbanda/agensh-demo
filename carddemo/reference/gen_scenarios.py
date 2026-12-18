"""Generate CardDemo nightly-batch scenarios: the hidden inputs the golden master is recorded on.

    python3 gen_scenarios.py OUT_DIR --count 250 --seed 20261218

Each scenario is a directory with the nine input data sets of app/data/ASCII (plus transact.txt, the
transactions already on file) and params.json (business date and report range). Values stay inside what
the COBOL defines: one card per account (CBACT04C reads the card xref through a unique alternate key on the
account), at most 10 transactions per card on file after the run (CBSTM03A holds 10 per card, OCCURS 10),
and at most 51 cards (OCCURS 51). Past those limits the COBOL overwrites storage, which no rebuild can match.

Every scenario mixes the cases each business rule needs: posting rejects 100 (unknown card), 102 (over
limit), 103 (expired) and 102 then 103; returns and payments; rate groups present, missing (DEFAULT
fallback), blank, misfiled in the ZIP field as in the CardDemo sample data, and ZEROAPR; negative balances;
transactions already on file inside and outside the report range. Bucket "extremes" adds values at the top
of their PICTURE (high-order truncation on ADD).

Out of scope: a day with no accounts at all. CBSTM03A then ends with a storage violation (it indexes its
statement table with nothing loaded), so there is no defined behavior to rebuild.
"""
import argparse
import json
import pathlib
import random

POS = "{ABCDEFGHI"
NEG = "}JKLMNOPQR"

TRANTYPE = [("01", "Purchase"), ("02", "Payment"), ("03", "Credit"), ("04", "Authorization"),
            ("05", "Refund"), ("06", "Reversal"), ("07", "Adjustment")]
TRANCATG = [("01", "0001", "Regular Sales Draft"), ("01", "0002", "Regular Cash Advance"),
            ("01", "0003", "Convenience Check Debit"), ("01", "0004", "ATM Cash Advance"),
            ("01", "0005", "Interest Amount"), ("02", "0001", "Cash payment"),
            ("02", "0002", "Electronic payment"), ("02", "0003", "Check payment"),
            ("03", "0001", "Credit to Account"), ("03", "0002", "Credit to Purchase balance"),
            ("03", "0003", "Credit to Cash balance"), ("04", "0001", "Zero dollar authorization"),
            ("04", "0002", "Online purchase authorization"), ("04", "0003", "Travel booking authorization"),
            ("05", "0001", "Refund credit"), ("06", "0001", "Fraud reversal"),
            ("06", "0002", "Non-fraud reversal"), ("07", "0001", "Sales draft credit adjustment")]
GROUPS = ["A000000000", "B000000000", "GOLD", "PLATINUM"]
FIRST = ["Immanuel", "Aniya", "Ward", "Mei", "Oluwaseun", "Priya", "Lars", "Camila", "Tomasz", "Aiko",
         "Mateo", "Fatima", "Noah", "Ingrid", "Kwame", "Sofia", "Ravi", "Elena", "Jun", "Amara"]
LAST = ["Kessler", "Von", "Jones", "Okafor", "Nakamura", "Silva", "Novak", "Haddad", "Larsen", "Reyes",
        "Iyer", "Brennan", "Moreau", "Kowalski", "Mensah", "Lindqvist", "Tanaka", "Costa", "Abara", "Vogel"]
STREETS = ["Nienow Cape", "Amaya Turnpike", "Deshaun Route", "Harbor Way", "Mill Lane", "Cedar Court"]
CITIES = [("Altenwerthshire", "NC"), ("New Orleans", "LA"), ("Port Hagatna", "GU"), ("Fidelshire", "TX"),
          ("Lake Ivy", "WA"), ("Brookfield", "WI")]
MERCHANTS = ["Abshire-Lowe", "Blick-Rippin", "Reichel Group", "Adams-Watsica", "Williamson Group",
             "Abbott-Gerlach", "DuBuque, Wuckert and Mraz", "Nitzsche, Nicolas and Lowe", "Harbor Fuel",
             "Corner Grocery", "Skyline Air", "Metro Transit"]


def zd(cents, digits):
    """Signed zoned decimal with the EBCDIC overpunch the ASCII data sets use ({ A-I positive, } J-R negative)."""
    neg = cents < 0
    s = str(abs(int(cents))).rjust(digits, "0")[-digits:]
    last = (NEG if neg else POS)[int(s[-1])]
    return s[:-1] + last


def ufield(value, width):
    return str(value).rjust(width, "0")[-width:]


def xfield(text, width):
    return str(text)[:width].ljust(width)


def money(rng, lo, hi):
    return rng.randint(int(lo * 100), int(hi * 100))


class Scenario:
    def __init__(self, rng, index, bucket):
        self.rng, self.index, self.bucket = rng, index, bucket
        year = 2022 + rng.randint(0, 3)
        month, day = rng.randint(1, 12), rng.randint(1, 28)
        self.date = f"{year}-{month:02d}-{day:02d}"
        self.accounts, self.cards, self.xref, self.custs = [], [], [], []
        self.tcatbal, self.daily, self.history = [], [], []
        self.discgrp = []
        self.used_ids = set()
        self.extreme = bucket == "extremes"

    def tran_id(self):
        while True:
            t = "0" * 6 + ufield(self.rng.randint(1, 9_999_999_999), 10)
            if t not in self.used_ids:
                self.used_ids.add(t)
                return t

    def ts(self, date):
        r = self.rng
        return f"{date} {r.randint(0, 23):02d}:{r.randint(0, 59):02d}:{r.randint(0, 59):02d}.000000"

    def shift(self, days):
        y, m, d = map(int, self.date.split("-"))
        from datetime import date, timedelta
        return (date(y, m, d) + timedelta(days=days)).isoformat()

    def build(self):
        r = self.rng
        n = r.randint(4, 30)
        self.build_discgrp()
        for i in range(n):
            self.add_account(i + 1)
        # Most report ranges cover tonight's postings; about one in twelve ends the day before (an empty
        # report is defined behavior too, but should not be a large share of the checks).
        lo = self.shift(-r.choice([7, 30, 90, 400]))
        hi = self.shift(-1 if r.random() < 0.08 else r.choice([0, 0, 1, 30]))
        self.report = (lo, hi)

    def build_discgrp(self):
        r = self.rng
        groups = r.sample(GROUPS, k=r.randint(1, len(GROUPS)))
        for g in ["DEFAULT"] + groups + ["ZEROAPR"]:
            for t, c, _ in TRANCATG:
                if g == "ZEROAPR":
                    rate = 0
                elif g == "DEFAULT":
                    rate = r.choice([0, 1500, 2500, 1899, 2999])
                else:
                    rate = r.choice([0, 999, 1299, 1500, 1899, 2499, 2999, 3600])
                if g not in ("DEFAULT", "ZEROAPR") and r.random() < 0.15:
                    continue  # a missing (group, type, category) row falls back to DEFAULT
                self.discgrp.append(xfield(g, 10) + t + c + zd(rate, 6))
        self.groups = groups

    def add_account(self, seq):
        r = self.rng
        acct = 10_000 * (self.index + 1) + seq
        cust = acct % 1_000_000_000
        card = "4" + ufield(r.randint(0, 10**15 - 1), 15)
        limit = money(r, 500, 25_000)
        if self.extreme and r.random() < 0.3:
            limit = 999_999_999_999
        open_d = self.shift(-r.randint(400, 4000))
        expired = r.random() < 0.12
        exp_d = self.shift(-r.randint(1, 60) if expired else r.randint(30, 2000))
        cyc_cr = money(r, 0, limit / 100 * 0.6)
        cyc_db = -money(r, 0, 300)
        if self.extreme and r.random() < 0.3:
            cyc_cr = 999_999_999_999 - r.randint(0, 5000)
        bal = money(r, -200, 5000)
        group = r.choice(self.groups + ["", "", "ZEROAPR", "NOSUCHGRP"])
        zip_ = ufield(r.randint(10000, 99999), 5)
        if r.random() < 0.2:
            # The CardDemo sample data stores the group id in the ZIP field and leaves the group blank.
            zip_, group = group or "A000000000", ""
        self.accounts.append(
            ufield(acct, 11) + r.choice("YYYYN") + zd(bal, 12) + zd(limit, 12) + zd(limit // 2, 12)
            + open_d + exp_d + exp_d + zd(cyc_cr, 12) + zd(cyc_db, 12) + xfield(zip_, 10) + xfield(group, 10))
        first, last = r.choice(FIRST), r.choice(LAST)
        middle = r.choice(FIRST + ["", ""])
        city, state = r.choice(CITIES)
        self.custs.append(
            ufield(cust, 9) + xfield(first, 25) + xfield(middle, 25) + xfield(last, 25)
            + xfield(f"{r.randint(1, 9999)} {r.choice(STREETS)}", 50) + xfield(r.choice(["", "Suite 180", "Apt. 802"]), 50)
            + xfield(city, 50) + state + "USA" + xfield(ufield(r.randint(10000, 99999), 5), 10)
            + xfield(f"({r.randint(200, 999)}){r.randint(100, 999)}-{r.randint(1000, 9999)}", 15) + xfield("", 15)
            + ufield(r.randint(100_000_000, 899_999_999), 9) + xfield(ufield(r.randint(0, 10**10), 20), 20)
            + self.shift(-r.randint(7000, 25000)) + ufield(r.randint(0, 10**10 - 1), 10) + "Y"
            + ufield(r.randint(300, 850), 3))
        self.cards.append(card + ufield(acct, 11) + ufield(r.randint(100, 999), 3)
                          + xfield(f"{first} {last}", 50) + exp_d + "Y")
        self.xref.append(card + ufield(cust, 9) + ufield(acct, 11))

        # At most 3 categories, 2 on file and 4 posted tonight, so that a card never passes 10 transactions.
        cats = r.sample([t for t in TRANCATG if t[1] != "0005"], k=r.randint(1, 3))
        for t, c, _ in cats[:2]:
            b = money(r, -300, 20_000)
            if self.extreme and r.random() < 0.3:
                b = 99_999_999_999 - r.randint(0, 10_000)
            self.tcatbal.append(ufield(acct, 11) + t + c + zd(b, 11))
        for _ in range(r.randint(0, 2)):
            when = self.shift(-r.randint(0, 500))
            self.history.append(self.tran(card, r.choice(cats), when, processed=True))
        for _ in range(r.randint(0, 4)):
            when = exp_d if r.random() < 0.1 else self.shift(-r.randint(0, 3))
            self.daily.append(self.tran(card, r.choice(cats), when, processed=False, limit=limit))
        if r.random() < 0.15:  # an unknown card: reject 100, never reaches a statement
            ghost = "5" + ufield(r.randint(0, 10**15 - 1), 15)
            self.daily.append(self.tran(ghost, r.choice(cats), self.date, processed=False))

    def tran(self, card, cat, when, processed, limit=None):
        r = self.rng
        t, c, _ = cat
        merchant = r.choice(MERCHANTS)
        if t in ("02", "03", "05"):
            amt = -money(r, 1, 900)
            desc = ("Return item at " if t == "03" else "Payment ") + merchant
        else:
            amt = money(r, 1, 1500)
            if limit and r.random() < 0.1:
                amt = min(limit + money(r, 1, 5000), 99_999_999_999)  # over the limit: reject 102
            desc = "Purchase at " + merchant
        if self.extreme and r.random() < 0.2:
            amt = 99_999_999_999 if amt > 0 else -99_999_999_999
        proc = self.ts(when) if processed else ""
        return (self.tran_id() + t + c + xfield(r.choice(["POS TERM", "OPERATOR", "ONLINE"]), 10)
                + xfield(desc, 100) + zd(amt, 11) + ufield(r.randint(1, 999_999_999), 9)
                + xfield(merchant, 50) + xfield(r.choice(CITIES)[0], 50) + xfield(ufield(r.randint(10000, 99999), 5), 10)
                + card + xfield(self.ts(when), 26) + xfield(proc, 26))

    def write(self, root):
        d = root / f"s{self.index:04d}"
        d.mkdir(parents=True, exist_ok=True)

        def put(name, lines, length):
            (d / name).write_text("".join(xfield(l, length) + "\n" for l in lines))

        put("acctdata.txt", sorted(self.accounts), 300)
        put("custdata.txt", sorted(self.custs), 500)
        put("carddata.txt", sorted(self.cards), 150)
        put("cardxref.txt", sorted(self.xref), 50)
        put("tcatbal.txt", sorted(self.tcatbal), 50)
        put("discgrp.txt", sorted(self.discgrp), 50)
        put("trantype.txt", [t + xfield(desc, 50) for t, desc in TRANTYPE], 60)
        put("trancatg.txt", [t + c + xfield(desc, 50) for t, c, desc in TRANCATG], 60)
        put("dailytran.txt", self.daily, 350)
        put("transact.txt", sorted(self.history), 350)
        (d / "params.json").write_text(json.dumps(
            {"date": self.date, "report_from": self.report[0], "report_to": self.report[1],
             "bucket": self.bucket}) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--count", type=int, default=250)
    ap.add_argument("--seed", type=int, default=20261218)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    root = pathlib.Path(a.out)
    buckets = ["mixed"] * 6 + ["extremes"]
    for i in range(a.count):
        bucket = buckets[i % len(buckets)]
        s = Scenario(random.Random(rng.random()), i, bucket)
        s.build()
        s.write(root)
    print(f"{a.count} scenarios in {root} (seed {a.seed})")


if __name__ == "__main__":
    main()
