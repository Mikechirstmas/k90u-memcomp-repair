#!/bin/bash
set -euo pipefail
src=/root/k90u_repair_work
out=/root/k90u_repair_out
tc=/root/official_clang_r510928/bin
ev=/mnt/e/test/k90u_revalidation/repair
export PATH="$tc:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export LC_ALL=C
mkdir -p "$out"
test -s /root/k90u_baseline_out/.config
test -s /root/k90u_baseline_out/abi_symbollist.raw
cp /root/k90u_baseline_out/.config "$out/.config"
cp /root/k90u_baseline_out/abi_symbollist.raw "$out/abi_symbollist.raw"
chmod 600 "$out/.config"
MAKE=(make -C "$src" O="$out" ARCH=arm64 LLVM=1 CC=clang LD=ld.lld AR=llvm-ar NM=llvm-nm
  OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump READELF=llvm-readelf STRIP=llvm-strip
  HOSTCC=gcc HOSTCXX=g++)
echo '--- baseline before enabling memcomp ---'
grep -E '^CONFIG_(ZRAM|ZSMALLOC|ZSWAP|MEMCG=|MEMCOMP|KUNIT|MODVERSIONS|MODULE_SIG=|DEBUG_INFO_BTF=)' "$out/.config" | head -40 || true
"$src/scripts/config" --file "$out/.config" --enable TRIM_UNUSED_KSYMS \
  --set-str UNUSED_KSYMS_WHITELIST abi_symbollist.raw \
  --enable MEMCOMP --disable MEMCOMP_KUNIT_TEST --disable MEMCOMP_KUNIT_LIFECYCLE_ONLY \
  --disable MEMCOMP_PROACTIVE_CONTROLLER
"${MAKE[@]}" olddefconfig >"$out/config_generation.log" 2>&1
"${MAKE[@]}" olddefconfig >>"$out/config_generation.log" 2>&1
echo '--- repair config selected ---'
grep -E '^CONFIG_(ZRAM|ZSMALLOC|ZSWAP|MEMCG=|MEMCOMP|XXHASH|KUNIT|MODVERSIONS|MODULE_SIG=|MODULE_SIG_ALL|TRIM_UNUSED_KSYMS|UNUSED_KSYMS_WHITELIST|DEBUG_INFO_BTF=|LOCALVERSION=)' "$out/.config" || true
echo '--- repair config unset checks ---'
grep -E '^# CONFIG_(MEMCOMP_KUNIT_TEST|MEMCOMP_KUNIT_LIFECYCLE_ONLY|MEMCOMP_PROACTIVE_CONTROLLER|ZSWAP) is not set' "$out/.config" || true
# Refuse to launch a build unless the coexistence contract is represented in .config.
grep -qx 'CONFIG_MEMCOMP=y' "$out/.config"
grep -qx 'CONFIG_ZSMALLOC=m' "$out/.config"
grep -qx 'CONFIG_ZRAM=m' "$out/.config"
if grep -q '^CONFIG_ZSMALLOC=y' "$out/.config"; then echo 'ERROR public zsmalloc unexpectedly built-in' >&2; exit 1; fi
sha256sum "$out/.config" "$out/abi_symbollist.raw" "$tc/clang" "$src/mm/memcomp_zsmalloc.c" "$src/include/linux/memcomp_zsmalloc.h" | tee "$ev/configure_repair_hashes.txt"
