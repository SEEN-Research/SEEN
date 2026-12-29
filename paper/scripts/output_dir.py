"""Print the resolved output directory if it is new or empty and lies outside the package. Never writes.

Usage: output_dir.py PACKAGE_ROOT OUTPUT_DIR
"""
import sys
from pathlib import Path

package, given = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
if not sys.argv[2].strip() or '\n' in sys.argv[2] or sys.argv[2].startswith('-'):
    sys.exit('the output directory needs a plain name')
if given.is_symlink() and not given.exists():
    sys.exit(f'{given} is a broken link')
out = given.resolve()
if out == package or package in out.parents:
    sys.exit(f'{out} lies inside the package')
if out in (Path(out.anchor), Path.home().resolve()) or out in package.parents:
    sys.exit(f'{out} is not a dedicated output directory')
if out.exists():
    if not out.is_dir():
        sys.exit(f'{out} is not a directory')
    if any(out.iterdir()):
        sys.exit(f'{out} is not empty. Name a new or empty directory')
elif not next(p for p in out.parents if p.exists()).is_dir():
    sys.exit(f'{out} has a file among its parents')
print(out)
