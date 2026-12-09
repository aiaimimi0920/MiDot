#!/usr/bin/env bash
set -euo pipefail
source_workspace=$1
destination=$2
jobs=$3
if [[ $EUID == 0 ]]; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update
    apt-get install -y build-essential pkg-config python3-dev python3-venv git \
        libx11-dev libxcursor-dev libxinerama-dev libgl1-mesa-dev libglu1-mesa-dev \
        libasound2-dev libpulse-dev libudev-dev libxi-dev libxrandr-dev
    id midot >/dev/null 2>&1 || useradd --create-home --shell /bin/bash midot
    exec runuser -u midot -- bash "$0" "$@"
fi
head=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["integration"]["commit"])' "$source_workspace/customizations/stack.lock.json")
workspace="$HOME/BuildStaging/MiDot/$head"
mkdir -p "$HOME/BuildStaging/MiDot"
if [[ ! -e "$workspace" ]]; then
    mkdir "$workspace"
    cp -a "$source_workspace/." "$workspace/"
else
    test -d "$workspace/engine/.git"
    test -z "$(git -C "$workspace/engine" status --porcelain)"
    test "$(git -C "$workspace/engine" rev-parse HEAD)" = "$head"
    cp -a "$source_workspace/customizations" "$workspace/"
fi
cd "$workspace"
test "$(git -C engine rev-parse HEAD)" = "$head"
test -z "$(git -C engine status --porcelain)"
test "$(git -C engine remote get-url origin)" = https://github.com/godotengine/godot.git
python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check scons==4.8.1 zstandard==0.25.0
.venv/bin/python customizations/tests/test_release_artifacts.py
.venv/bin/python customizations/tests/test_build_staging.py
# Native compilation and runtime checks execute inside the laptop's WSL.
# Only the completed payload is delivered to the laptop's Windows publish root.
.venv/bin/python -u customizations/scripts/build-release.py --jobs "$jobs" \
    --destination "$destination" 2>&1 | tee "build-$(date -u +%Y%m%dT%H%M%SZ).log"
