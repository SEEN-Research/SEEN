#!/usr/bin/env bash
# Recompute the numbers, tables, and figures of the paper from the stored measurements.
#   bash reproduce.sh OUTPUT_DIR                          numbers, table bodies, figure sources
#   OUTPUT_DIR must be new or empty and lie outside the package
#   bash reproduce.sh OUTPUT_DIR --pdf [--font-dir DIR]   also compile the figures
# Needs Python 3.9 or later with NumPy. --pdf also needs LuaLaTeX with pgfplots and Times New Roman.
set -euo pipefail
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
root="$(cd "$(dirname "$0")" && pwd)"; PYTHON="${PYTHON:-python3}"
fail() { echo "FAIL $*" >&2; exit 1; }
[ $# -ge 1 ] || fail 'name an output directory outside the package'
out="$("$PYTHON" "$root/paper/scripts/output_dir.py" "$root" "$1")" || fail 'unsafe output directory. No file was written'
shift
pdf=''; font=()
while [ $# -gt 0 ]; do
  case "$1" in
    --pdf) pdf='--compile'; shift ;;
    --font-dir) [ $# -ge 2 ] && [ -d "$2" ] || fail '--font-dir needs a directory. No file was written'; font=(--font-dir "$2"); shift 2 ;;
    *) fail "unknown option $1. No file was written" ;;
  esac
done
"$PYTHON" -c 'import numpy' || fail 'NumPy is missing. Install requirements.txt.'
[ -z "$pdf" ] || command -v lualatex > /dev/null || fail 'lualatex is missing'
s="$root/paper/scripts"
mkdir -p "$out"
"$PYTHON" "$s/recompute.py" "$root" "$out/numbers.json" > "$out/numbers.log" || fail 'recomputation'
"$PYTHON" "$s/check_numbers.py" "$out/numbers.json" "$root/paper/reported_numbers.csv" || fail 'reported numbers'
"$PYTHON" "$s/make_tables.py" "$root/results" "$root/protocols/published_rq1.csv" - > "$out/tables.tex" || fail 'tables'
cmp "$out/tables.tex" "$root/paper/tables.tex" || fail 'table bodies differ from the paper'
echo 'PASS five measured tables equal the paper'
mkdir -p "$out/figures/src"; cp "$root"/paper/figures/src/*.tex "$out/figures/src/"
"$PYTHON" "$s/make_figures.py" "$root/results" "$out/figures" $pdf ${font[@]+"${font[@]}"} || fail 'figures'
for f in system accounting regimes liberty; do
  cmp "$out/figures/src/$f.tex" "$root/paper/figures/src/$f.tex" || fail "figure source $f differs from the paper"
done
echo 'PASS four data figures equal the paper'
[ -z "$pdf" ] || echo "Figures written to $out/figures"
