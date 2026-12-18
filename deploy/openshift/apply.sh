#!/bin/sh
# Apply the shared Agensh stack. Credentials are created once in the cluster
# and are not written into this repository.
#
# The stack's service code (database schemas, model proxy) comes from an Agensh checkout:
#   AGENSH_DIR=/path/to/Agensh UPSTREAM_TOKEN=... sh deploy/openshift/apply.sh
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
: "${AGENSH_DIR:?set AGENSH_DIR to an Agensh checkout (https://github.com/microsoft/Agensh)}"
cd "$AGENSH_DIR"
NS=agensh

oc create configmap mysql-init -n "$NS" \
  --from-file=01_events_schema.sql=core/docker/mysql-init/01_events_schema.sql \
  --from-file=02_mattermost_db.sql=core/docker/mysql-init/02_mattermost_db.sql \
  --from-file=03_board_schema.sql=core/docker/mysql-init/03_board_schema.sql \
  --dry-run=client -o yaml | oc apply -f -

oc create configmap proxy-source -n "$NS" \
  --from-file=model_proxy.py=core/proxy/model_proxy.py \
  --from-file=code_mode_limits.py=core/proxy/code_mode_limits.py \
  --from-file=usage_meter.py=core/proxy/usage_meter.py \
  --from-file=egress_filter.py=core/proxy/egress_filter.py \
  --dry-run=client -o yaml | oc apply -f -

# Model gateway. The proxy forwards to UPSTREAM_URL + the request path (/v1/responses),
# so UPSTREAM_URL is the bare origin, without /v1. The token comes from the environment
# only: export UPSTREAM_TOKEN before running this script.
UPSTREAM_URL="${UPSTREAM_URL:-https://enmaas-api.apps.ocp.fs49b.sandbox3881.opentlc.com}"
UPSTREAM_URL="${UPSTREAM_URL%/}"
UPSTREAM_URL="${UPSTREAM_URL%/v1}"

if ! oc get secret agensh-credentials -n "$NS" >/dev/null 2>&1; then
  : "${UPSTREAM_TOKEN:?export UPSTREAM_TOKEN (the model gateway key) before the first apply}"
  oc create secret generic agensh-credentials -n "$NS" \
    --from-literal=mysql-root-password="$(openssl rand -hex 24)" \
    --from-literal=mysql-password="$(openssl rand -hex 24)" \
    --from-literal=gitea-admin-password="$(openssl rand -hex 24)" \
    --from-literal=mattermost-admin-password="$(openssl rand -hex 24)" \
    --from-literal=secret-service-auth="$(openssl rand -hex 24)" \
    --from-literal=upstream-url="$UPSTREAM_URL" \
    --from-literal=upstream-token="$UPSTREAM_TOKEN"
elif [ -n "${UPSTREAM_TOKEN:-}" ]; then
  # Rotate the gateway in an existing secret without touching the generated passwords.
  oc patch secret agensh-credentials -n "$NS" --type merge -p "$(python3 -c '
import json, sys
print(json.dumps({"stringData": {"upstream-url": sys.argv[1], "upstream-token": sys.argv[2]}}))
' "$UPSTREAM_URL" "$UPSTREAM_TOKEN")"
  oc rollout restart deployment/egress-proxy -n "$NS" >/dev/null 2>&1 || true
  echo "updated model gateway in agensh-credentials"
fi

oc apply -k "$HERE"
echo "applied shared stack in $NS"
