"""Render the proof page: how a rebuild's nightly batch compares with the mainframe's, in customer terms.

    python3 proof.py GOLDEN_DIR CANDIDATE_DIR OUT.html [--title T] [--subtitle S] [--change "old" "new" "where"]

The same page serves both moments of the demo. Before: a one-word change shows what a cent costs.
Finale: the team's rebuild shows zero differences. Self-contained HTML, no scripts from the network.
"""
import argparse
import html
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "reference"))
from impact import accounts, interest, statements  # noqa: E402
from score import OUTPUTS, compare  # noqa: E402

LABELS = {
    "acctdata.txt": "Account balances", "tcatbal.txt": "Category balances", "transact.txt": "Transaction file",
    "dalyrejs.txt": "Rejected transactions", "systran.txt": "Interest postings", "statement.txt": "Statements (text)",
    "statement.html": "Statements (HTML)", "tranrept.txt": "Transaction report",
}

CSS = """
:root { --surface:#ffffff; --ink:#191919; --ink-2:#666666; --rule:#e6e6e6; --tile:#f6f6f6;
        --critical:#dc3c3d; --critical-bg:#fdecec; --good-text:#006c10; --good-bg:#e9f6eb; }
@media (prefers-color-scheme: dark) {
  :root { --surface:#191919; --ink:#efefef; --ink-2:#9c9c9c; --rule:#333333; --tile:#222222;
          --critical:#dc3c3d; --critical-bg:#3a1e1e; --good-text:#53c556; --good-bg:#1d2e1f; } }
* { box-sizing:border-box; }
body { margin:0; background:var(--surface); color:var(--ink);
       font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; }
main { max-width:1180px; margin:0 auto; padding:40px 28px 64px; }
h1 { font-size:34px; line-height:1.15; margin:0 0 8px; font-weight:650; }
.sub { color:var(--ink-2); font-size:17px; margin:0 0 28px; max-width:860px; }
h2 { font-size:18px; margin:40px 0 12px; font-weight:600; }
.tiles { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:12px; }
.tile { background:var(--tile); border-radius:10px; padding:16px 18px; }
.tile .label { color:var(--ink-2); font-size:13px; }
.tile .value { font-size:30px; font-weight:600; margin-top:4px; }
.tile .note { color:var(--ink-2); font-size:13px; margin-top:2px; }
.change { font:14px/1.6 ui-monospace,SFMono-Regular,Menlo,monospace; background:var(--tile);
          border-radius:10px; padding:14px 18px; overflow-x:auto; }
.change .del { color:var(--ink-2); text-decoration:line-through; }
.change .ins { color:var(--critical); font-weight:600; }
table { border-collapse:collapse; width:100%; font-size:14px; }
th, td { text-align:left; padding:8px 10px; border-bottom:1px solid var(--rule); }
th { color:var(--ink-2); font-weight:500; }
td.num { font-variant-numeric:tabular-nums; text-align:right; }
.badge { display:inline-block; font-size:12px; font-weight:600; padding:2px 8px; border-radius:999px; }
.badge.bad { background:var(--critical-bg); color:var(--critical); }
.badge.ok { background:var(--good-bg); color:var(--good-text); }
.pane { background:var(--tile); border-radius:10px; padding:12px 0; overflow-x:auto; }
.pane h3 { font-size:13px; color:var(--ink-2); font-weight:500; margin:0 16px 8px; }
pre { margin:0; font:13px/1.55 ui-monospace,SFMono-Regular,Menlo,monospace; }
pre span { display:flex; padding:0 16px 0 0; white-space:pre; }
pre span i { flex:0 0 96px; padding-right:14px; font-style:normal; color:var(--ink-2);
             font-family:system-ui,sans-serif; font-size:11px; text-align:right; align-self:center; }
pre span.mf { background:var(--tile); }
pre span.rb { background:var(--critical-bg); box-shadow:inset 3px 0 0 var(--critical); }
pre span.rb i { color:var(--critical); font-weight:700; }
.legend { color:var(--ink-2); font-size:13px; margin:8px 0 0; }
.legend b { color:var(--critical); }
.foot { color:var(--ink-2); font-size:13px; margin-top:36px; }
"""


def money(cents):
    return f"${abs(cents) / 100:,.2f}"


def collect(golden, candidate):
    days = sorted(p.name for p in golden.iterdir() if (p / "acctdata.txt").exists())
    per_output = {o: 0 for o in OUTPUTS}
    checks_ok = 0
    acct_total = acct_bad = over = under = stmt_total = stmt_bad = cents = 0
    example = None
    for d in days:
        for o in OUTPUTS:
            ok, _ = compare(golden / d / o, candidate / d / o, o)
            per_output[o] += ok
            checks_ok += ok
        gb, cb = accounts(golden / d / "acctdata.txt"), accounts(candidate / d / "acctdata.txt")
        gi, ci = interest(golden / d / "systran.txt"), interest(candidate / d / "systran.txt")
        gs, cs = statements(golden / d / "statement.txt"), statements(candidate / d / "statement.txt")
        acct_total += len(gb)
        stmt_total += len(gs)
        for acct, bal in gb.items():
            diff = cb.get(acct, 0) - bal
            if diff:
                acct_bad += 1
                cents += abs(diff)
                over += diff > 0
                under += diff < 0
        for acct, lines in gs.items():
            other = cs.get(acct)
            if other != lines:
                stmt_bad += 1
                if example is None and other and len(other) == len(lines):
                    example = {"day": d, "date": night_date(golden / d), "account": acct, "golden": lines, "candidate": other,
                               "interest": (gi.get(acct, 0), ci.get(acct, 0)),
                               "balance": (gb.get(acct, 0), cb.get(acct, 0))}
    return {"days": len(days), "checks_ok": checks_ok, "checks": len(days) * len(OUTPUTS),
            "per_output": per_output, "acct_total": acct_total, "acct_bad": acct_bad, "over": over,
            "under": under, "stmt_total": stmt_total, "stmt_bad": stmt_bad, "cents": cents, "example": example}


