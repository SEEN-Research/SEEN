#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${I:?Set I to the work tree created by setup_work.py}"
src="$(cd "$(dirname "$0")" && pwd)"
cd "$I"
test -f STUDY_WORKSPACE
export TMPDIR="$I/tmp"
compiler="${CXX:-g++}"
inc=()
if [[ -n "${CODEC_INCLUDE:-}" ]];then inc=(-idirafter "$CODEC_INCLUDE");fi
common=(-std=c++20 -O3 -DNDEBUG -pthread)
test ! -e env/bin/LogNexus_compress && test ! -e env/bin/LogNexus_decompress || { echo 'use a clean build directory' >&2;exit 1; }
"$compiler" "${common[@]}" "${inc[@]}" external/lognexus/LogNexus_compress.cpp -o env/bin/LogNexus_compress -l:libpcre2-8.so.0
"$compiler" "${common[@]}" "${inc[@]}" external/lognexus/LogNexus_decompress.cpp -o env/bin/LogNexus_decompress -l:libarchive.so.13
"$compiler" -std=c++20 -O3 "$src/lineaudit.cpp" -o env/bin/lineaudit
if [[ "${1:-}" == "--all-controls" ]];then
    "${PYTHON:-python3}" "$src/bound_controls.py"
    "$compiler" -std=c++17 -O3 -include cstring -pthread "${inc[@]}" source/denum_four.cpp -o env/bin/denum_four -l:libpcre2-8.so.0 -l:libboost_iostreams.so.1.83.0
    for v in B b;do
        f="external/loglite/LogLite-$v/src"
        "$compiler" -Ofast -march=native -std=c++17 "${inc[@]}" -I"$src/compat" -I"$f" "$f"/compress/*.cc "$f"/common/*.cc "$f"/tools/*.cc -o "env/bin/loglite_$v" -l:libzstd.so.1 -l:liblz4.so.1
    done
fi
