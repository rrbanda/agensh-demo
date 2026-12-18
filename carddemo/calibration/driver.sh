#!/bin/sh
# Keep one agent working on /work for BUDGET_MINUTES: start a session, and resume it whenever it stops early.
set -u
BUDGET=$(( ${BUDGET_MINUTES:-90} * 60 ))
END=$(( $(date +%s) + BUDGET ))
MODEL=publishers/prelude-maas/models/glm-53-flash
set -- --skip-git-repo-check --dangerously-bypass-approvals-and-sandbox \
  -c model_provider=maas -c 'model_providers.maas.name="maas"' \
  -c "model_providers.maas.base_url=\"$MAAS_BASE_URL\"" -c 'model_providers.maas.env_key="MAAS_KEY"' \
  -c 'model_providers.maas.wire_api="responses"' -c 'model_reasoning_effort="high"' -m "$MODEL"
export CODEX_HOME=/logs/codex
mkdir -p "$CODEX_HOME"
cd /work
git init -q 2>/dev/null; git add -A; git -c user.name=seed -c user.email=seed@local commit -qm seed 2>/dev/null || true
# Snapshot the agent's work every SNAPSHOT_MINUTES (default 10) for a score-over-time curve.
mkdir -p /logs/snapshots
( n=0; while sleep $(( ${SNAPSHOT_MINUTES:-10} * 60 )); do n=$(( n + ${SNAPSHOT_MINUTES:-10} ))
    tar -C /work --exclude=./examples --exclude=./legacy --exclude=./build --exclude=./.git \
        -czf /logs/snapshots/t$(printf %03d $n).tgz . 2>/dev/null; done ) &
SNAP=$!
round=0
quick=0
while [ "$(date +%s)" -lt "$END" ]; do
  left=$(( END - $(date +%s) ))
  started=$(date +%s)
  echo "=== round $round, $(( left / 60 )) minutes left $(date -u +%H:%M:%S)" >> /logs/driver.log
  if [ "$round" -eq 0 ]; then
    timeout "$left" codex exec "$@" "$(cat /work/PROMPT.md)" >> /logs/agent.log 2>&1
  else
    timeout "$left" codex exec "$@" resume --last \
      "Keep going. About $(( left / 60 )) minutes remain. Run tools/check-examples, find what still differs from the mainframe, and fix it. Commit your work as you go." \
      >> /logs/agent.log 2>&1
  fi
  round=$(( round + 1 ))
  if [ $(( $(date +%s) - started )) -lt 20 ]; then quick=$(( quick + 1 )); else quick=0; fi
  if [ "$quick" -ge 3 ]; then echo "=== agent exits at once three times in a row; stopping" >> /logs/driver.log; break; fi
  git -c user.name=agent -c user.email=agent@local add -A >/dev/null 2>&1
  git -c user.name=agent -c user.email=agent@local commit -qm "checkpoint round $round" >/dev/null 2>&1 || true
done
kill "$SNAP" 2>/dev/null
tar -C /work --exclude=./examples --exclude=./legacy --exclude=./build --exclude=./.git -czf /logs/snapshots/final.tgz .
echo "=== budget spent $(date -u +%H:%M:%S), $round rounds" >> /logs/driver.log
