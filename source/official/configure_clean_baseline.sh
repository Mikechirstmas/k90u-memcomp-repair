#!/bin/bash
set -euo pipefail
src=/root/k90u_clean_base
out=/root/k90u_baseline_out
tc=/root/official_clang_r510928/bin
export PATH="$tc:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
mkdir -p "$out"
# Whitelist was generated from the 33 official ACK lists. It is an output/build
# input, not a source modification.
test -s "$out/abi_symbollist.raw"
make -C "$src" O="$out" ARCH=arm64 LLVM=1 CC=clang LD=ld.lld AR=llvm-ar NM=llvm-nm \
  OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump READELF=llvm-readelf STRIP=llvm-strip \
  HOSTCC=gcc HOSTCXX=g++ gki_defconfig >"$out/config_generation.log" 2>&1
# Stock's extracted final config has these two build-injected export settings.
# Supplying an existing whitelist prevents TRIM from discarding KMI exports.
"$src/scripts/config" --file "$out/.config" --enable TRIM_UNUSED_KSYMS
"$src/scripts/config" --file "$out/.config" --set-str UNUSED_KSYMS_WHITELIST abi_symbollist.raw
make -C "$src" O="$out" ARCH=arm64 LLVM=1 CC=clang LD=ld.lld AR=llvm-ar NM=llvm-nm \
  OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump READELF=llvm-readelf STRIP=llvm-strip \
  HOSTCC=gcc HOSTCXX=g++ olddefconfig >>"$out/config_generation.log" 2>&1
cp "$out/.config" /mnt/e/test/k90u_revalidation/config.clean_ack_official_clang
grep -E '^CONFIG_(CC_VERSION_TEXT|CLANG_VERSION|AS_VERSION|LD_VERSION|LLD_VERSION|LOCALVERSION|TRIM_UNUSED_KSYMS|UNUSED_KSYMS_WHITELIST|MODVERSIONS|MODULE_SIG|DEBUG_INFO_BTF|KASAN=|KASAN_HW_TAGS|ZRAM=|ZSMALLOC=|MEMCG=|KUNIT=|MEMCOMP|BORE|KSU)' "$out/.config" || true
sha256sum "$out/.config" "$out/abi_symbollist.raw" "$tc/clang" "$tc/ld.lld"
