#!/usr/bin/env python3
"""Compare CONFIG symbols in two Kconfig outputs, including unset triplets."""
import sys
from pathlib import Path
def parse(path):
    d = {}
    for line in Path(path).read_text(errors="replace").splitlines():
        if line.startswith("CONFIG_") and "=" in line:
            k, v = line.split("=", 1)
            d[k] = v
        elif line.startswith("# CONFIG_") and line.endswith(" is not set"):
            d[line[2:-11]] = "n"
    return d
a, b = map(parse, sys.argv[1:3])
diffs = [(k, a.get(k), b.get(k)) for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
print(f"{len(a)} symbols in reference; {len(b)} symbols in candidate; {len(diffs)} differences")
for k, x, y in diffs:
    print(f"{k}: {x} -> {y}")
