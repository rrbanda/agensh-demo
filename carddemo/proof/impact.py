"""Customer impact of a rebuild that differs from the mainframe: accounts whose balance, interest or
statement differs, and by how much money.

    python3 impact.py GOLDEN_DIR CANDIDATE_DIR [--json OUT]
"""
import argparse
import json
import pathlib

POS, NEG = "{ABCDEFGHI", "}JKLMNOPQR"


def zoned(field):
    """Signed zoned decimal (EBCDIC overpunch, as in the ASCII data sets) to an integer of cents."""
    field = field.strip()
    if not field:
        return 0
    last = field[-1]
    if last in POS:
        return int(field[:-1] + str(POS.index(last)))
    if last in NEG:
        return -int(field[:-1] + str(NEG.index(last)))
    return int(field)


def accounts(path):
    """ACCT-ID -> ACCT-CURR-BAL in cents (CVACT01Y: id 0-10, status 11, balance 12-23)."""
    out = {}
    for line in path.read_text(encoding="latin-1").splitlines():
        if line.strip():
            out[line[:11]] = zoned(line[12:24])
    return out


def interest(path):
    """Account (from TRAN-DESC 'Int. for a/c <id>') -> interest charged in cents (TRAN-AMT 132-142)."""
    out = {}
    for line in path.read_text(encoding="latin-1").splitlines():
        desc = line[32:132]
        if desc.startswith("Int. for a/c "):
            acct = desc[13:24]
            out[acct] = out.get(acct, 0) + zoned(line[132:143])
    return out


def statements(path):
    """Account -> the lines of its statement (CBSTM03A, 80-byte lines, 'Account ID         :<id>')."""
    out, current, acct = {}, [], None
    for line in path.read_text(encoding="latin-1").splitlines():
        if line.startswith("*****") and "START OF STATEMENT" in line:
            current, acct = [line], None
            continue
        current.append(line)
        if line.startswith("Account ID"):
            acct = line.split(":", 1)[1].strip()
        if "END OF STATEMENT" in line and acct:
            out[acct] = current
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("golden")
    ap.add_argument("candidate")
    ap.add_argument("--json")
    a = ap.parse_args()
    g_root, c_root = pathlib.Path(a.golden), pathlib.Path(a.candidate)
    days = sorted(p.name for p in g_root.iterdir() if (p / "acctdata.txt").exists())
    total_accts = wrong_bal = wrong_int = wrong_stmt = 0
    abs_cents = over = under = 0
    days_wrong = 0
    examples = []
    for d in days:
        gb, cb = accounts(g_root / d / "acctdata.txt"), accounts(c_root / d / "acctdata.txt")
        gi, ci = interest(g_root / d / "systran.txt"), interest(c_root / d / "systran.txt")
        gs, cs = statements(g_root / d / "statement.txt"), statements(c_root / d / "statement.txt")
        total_accts += len(gb)
        day_wrong = False
        for acct, bal in gb.items():
            diff = cb.get(acct, 0) - bal
            if diff:
                wrong_bal += 1
                abs_cents += abs(diff)
                over += diff > 0
                under += diff < 0
                day_wrong = True
                if len(examples) < 12:
                    examples.append({"day": d, "account": acct, "mainframe_cents": bal, "rebuild_cents": cb.get(acct)})
            if gi.get(acct, 0) != ci.get(acct, 0):
                wrong_int += 1
        for acct, lines in gs.items():
            if cs.get(acct) != lines:
                wrong_stmt += 1
        days_wrong += day_wrong
    report = {
        "days": len(days), "days_with_a_wrong_balance": days_wrong,
        "accounts": total_accts, "accounts_with_wrong_balance": wrong_bal,
        "overcharged": over, "undercharged": under,
        "accounts_with_wrong_interest": wrong_int, "statements_wrong": wrong_stmt,
        "absolute_error_cents": abs_cents, "examples": examples,
    }
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "examples"}, indent=1))
    for e in examples[:5]:
        print(e)


if __name__ == "__main__":
    main()
