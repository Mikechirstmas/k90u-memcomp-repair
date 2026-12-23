#!/bin/bash
set -o pipefail
m=/mnt/e/test/k90u_revalidation/ramdisk_tree/lib/modules
for name in zsmalloc.ko zram.ko mi_memory.ko; do
  echo "===== $name ====="
  readelf -sW "$m/$name" 2>/dev/null | awk '$8 ~ /^__ksymtab_|^__kcrctab_|^__crc_/ {print $2,$3,$4,$5,$6,$7,$8}' | head -18
  echo "--- section table relevant ---"
  readelf -SW "$m/$name" 2>/dev/null | grep -E '__ksymtab|__kcrctab|__versions' | head -12
done
echo '===== tools ====='
for t in pahole llvm-objcopy llvm-readelf llvm-nm llvm-ar llvm-strip lld ld.lld objcopy readelf nm flex bison bc python3 zstd; do printf '%-14s ' "$t"; command -v "$t" || true; done
python3 - <<'PY'
try:
 import elftools
 print('pyelftools',elftools.__version__)
except Exception as e: print('pyelftools unavailable',repr(e))
PY
