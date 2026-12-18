#!/bin/sh
# Stage the build context and build both images with podman (locally) or print the context for `oc start-build`.
#   build.sh CARDDEMO_CHECKOUT [CONTEXT_DIR]
set -eu
CD=$1; CTX=${2:-$(mktemp -d)}; HERE=$(cd "$(dirname "$0")" && pwd)
rm -rf "$CTX/reference" "$CTX/carddemo-app"; mkdir -p "$CTX/carddemo-app"
cp -R "$HERE/../reference" "$CTX/reference"
find "$CTX/reference" -name __pycache__ -prune -exec rm -rf {} +
for d in cbl cpy jcl asm proc; do cp -R "$CD/app/$d" "$CTX/carddemo-app/$d"; done
cp "$HERE/Containerfile.task" "$HERE/Containerfile.score" "$CTX/"
if command -v podman >/dev/null 2>&1 && [ "${NO_BUILD:-}" != 1 ]; then
  podman build -q -t carddemo-task:local -f "$CTX/Containerfile.task" "$CTX"
  podman build -q -t carddemo-score:local -f "$CTX/Containerfile.score" "$CTX"
fi
echo "context: $CTX"
