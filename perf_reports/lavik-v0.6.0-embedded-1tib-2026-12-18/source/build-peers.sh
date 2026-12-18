#!/usr/bin/env bash
set -euo pipefail

# WT_BUILD is the WiredTiger 11.3.0 build directory, including generated headers.
: "${WT_BUILD:?set WT_BUILD to the WiredTiger build directory}"
wt=$(cd "$WT_BUILD" && pwd)
src=$(cd "$(dirname "$0")" && pwd)
out=${1:-build-peers}
mkdir -p "$out"

compile_driver() {
    g++ -O3 -DNDEBUG -std=c++20 -pthread -I"$src" -I"$wt/include" "$src/$1" \
        -o "$out/$2" -L"$wt" -Wl,-rpath,"$wt" -lwiredtiger -llmdb -lleveldb -lrocksdb
}

compile_driver peers/load.cc load
compile_driver peers/measure.cc measure
compile_driver peers/mix.cc mix
compile_driver write/overwrite.cc overwrite
compile_driver write/tuned.cc tuned
