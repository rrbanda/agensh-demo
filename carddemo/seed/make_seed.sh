#!/bin/sh
# Build the team's starting repository: issue #1's text as README.md, the CardDemo sources, nights of
# example data with the mainframe's outputs (recorded in the task image), and the check tools.
#   make_seed.sh CARDDEMO_CHECKOUT EXAMPLE_SCENARIOS_DIR OUT_DIR
# EXAMPLE_SCENARIOS_DIR holds scenario directories (gen_scenarios.py, a seed other than the hidden one).
set -eu
CD=$1; EX=$2; OUT=$3; HERE=$(cd "$(dirname "$0")" && pwd)
rm -rf "$OUT"; mkdir -p "$OUT/legacy/app/data" "$OUT/examples" "$OUT/tools"
cp "$HERE/../pack/prompts/benchmark_brief.txt" "$OUT/README.md"
cp "$HERE/gitignore" "$OUT/.gitignore"
cp "$HERE/tools/check-examples" "$HERE/tools/compare.py" "$OUT/tools/"
for d in cbl cpy jcl asm proc; do cp -R "$CD/app/$d" "$OUT/legacy/app/$d"; done
cp -R "$CD/app/data/ASCII" "$OUT/legacy/app/data/ASCII"
cp "$CD/README.md" "$CD/LICENSE" "$OUT/legacy/"
[ -f "$CD/NOTICE" ] && cp "$CD/NOTICE" "$OUT/legacy/"
# CardDemo's own sample night, then the generated ones.
mkdir -p "$OUT/examples/carddemo-sample/input"
cp "$CD"/app/data/ASCII/*.txt "$OUT/examples/carddemo-sample/input/"
echo '{"date": "2022-07-18", "report_from": "2022-01-01", "report_to": "2022-12-31"}' \
  > "$OUT/examples/carddemo-sample/params.json"
for s in "$EX"/*/; do
  n=night-$(basename "$s"); mkdir -p "$OUT/examples/$n"
  cp -R "$s" "$OUT/examples/$n/input"; mv "$OUT/examples/$n/input/params.json" "$OUT/examples/$n/"
done
# The mainframe's outputs, recorded by the task image's run-cobol.
podman run --rm --network none -v "$OUT/examples:/ex" carddemo-task:local python3 -c '
import json, pathlib, shutil, subprocess
for ex in sorted(pathlib.Path("/ex").iterdir()):
    p = json.loads((ex / "params.json").read_text())
    subprocess.run(["run-cobol", str(ex / "input"), str(ex / "expected"), "--date", p["date"],
                    "--report-from", p["report_from"], "--report-to", p["report_to"]], check=True,
                   stdout=subprocess.DEVNULL)
    shutil.rmtree(ex / "expected" / "sysout"); (ex / "expected" / "steps.json").unlink()
'
python3 -c "import json,sys; print(json.dumps({'title': 'Move the CardDemo nightly batch off the mainframe', 'body': open(sys.argv[1]).read()}))" \
  "$OUT/README.md" > "$OUT/../$(basename "$OUT").issue1.json"
echo "seed: $OUT ($(find "$OUT" -type f | wc -l | tr -d ' ') files), issue #1: $OUT/../$(basename "$OUT").issue1.json"
