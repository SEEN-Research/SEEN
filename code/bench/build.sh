#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
name="${1:-reference}"
output="${2:-./chunkio}"
mode="${3:-normal}"
test -f "variants/$name.hpp"
test ! -e "$output"
args=(-std=c++20 -O3 -DNDEBUG -pthread -Wall -Wextra -Wpedantic)
if [[ "$mode" == sanitize ]];then
  args=(-std=c++20 -O1 -g -Wall -Wextra -pthread -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie)
elif [[ "$mode" != normal ]];then exit 2;fi
if [[ -n "${CODEC_INCLUDE:-}" ]];then args+=(-idirafter "$CODEC_INCLUDE");fi
cxx="${CXX:-g++}"
"$cxx" "${args[@]}" "-DVARIANT=\"variants/$name.hpp\"" chunkio.cpp -o "$output" -l:libzstd.so.1 -l:liblzma.so.5 -l:liblz4.so.1 -lz
"$output" versions
