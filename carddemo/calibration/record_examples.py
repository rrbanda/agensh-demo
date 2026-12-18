"""Write each example's expected/ outputs by running the original COBOL (inside the calibration image)."""
import json, pathlib, shutil, subprocess, sys
root = pathlib.Path(sys.argv[1])
for ex in sorted(p for p in root.iterdir() if p.is_dir()):
    p = json.loads((ex / "params.json").read_text())
    out = ex / "expected"
    subprocess.run(["python3", "/opt/reference/cycle.py", "/opt/reference/bin", str(ex / "input"), str(out),
                    "--date", p["date"], "--report-from", p["report_from"], "--report-to", p["report_to"]], check=True)
    shutil.rmtree(out / "sysout"); (out / "steps.json").unlink()
    print(ex.name, sorted(f.name for f in out.iterdir()))
