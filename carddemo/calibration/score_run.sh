#!/bin/sh
# Score every snapshot of a calibration run on the hidden suite, in the scoring image (JDK, no COBOL).
#   score_run.sh RUN_DIR GOLDEN_DIR SCENARIOS_DIR     -> RUN_DIR/scores.tsv  (snapshot, passed, total, scenarios)
set -eu
RUN=$1; GOLDEN=$2; SCEN=$3; TASK=$(cd "$(dirname "$0")/.." && pwd)
: > "$RUN/scores.tsv"
for snap in "$RUN"/logs/snapshots/*.tgz; do
  name=$(basename "$snap" .tgz)
  res=$(podman run --rm --network none -v "$snap":/snap.tgz:ro -v "$GOLDEN":/golden:ro -v "$SCEN":/scen:ro \
        -v "$TASK/reference":/ref:ro carddemo-score:local sh -c '
          mkdir -p /tmp/c && cd /tmp/c && tar -xzf /snap.tgz
          if [ ! -x ./build.sh ] || ! ./build.sh >/tmp/build.log 2>&1; then echo "build-failed 0 2000 0"; exit 0; fi
          python3 /ref/score.py /golden /scen --run ./run-batch --jobs 8 --json /tmp/s.json >/dev/null 2>&1 || true
          python3 -c "import json;s=json.load(open(\"/tmp/s.json\"));print(\"ok\",s[\"passed\"],s[\"total\"],s[\"scenarios_fully_identical\"])" 2>/dev/null || echo "score-failed 0 2000 0"')
  printf "%s\t%s\n" "$name" "$res" | tee -a "$RUN/scores.tsv"
done
