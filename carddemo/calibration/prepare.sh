#!/bin/sh
# Stage the calibration image's build context and the agent's starting workspace under $CACHE.
#   prepare.sh CARDDEMO_CHECKOUT CACHE
set -eu
CD=$1; CACHE=$2; HERE=$(cd "$(dirname "$0")" && pwd); TASK=$(dirname "$HERE")
rm -rf "$CACHE/ctx" "$CACHE/workspace"
mkdir -p "$CACHE/ctx/carddemo-app" "$CACHE/ctx/calibration"
cp -R "$TASK/reference" "$CACHE/ctx/reference"
for d in cbl cpy jcl asm data proc; do cp -R "$CD/app/$d" "$CACHE/ctx/carddemo-app/$d"; done
cp "$HERE/driver.sh" "$CACHE/ctx/calibration/"
# Workspace: prompt, tools, legacy sources (programs, copybooks, jobs, sample data), examples.
cp -R "$HERE/workspace" "$CACHE/workspace"
mkdir -p "$CACHE/workspace/legacy/app" "$CACHE/workspace/examples"
for d in cbl cpy jcl asm proc; do cp -R "$CD/app/$d" "$CACHE/workspace/legacy/app/$d"; done
mkdir -p "$CACHE/workspace/legacy/app/data"; cp -R "$CD/app/data/ASCII" "$CACHE/workspace/legacy/app/data/ASCII"
cp "$CD/README.md" "$CD/LICENSE" "$CACHE/workspace/legacy/"
