#!/bin/sh
# Copy the cleanroom workspace into Gitea, keep the reference binary out of git,
# and open issue #1 with the task brief. Run in two phases: extract, then publish.
set -eu
phase="${1:?phase}"

if [ "$phase" = extract ]; then
  mkdir -p /work/seed /data/bin
  cp -a /workspace/. /work/seed/
  if [ -f /work/seed/executable ]; then
    cp -a /work/seed/executable /data/bin/executable
    chmod 111 /data/bin/executable
    rm -f /work/seed/executable
    echo "[seed] reference binary stored outside the repo"
  else
    echo "[seed] WARN: cleanroom image has no /workspace/executable" >&2
  fi
  rm -rf /work/seed/.git
  python3 - <<'PY'
import json
from pathlib import Path
brief = Path("/brief/benchmark_brief.txt").read_text()
Path("/work/issue.json").write_text(json.dumps({
    "title": "Rebuild Pandoc from the reference program",
    "body": brief,
}))
PY
  echo "[seed] workspace extracted"
  exit 0
fi

cd /work/seed
token=$(tr -d '[:space:]' < /data/tokens/admin.token)
auth="Authorization: token ${token}"
git config --global --add safe.directory /work/seed
git config --global user.email chairman@agensh.local
git config --global user.name chairman
git init -b main
git add -A
if git diff --cached --quiet; then
  echo "[seed] workspace already committed"
else
  git commit -m "Seed the Pandoc cleanroom workspace"
fi
if git remote get-url origin >/dev/null 2>&1; then
  git remote set-url origin "http://gitea:3000/agensh/main.git"
else
  git remote add origin "http://gitea:3000/agensh/main.git"
fi
echo "[seed] pushing agensh/main"
git -c "http.extraHeader=${auth}" fetch origin main
parent=$(git rev-parse FETCH_HEAD)
tree=$(git rev-parse 'HEAD^{tree}')
seed=$(git commit-tree "$tree" -p "$parent" -m "Seed the Pandoc cleanroom workspace")
git -c "http.extraHeader=${auth}" push origin "$seed:main"
echo "[seed] pushed agensh/main"

code=$(curl -s -o /tmp/issue.json -w "%{http_code}" -H "$auth" \
  http://gitea:3000/api/v1/repos/agensh/main/issues/1 || true)
if [ "$code" = "200" ]; then
  echo "[seed] issue #1 already exists"
  exit 0
fi
curl -fsS -H "$auth" -H 'Content-Type: application/json' \
  --data-binary @/work/issue.json \
  http://gitea:3000/api/v1/repos/agensh/main/issues >/dev/null
echo "[seed] opened issue #1"
