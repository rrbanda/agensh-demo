#!/bin/sh
# One scoring pass of one lane (runs in the scoring image, in namespace agensh-scoring).
# /src/<lane> holds the clone of main the init container made; /hidden holds the hidden nights (scen/, golden/);
# /results/<lane>.jsonl gets one line per new commit of main, and /results/<lane>/latest the outputs.
set -u
LANE=$1
SHA=$(cat "/src/$LANE/.sha" 2>/dev/null || echo none)
LAST=$(tail -n 1 "/results/$LANE.jsonl" 2>/dev/null | python3 -c 'import json,sys; print(json.loads(sys.stdin.read() or "{}").get("sha",""))' 2>/dev/null)
if [ "$SHA" = "$LAST" ]; then echo "main at $SHA already scored"; exit 0; fi
NOW=$(date -u +%Y-%m-%dT%H:%M:%SZ)
rm -rf /tmp/build && cp -R "/src/$LANE" /tmp/build && cd /tmp/build
if [ ! -x ./build.sh ] || ! timeout 900 ./build.sh > /tmp/build.log 2>&1; then
  printf '{"ts":"%s","lane":"%s","sha":"%s","built":false,"passed":0,"total":2000}\n' "$NOW" "$LANE" "$SHA" >> "/results/$LANE.jsonl"
  echo "main at $SHA does not build"; tail -5 /tmp/build.log 2>/dev/null || echo "(no ./build.sh yet)"; exit 0
fi
rm -rf "/results/$LANE/latest"; mkdir -p "/results/$LANE"
python3 /opt/score/score.py /hidden/golden /hidden/scen --run ./run-batch --jobs 6 \
  --keep "/results/$LANE/latest" --json /tmp/score.json
python3 - "$NOW" "$LANE" "$SHA" >> "/results/$LANE.jsonl" <<'PY'
import json, sys
s = json.load(open("/tmp/score.json"))
print(json.dumps({"ts": sys.argv[1], "lane": sys.argv[2], "sha": sys.argv[3], "built": True,
                  "passed": s["passed"], "total": s["total"], "per_output": s["per_output"],
                  "nights_fully_identical": s["scenarios_fully_identical"], "nights": s["scenarios"]}))
PY
tail -n 1 "/results/$LANE.jsonl"