def night_date(day_dir):
    """The business date a golden night was recorded for (cycle.py's steps.json)."""
    try:
        return json.loads((day_dir / "steps.json").read_text())["date"]
    except (OSError, KeyError, ValueError):
        return day_dir.name


def tile(label, value, note=""):
    return (f'<div class="tile"><div class="label">{html.escape(label)}</div>'
            f'<div class="value">{html.escape(value)}</div><div class="note">{html.escape(note)}</div></div>')


def unified(golden, candidate):
    """One statement, full width. A line that differs is shown twice: the mainframe's, then the rebuild's."""
    rows = []
    for g, c in zip(golden, candidate):
        if g == c:
            rows.append(f'<span><i></i>{html.escape(g.rstrip())}</span>')
        else:
            rows.append(f'<span class="mf"><i>mainframe</i>{html.escape(g.rstrip())}</span>')
            rows.append(f'<span class="rb"><i>rebuild ≠</i>{html.escape(c.rstrip())}</span>')
    return f'<div class="pane"><pre>{"".join(rows)}</pre></div>'


def render(r, title, subtitle, change):
    identical = r["checks_ok"] == r["checks"]
    pct = 100 * r["acct_bad"] / max(1, r["acct_total"])
    tiles = [
        tile("Checks identical to the mainframe", f'{r["checks_ok"]:,} / {r["checks"]:,}',
             f'{r["days"]} nights of hidden data, 8 data sets each'),
        tile("Customers with a wrong balance", f'{r["acct_bad"]:,}',
             f'of {r["acct_total"]:,} ({pct:.0f}%)' if r["acct_bad"] else f'of {r["acct_total"]:,}'),
        tile("Overcharged", f'{r["over"]:,}', f'{r["under"]:,} undercharged'),
        tile("Statements wrong", f'{r["stmt_bad"]:,}', f'of {r["stmt_total"]:,} printed'),
        tile("Total money in error", money(r["cents"]),
             f'about {r["cents"] / max(1, r["acct_bad"]):.1f}¢ per affected customer' if r["acct_bad"] else "to the cent"),
    ]
    parts = [f"<h1>{html.escape(title)}</h1>", f'<p class="sub">{html.escape(subtitle)}</p>',
             f'<div class="tiles">{"".join(tiles)}</div>']
    if change:
        old, new, where = change
        parts.append("<h2>The change</h2>")
        parts.append(f'<div class="change">{html.escape(where)}<br>'
                     f'<span class="del">{html.escape(old)}</span><br>'
                     f'<span class="ins">{html.escape(new)}</span></div>')
    rows = "".join(
        f'<tr><td>{LABELS[o]}</td><td class="num">{r["per_output"][o]} / {r["days"]}</td><td>'
        + ('<span class="badge ok">✓ identical</span>' if r["per_output"][o] == r["days"]
           else f'<span class="badge bad">≠ wrong on {r["days"] - r["per_output"][o]} nights</span>')
        + "</td></tr>" for o in OUTPUTS)
    parts.append("<h2>Where it shows up</h2>")
    parts.append(f"<table><tr><th>Data set the batch writes</th><th>Nights identical</th><th></th></tr>{rows}</table>")
    ex = r["example"]
    if ex:
        gi, ci = ex["interest"]
        gb, cb = ex["balance"]
        parts.append(f'<h2>One customer\'s statement, night of {html.escape(ex["date"])}, account {html.escape(ex["account"])}</h2>')
        parts.append(f'<p class="sub">Interest charged: mainframe {money(gi)}, rebuild {money(ci)}. '
                     f'Balance: mainframe {money(gb)}, rebuild {money(cb)}.</p>')
        parts.append(unified(ex["golden"], ex["candidate"]))
        parts.append('<p class="legend">Lines marked <b>rebuild ≠</b> differ from the mainframe line above them.</p>')
    elif identical:
        parts.append('<h2>Every statement, every balance, every report line</h2>'
                     '<p class="sub"><span class="badge ok">✓ identical</span> No differences on any night.</p>')
    parts.append('<p class="foot">Mainframe outputs come from the original AWS CardDemo COBOL batch, compiled '
                 'with GnuCOBOL 3.2 and run on generated nights of data the rebuild never sees. Only the '
                 'fraction-of-a-second digits of two timestamps are not compared.</p>')
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>'
            f'<style>{CSS}</style></head><body><main>{"".join(parts)}</main></body></html>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("golden")
    ap.add_argument("candidate")
    ap.add_argument("out")
    ap.add_argument("--title", default="Is the rebuild identical to the mainframe?")
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--change", nargs=3, metavar=("OLD", "NEW", "WHERE"))
    ap.add_argument("--json")
    a = ap.parse_args()
    r = collect(pathlib.Path(a.golden), pathlib.Path(a.candidate))
    pathlib.Path(a.out).write_text(render(r, a.title, a.subtitle, a.change), encoding="utf-8")
    if a.json:
        slim = {k: v for k, v in r.items() if k != "example"}
        pathlib.Path(a.json).write_text(json.dumps(slim, indent=1) + "\n")
    print(f'{r["checks_ok"]}/{r["checks"]} checks, {r["acct_bad"]}/{r["acct_total"]} wrong balances -> {a.out}')


if __name__ == "__main__":
    main()
