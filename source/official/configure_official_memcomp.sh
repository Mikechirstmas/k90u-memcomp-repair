#!/bin/bash
set -euo pipefail
src=/root/k90u_prod_memcomp
out=/root/k90u_memcomp_official_out
tc=/root/official_clang_r510928/bin
export PATH="$tc:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
mkdir -p "$out"
# Reuse the whitelist generated from official ACK KMI lists (build input only).
cp /root/k90u_baseline_out/abi_symbollist.raw "$out/abi_symbollist.raw"
MAKE=(make -C "$src" O="$out" ARCH=arm64 LLVM=1 CC=clang LD=ld.lld AR=llvm-ar NM=llvm-nm
  OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump READELF=llvm-readelf STRIP=llvm-strip
  HOSTCC=gcc HOSTCXX=g++)
"${MAKE[@]}" gki_defconfig >"$out/config_generation.log" 2>&1
"$src/scripts/config" --file "$out/.config" --enable TRIM_UNUSED_KSYMS
"$src/scripts/config" --file "$out/.config" --set-str UNUSED_KSYMS_WHITELIST abi_symbollist.raw
# MEMCOMP Kconfig requires built-in allocator and no ZRAM module or ZSWAP layer.
"$src/scripts/config" --file "$out/.config" --disable ZRAM --disable ZRAM_WRITEBACK \
  --disable ZRAM_MULTI_COMP --disable ZSWAP --enable MEMCOMP
"${MAKE[@]}" olddefconfig >>"$out/config_generation.log" 2>&1
"${MAKE[@]}" olddefconfig >>"$out/config_generation.log" 2>&1
cp "$out/.config" /mnt/e/test/k90u_revalidation/config.official_memcomp_final
grep -E '^CONFIG_(CC_VERSION_TEXT|LOCALVERSION|TRIM_UNUSED_KSYMS|UNUSED_KSYMS_WHITELIST|MODVERSIONS|MODULE_SIG|DEBUG_INFO_BTF|KASAN=|KASAN_HW_TAGS|SWAP=|MEMCOMP|MEMCG=|ZRAM|ZSWAP|ZSMALLOC|CRYPTO_ZSTD|KUNIT=|KUNIT=)' "$out/.config" || true
echo '--- should-be-unset values ---'
grep -E '^# CONFIG_(ZRAM|ZSWAP|MEMCOMP_KUNIT_TEST|MEMCOMP_PROACTIVE_CONTROLLER) is not set' "$out/.config" || true
sha256sum "$out/.config" "$out/abi_symbollist.raw" "$tc/clang"
