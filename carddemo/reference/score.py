"""Score a rebuilt nightly batch against the golden master.

    python3 score.py GOLDEN_DIR SCENARIOS_DIR --run "CMD" [--jobs 8] [--json OUT]
    python3 score.py GOLDEN_DIR CANDIDATE_DIR            # outputs already produced, same layout as GOLDEN_DIR

With --run, CMD is the team's entry point, run once per scenario as
    CMD <scenario input dir> <output dir> --date D --report-from D --report-to D
and it must write the eight output data sets cycle.py writes (one record per line).

A check is one output data set of one scenario. It passes when every record equals the golden record, byte
for byte, after masking the only bytes the mainframe itself does not reproduce: the fraction of a second in
TRAN-ORIG-TS and TRAN-PROC-TS of a transaction record (set from the clock; the golden master pins the clock
to the second). 250 scenarios x 8 data sets = 2,000 checks.
"""
import argparse
import concurrent.futures
import json
import pathlib
import shlex
import subprocess
import tempfile

OUTPUTS = ["acctdata.txt", "tcatbal.txt", "transact.txt", "dalyrejs.txt", "systran.txt",
           "statement.txt", "statement.html", "tranrept.txt"]
# Fraction-of-second bytes in a CVTRA05Y record: TRAN-ORIG-TS at 278, TRAN-PROC-TS at 304, fraction at +20.
MASKS = {"transact.txt": [(298, 6), (324, 6)], "systran.txt": [(298, 6), (324, 6)]}


def masked(line, spans):
    b = bytearray(line)
    for off, n in spans:
        b[off:off + n] = b"#" * min(n, max(0, len(b) - off))
    return bytes(b)


def compare(golden_file, cand_file, name):
    if not cand_file.exists():
        return False, "missing"
    g = golden_file.read_bytes().split(b"\n")
    c = cand_file.read_bytes().split(b"\n")
    spans = MASKS.get(name, [])
    if len(g) != len(c):
        return False, f"{len(c) - 1} records, expected {len(g) - 1}"
    for i, (gl, cl) in enumerate(zip(g, c)):
        if masked(gl, spans) != masked(cl, spans):
            col = next((j for j in range(min(len(gl), len(cl))) if gl[j] != cl[j]), min(len(gl), len(cl)))
            return False, f"record {i + 1} differs at byte {col + 1}"
    return True, ""


def score_dir(golden, cand_root, scen_name):
    gdir, cdir = golden / scen_name, cand_root / scen_name
    results = {}
    for name in OUTPUTS:
        ok, why = compare(gdir / name, cdir / name, name)
        results[name] = {"pass": ok, "why": why}
    return results


def run_candidate(cmd, scen, out):
    p = json.loads((scen / "params.json").read_text())
    args = shlex.split(cmd) + [str(scen), str(out), "--date", p["date"],
                               "--report-from", p["report_from"], "--report-to", p["report_to"]]
    out.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=300)
        return proc.returncode, proc.stderr[-300:]
    except subprocess.TimeoutExpired:
        return -1, "timeout"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("golden")
    ap.add_argument("source", help="scenario inputs (with --run) or candidate outputs")
    ap.add_argument("--run", help="team entry point to run on each scenario")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--json")
    ap.add_argument("--keep", help="with --run: keep the candidate's outputs in this directory")
    a = ap.parse_args()
    golden = pathlib.Path(a.golden)
    index = json.loads((golden / "index.json").read_text())
    names = [r["scenario"] for r in index if r["completed"]]

    tmp = None
    if a.run:
        if a.keep:
            cand_root = pathlib.Path(a.keep)
            cand_root.mkdir(parents=True, exist_ok=True)
        else:
            tmp = tempfile.TemporaryDirectory()
            cand_root = pathlib.Path(tmp.name)
        scen_root = pathlib.Path(a.source)
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
            list(pool.map(lambda n: run_candidate(a.run, scen_root / n, cand_root / n), names))
    else:
        cand_root = pathlib.Path(a.source)

    per_scenario = {n: score_dir(golden, cand_root, n) for n in names}
    per_output = {o: sum(per_scenario[n][o]["pass"] for n in names) for o in OUTPUTS}
    passed = sum(per_output.values())
    total = len(names) * len(OUTPUTS)
    report = {"passed": passed, "total": total, "per_output": per_output,
              "scenarios_fully_identical": sum(all(v["pass"] for v in per_scenario[n].values()) for n in names),
              "scenarios": len(names), "per_scenario": per_scenario}
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(report, indent=1) + "\n")
    print(f"{passed}/{total} checks identical to the mainframe "
          f"({report['scenarios_fully_identical']}/{len(names)} scenarios fully identical)")
    for o in OUTPUTS:
        print(f"  {o:16} {per_output[o]}/{len(names)}")
    if tmp:
        tmp.cleanup()


if __name__ == "__main__":
    main()
