#!/bin/sh
# Deploy (or update) Mission Control for the given lanes.  deploy.sh TEAM_LANE SOLO_LANE
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
oc -n agensh-scoring create configmap mission-control-app --from-file="$HERE/mission_control.py" \
  --from-file="$HERE/index.html" --dry-run=client -o yaml | oc apply -f -
oc apply -f "$HERE/mission-control.yaml"
oc -n agensh-scoring set env deploy/mission-control LANES="$1,$2"
oc -n agensh-scoring rollout restart deploy/mission-control
oc -n agensh-scoring rollout status deploy/mission-control --timeout=180s
echo "https://$(oc -n agensh-scoring get route mission-control -o jsonpath='{.spec.host}')"
