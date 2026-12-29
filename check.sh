#!/usr/bin/env bash
# Offline check of the codec with the genuine compression libraries. No log data and no network.
# Needs a C++20 compiler, Zstandard, LZ4, liblzma, zlib with their headers, and Python 3.9 or later.
#   CXX        compiler                                  default: c++
#   CPPFLAGS   include paths, for example -I/opt/include
#   CXXFLAGS   optimization and warnings                 default: -O2
#   LDFLAGS    library paths, for example -L/opt/lib -Wl,-rpath,/opt/lib
#   LDLIBS     libraries                                 default: -lzstd -llz4 -llzma -lz
#   PYTHON     interpreter                               default: python3
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
root="$(cd "$(dirname "$0")" && pwd)"
CXX="${CXX:-c++}"; PYTHON="${PYTHON:-python3}"; LDLIBS="${LDLIBS:--lzstd -llz4 -llzma -lz}"
fail() { echo "FAIL $*" >&2; exit 1; }
command -v "$CXX" > /dev/null || fail "no C++ compiler '$CXX'. Set CXX."
command -v "$PYTHON" > /dev/null || fail "no Python interpreter '$PYTHON'. Set PYTHON."
"$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 9))' || fail "Python 3.9 or later is required"
out="$(mktemp -d "${TMPDIR:-/tmp}/seen-check.XXXXXX")"
trap 'rm -rf "$out"' EXIT
# Word splitting of the flag variables is intended.
compile() { "$CXX" -std=c++20 ${CXXFLAGS:--O2} -pthread $threads ${CPPFLAGS:-} -I"$root/code/bench" "$@" ${LDFLAGS:-} $LDLIBS; }

echo '== frozen sources'
"$PYTHON" "$root/checks/digests.py" "$root" || fail 'a frozen source file has changed'

echo '== path safety'
"$PYTHON" "$root/checks/path_safety.py" "$root" || fail 'path safety'

echo '== libraries'
threads=''
printf '#include <thread>\nint main(){std::jthread t([]{});}\n' > "$out/thread.cpp"
has_threads() { "$CXX" -std=c++20 -pthread $threads "$out/thread.cpp" -o "$out/thread" > "$out/thread.log" 2>&1; }
if ! has_threads; then # Clang with libc++ keeps std::jthread behind a flag
  threads='-fexperimental-library'
  has_threads || { cat "$out/thread.log" >&2; fail "$CXX has no C++20 std::jthread. GCC 13 or Clang 18 and later work."; }
fi
compile "$root/checks/libraries.cpp" -o "$out/libraries" > "$out/libraries.log" 2>&1 || {
  cat "$out/libraries.log" >&2
  fail 'Zstandard, LZ4, liblzma and zlib must be installed with headers. Set CPPFLAGS, LDFLAGS and LDLIBS if they are in a non-standard place.'; }
"$out/libraries" || fail 'a compression library does not round-trip'

echo '== build'
pids=(); names=()
start() { names+=("$1"); shift; "$@" > "$out/${names[${#names[@]}-1]}.log" 2>&1 & pids+=($!); }
finish() { # wait for every job and report each failure
  local bad=0 i
  for i in "${!pids[@]}"; do
    if ! wait "${pids[$i]}"; then echo "FAIL ${names[$i]}" >&2; cat "$out/${names[$i]}.log" >&2; bad=1; fi
  done
  pids=(); names=()
  return $bad
}
tests='risk hazard hclock ranks integers'
for t in $tests; do start "build_$t" compile "$root/code/bench/tests/$t.cpp" -o "$out/$t"; done
start build_worked_example compile "$root/code/worked_example.cpp" -o "$out/worked_example"
start build_history_model compile "$root/code/history_model.cpp" -o "$out/history_model"
start build_study compile '-DVARIANT="variants/hazard.hpp"' "$root/code/bench/chunkio.cpp" -o "$out/study"
finish || fail 'build'
echo 'PASS all programs built'

echo '== unit tests'
for t in $tests; do start "test_$t" "$out/$t"; done
finish || fail 'unit tests'
for t in $tests; do grep '^PASS' "$out/test_$t.log" || fail "$t printed no result"; done

echo '== worked trace and test histories'
"$out/worked_example" > "$out/trace.txt" || fail 'worked example'
cmp "$out/trace.txt" "$root/checks/worked_example.expected.txt" || fail 'the worked trace differs from the paper'
echo 'PASS the trace, counts, costs, order and probabilities of Figures 1 and 2'
"$out/history_model" > "$out/history.csv" || fail 'history model'
"$PYTHON" "$root/paper/scripts/history_model.py" "$out/history.csv" || fail 'Table 2 does not reproduce the codec'

echo '== byte-exact round trips'
for m in pulse natural nooffer minimal matched; do start "roundtrip_$m" "$PYTHON" "$root/code/bench/tests/roundtrip.py" "$out/study" "$m"; done
start boundaries "$PYTHON" "$root/code/bench/tests/boundaries.py" "$out/study" pulse
finish || fail 'round trips'
for m in pulse natural nooffer minimal matched; do grep '^PASS' "$out/roundtrip_$m.log" || fail "round trip $m printed no result"; done
grep '^PASS' "$out/boundaries.log" || fail 'boundary test printed no result'

echo '== generated logs, encoded and decoded'
mkdir "$out/generated"
"$PYTHON" "$root/checks/generated_logs.py" "$out/study" "$root/results/simulated_contrasts.csv" "$out/generated" "$@" || fail 'generated logs'
echo 'PASS offline check complete'
