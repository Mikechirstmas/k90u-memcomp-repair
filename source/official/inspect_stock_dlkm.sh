#!/bin/bash
set -e
r=/root/k90u_stock_dlkm
for tree in tree_system tree_vendor; do
  echo "=== $tree ==="
  printf 'regular_ko='; find "$r/$tree" -type f -name '*.ko' | wc -l
  printf 'symlink_ko='; find "$r/$tree" -type l -name '*.ko' | wc -l
  printf 'all_ko_paths='; find "$r/$tree" -name '*.ko' | wc -l
done
for p in "$r/tree_system/flatten/lib/modules/rfkill.ko" "$r/tree_system/flatten/lib/modules/libarc4.ko"; do
  ls -l "$p"
  readlink -f "$p"
  sha256sum "$p" "$(readlink -f "$p")"
  modinfo -F vermagic "$p"
  modinfo -F depends "$p"
done
