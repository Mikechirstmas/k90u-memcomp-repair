#!/bin/bash
set -euo pipefail
base=/root/k90u_clean_base
if [ ! -d "$base" ]; then
  cp -a --reflink=auto /home/hao/k90u_ack_0908354 "$base"
  echo copied_worktree
else
  echo worktree_exists
fi
du -sh "$base"
ls -l "$base/arch/arm64/configs/gki_defconfig" "$base/Makefile"
echo '--- official Xiaomi gki_defconfig diff summary against exact ACK ---'
diff -u "$base/arch/arm64/configs/gki_defconfig" /root/k90u_official_work/arch/arm64/configs/gki_defconfig | grep -E '^(@@|\+CONFIG|\+# CONFIG|\+[^+]|-CONFIG)' | head -130 || true
echo '--- ACK config fixed keys ---'
grep -nE 'CONFIG_LOCALVERSION=|CONFIG_MODVERSIONS|CONFIG_MODULE_SIG|CONFIG_TRIM_UNUSED_KSYMS|CONFIG_UNUSED_KSYMS_WHITELIST|CONFIG_KASAN|CONFIG_KUNIT=' "$base/arch/arm64/configs/gki_defconfig" || true
