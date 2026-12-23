#!/bin/bash
set -uo pipefail
src=/root/k90u_clean_base
out=/root/k90u_clean_probe
rm -rf "$out"
mkdir -p "$out"
log="$out/config_generation.log"
make -C "$out" -f "$src/Makefile" O="$out" ARCH=arm64 LLVM=1 CC=clang-18 LD=ld.lld-18 AR=llvm-ar-18 NM=llvm-nm-18 OBJCOPY=llvm-objcopy-18 OBJDUMP=llvm-objdump-18 READELF=llvm-readelf-18 STRIP=llvm-strip-18 HOSTCC=gcc HOSTCXX=g++ gki_defconfig >"$log" 2>&1
rc=$?
echo "gki_defconfig rc=$rc"
if [ "$rc" -ne 0 ]; then tail -60 "$log"; exit "$rc"; fi
cp "$out/.config" "$out/config.after_gki_defconfig"
{
  echo
  echo '# --- appended verbatim official Xiaomi sun_perf.config fragment ---'
  cat "$src/arch/arm64/configs/vendor/sun_perf.config"
  echo
  echo '# --- appended verbatim official Xiaomi warsaw_perf.config fragment ---'
  cat "$src/arch/arm64/configs/vendor/warsaw_perf.config"
} >> "$out/.config"
cp "$out/.config" "$out/config.before_olddefconfig"
make -C "$out" -f "$src/Makefile" O="$out" ARCH=arm64 LLVM=1 CC=clang-18 LD=ld.lld-18 AR=llvm-ar-18 NM=llvm-nm-18 OBJCOPY=llvm-objcopy-18 OBJDUMP=llvm-objdump-18 READELF=llvm-readelf-18 STRIP=llvm-strip-18 HOSTCC=gcc HOSTCXX=g++ olddefconfig >>"$log" 2>&1
rc=$?
echo "olddefconfig rc=$rc"
if [ "$rc" -ne 0 ]; then tail -80 "$log"; exit "$rc"; fi
cp "$out/.config" "$out/config.after_olddefconfig"
echo '--- Kconfig diagnostics ---'
grep -nE 'warning:|error:' "$log" | head -100 || true
echo '--- final keys ---'
grep -nE '^CONFIG_(LOCALVERSION=|MODVERSIONS=|MODULE_SIG=|MODULE_SIG_ALL=|TRIM_UNUSED_KSYMS|UNUSED_KSYMS_WHITELIST|KASAN=|KASAN_HW_TAGS=|ZRAM=|ZSMALLOC=|MEMCG=|DEBUG_INFO_BTF=|KUNIT=|LTO|MI_T1_CHIP=|BINDER_PRIO=|PRINTK_ENHANCE=)' "$out/.config" || true
