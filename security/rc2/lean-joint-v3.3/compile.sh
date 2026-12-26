#!/usr/bin/env bash
# Called only from an empty build directory populated with checked sources.
set -euo pipefail
ulimit -s 65536
export LEAN_PATH="$PWD"
lean_bin=$1
mod=$2
test ! -e "$mod.olean"
"$lean_bin" -j2 -s65536 -o "$mod.olean" "./$mod.lean"
test -s "$mod.olean"
"$lean_bin" -j2 -s65536 --run ./Recheck.lean "$mod.olean"
