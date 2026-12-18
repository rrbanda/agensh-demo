"""Record the golden master: run every scenario through the COBOL nightly cycle (inside the reference image).

    python3 record.py BIN SCENARIOS_DIR GOLDEN_DIR [--jobs 8]

GOLDEN_DIR/<scenario>/ receives the cycle's outputs (see cycle.py). A summary goes to GOLDEN_DIR/index.json.
"""
import argparse
import concurrent.futures
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def one(bin_dir, scen, golden):
    p = json.loads((scen / "params.json").read_text())
    out = golden / scen.name
    proc = subprocess.run([sys.executable, str(HERE / "cycle.py"), bin_dir, str(scen), str(out),
                           "--date", p["date"], "--report-from", p["report_from"], "--report-to", p["report_to"]],
                          capture_output=True, text=True)
    steps = json.loads((out / "steps.json").read_text()) if (out / "steps.json").exists() else {}
    return {"scenario": scen.name, "bucket": p.get("bucket"), "completed": steps.get("completed", False),
            "failed": steps.get("failed"), "stderr": proc.stderr[-400:] if proc.returncode else ""}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bin")
    ap.add_argument("scenarios")
    ap.add_argument("golden")
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    golden = pathlib.Path(a.golden)
    golden.mkdir(parents=True, exist_ok=True)
    scens = sorted(p for p in pathlib.Path(a.scenarios).iterdir() if (p / "params.json").exists())
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        results = list(pool.map(lambda s: one(a.bin, s, golden), scens))
    (golden / "index.json").write_text(json.dumps(results, indent=1) + "\n")
    done = sum(r["completed"] for r in results)
    print(f"{done}/{len(results)} scenarios completed")
    for r in results:
        if not r["completed"]:
            print(" ", r["scenario"], r["bucket"], r["failed"], r["stderr"][-200:])


if __name__ == "__main__":
    main()
