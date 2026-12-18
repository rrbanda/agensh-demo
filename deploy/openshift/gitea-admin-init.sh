#!/bin/sh
# Create the Gitea admin once the server has written its config. Mirrors the
# Compose gitea-admin-init service: a random password first, then the real one
# through the API, and the one-shot token is deleted.
set -eu
cfg=/data/gitea/conf/app.ini
export GITEA_WORK_DIR=/data/gitea
export GITEA_CUSTOM=/data/gitea

echo "[admin-init] waiting for $cfg"
i=0
while [ ! -f "$cfg" ]; do
  i=$((i + 1))
  if [ "$i" -gt 90 ]; then
    echo "[admin-init] app.ini missing after 180s" >&2
    exit 1
  fi
  sleep 2
done

if gitea --config "$cfg" admin user list 2>/dev/null | awk 'NR>1 {print $2}' | grep -qx "$GITEA_ADMIN_USER"; then
  echo "[admin-init] admin user $GITEA_ADMIN_USER already exists; setting its password"
  gitea --config "$cfg" admin user change-password \
    --username "$GITEA_ADMIN_USER" \
    --password "$GITEA_ADMIN_PASSWORD" \
    --must-change-password=false
  exit 0
fi

echo "[admin-init] creating admin user $GITEA_ADMIN_USER"
gitea --config "$cfg" admin user create \
  --username "$GITEA_ADMIN_USER" \
  --random-password \
  --email "$GITEA_ADMIN_EMAIL" \
  --admin \
  --must-change-password=false >/dev/null

umask 077
secrets=$(mktemp -d)
trap 'rm -rf "$secrets"' EXIT
token=$(gitea --config "$cfg" admin user generate-access-token \
  --username "$GITEA_ADMIN_USER" \
  --token-name admin-init \
  --scopes write:admin \
  --raw)
printf 'header = "Authorization: token %s"\n' "$token" > "$secrets/auth"
escaped=$(printf '%s' "$GITEA_ADMIN_PASSWORD" | sed 's/[\\"]/\\&/g')
printf '{"login_name":"%s","source_id":0,"must_change_password":false,"password":"%s"}' \
  "$GITEA_ADMIN_USER" "$escaped" > "$secrets/body"
curl -fsS -K "$secrets/auth" -X PATCH -H 'Content-Type: application/json' \
  --data-binary "@$secrets/body" \
  "http://gitea:3000/api/v1/admin/users/$GITEA_ADMIN_USER" >/dev/null
printf 'user = "%s:%s"\n' "$GITEA_ADMIN_USER" "$escaped" > "$secrets/auth"
curl -fsS -K "$secrets/auth" -X DELETE \
  "http://gitea:3000/api/v1/users/$GITEA_ADMIN_USER/tokens/admin-init"
echo "[admin-init] done"
