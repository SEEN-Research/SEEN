"""Compare the frozen codec sources with the digests recorded when they were measured."""
import hashlib, sys
from pathlib import Path
root = Path(sys.argv[1])
rows = [line.split() for line in (root / 'protocols/frozen_sources.sha256').read_text().splitlines()]
bad = [name for digest, name in rows if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest]
if bad or not rows:
    sys.exit('changed: ' + ', '.join(bad))
print(f'PASS {len(rows)} frozen source files match')
