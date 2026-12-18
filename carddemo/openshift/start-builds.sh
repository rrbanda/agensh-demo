#!/bin/sh
# Build the three CardDemo images on the cluster.
#   AGENSH_DIR=/path/to/Agensh start-builds.sh CARDDEMO_CHECKOUT
set -eu
CD=$1; HERE=$(cd "$(dirname "$0")" && pwd); NS=${NS:-agensh}
: "${AGENSH_DIR:?set AGENSH_DIR to an Agensh checkout}"
oc apply -n "$NS" -f "$HERE/builds.yaml"
CTX=$(mktemp -d)
NO_BUILD=1 sh "$HERE/../images/build.sh" "$CD" "$CTX" >/dev/null
oc start-build carddemo-task -n "$NS" --from-dir="$CTX" --follow --wait
oc start-build carddemo-score -n "$NS" --from-dir="$CTX" --follow --wait
# The worker image is built from the Agensh checkout (core/agent/Dockerfile and what it copies).
WCTX=$(mktemp -d)
( cd "$AGENSH_DIR" && git archive HEAD core ) | tar -C "$WCTX" -xf -
oc start-build carddemo-worker -n "$NS" --from-dir="$WCTX" --follow --wait
rm -rf "$CTX" "$WCTX"
