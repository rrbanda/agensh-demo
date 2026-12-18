#!/bin/sh
# Post the worker's first direct message once its router is answering.
set -eu
echo "[kickoff] waiting for the router"
i=0
while ! wget -q -O /dev/null http://agensh-worker:8645/healthz; do
  i=$((i + 1))
  if [ "$i" -gt 60 ]; then
    echo "[kickoff] router did not become ready" >&2
    exit 1
  fi
  sleep 5
done

login=$(curl -fsS -D /tmp/headers -o /tmp/me.json -H 'Content-Type: application/json' \
  --data-binary @/kickoff/login.json \
  http://mattermost:8065/api/v4/users/login)
token=$(awk 'tolower($1)=="token:" {print $2}' /tmp/headers | tr -d '\r')
admin_id=$(python3 -c 'import json; print(json.load(open("/tmp/me.json"))["id"])')
worker_id=$(curl -fsS -H "Authorization: Bearer ${token}" \
  http://mattermost:8065/api/v4/users/username/agensh-worker1 | \
  python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
channel=$(curl -fsS -H "Authorization: Bearer ${token}" -H 'Content-Type: application/json' \
  -d "[\"${admin_id}\",\"${worker_id}\"]" \
  http://mattermost:8065/api/v4/channels/direct)
channel_id=$(printf '%s' "$channel" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
curl -fsS -H "Authorization: Bearer ${token}" -H 'Content-Type: application/json' \
  -d "{\"channel_id\":\"${channel_id}\",\"message\":$(python3 -c 'import json; print(json.dumps(open("/kickoff/message.txt").read()))')}" \
  http://mattermost:8065/api/v4/posts >/dev/null
echo "[kickoff] direct message posted"
