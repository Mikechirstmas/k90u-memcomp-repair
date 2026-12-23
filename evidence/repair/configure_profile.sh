#!/bin/bash
# Deterministically derive a MEMCOMP profile from the verified stock-like baseline.
# Usage: configure_profile.sh A|B [outdir]
# A = vendor-module compatible, strict module signature/export protection.
# B = controlled unlocked test device only: same kernel but MODULE_SIG_PROTECT=n.
set -euo pipefail
profile=${1:?profile A or B required}
out=${2:-}
case "$profile" in
  A) out=${out:-/root/k90u_repair_out}; expected_cfg=da39f55948391d6166da0ed90f39ead562e9b831c6a80467c8755438a3c5ee65 ;;
  B) out=${out:-/root/k90u_repair_nosig_out}; expected_cfg=be4faedaa247b5a8be3b13f0b32e33f09cb482c1f04ec7066c55e1d40f70ce12 ;;
  *) echo "unknown profile: $profile" >&2; exit 2 ;;
esac
src=${SRC:-/root/k90u_repair_work}
base=${BASELINE_OUT:-/root/k90u_baseline_out}
tc=/root/official_clang_r510928/bin
export PATH="$tc:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export LC_ALL=C
mkdir -p "$out"
test -s "$base/.config"
test -s "$base/abi_symbollist.raw"
cp "$base/.config" "$out/.config"
cp "$base/abi_symbollist.raw" "$out/abi_symbollist.raw"
chmod 600 "$out/.config"
MAKE=(make -C "$src" O="$out" ARCH=arm64 LLVM=1 CC=clang LD=ld.lld AR=llvm-ar NM=llvm-nm
  OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump READELF=llvm-readelf STRIP=llvm-strip
  HOSTCC=gcc HOSTCXX=g++)
# Starting from the clean baseline already has ZSMALLOC=m, ZRAM=m, MODULE_SIG=y,
# MODULE_SIG_ALL=y, MODVERSIONS=y, signed KMI whitelist and TRIM=y. We do not
# toggle ZSMALLOC/ZRAM here: the repair must coexist with their baseline values.
"$src/scripts/config" --file "$out/.config" \
  --enable TRIM_UNUSED_KSYMS --set-str UNUSED_KSYMS_WHITELIST abi_symbollist.raw \
  --enable MEMCOMP --disable MEMCOMP_KUNIT_TEST --disable MEMCOMP_KUNIT_LIFECYCLE_ONLY \
  --disable MEMCOMP_PROACTIVE_CONTROLLER
if [ "$profile" = A ]; then
  "$src/scripts/config" --file "$out/.config" --enable MODULE_SIG_PROTECT
else
  "$src/scripts/config" --file "$out/.config" --disable MODULE_SIG_PROTECT
fi
"${MAKE[@]}" olddefconfig >"$out/config_generation_profile_${profile}.log" 2>&1
"${MAKE[@]}" olddefconfig >>"$out/config_generation_profile_${profile}.log" 2>&1
got=$(sha256sum "$out/.config" | cut -d' ' -f1)
echo "PROFILE=$profile OUT=$out CONFIG_SHA256=$got EXPECTED=$expected_cfg"
if [ "$got" != "$expected_cfg" ]; then
  echo "configured diff from baseline:"
  diff -u "$base/.config" "$out/.config" | grep -E '^[+-][^+-]' || true
  echo "ERROR: profile config differs from reviewed artifact" >&2
  exit 1
fi
grep -E '^(CONFIG_(MEMCOMP|ZSMALLOC|ZRAM|ZSWAP|MODULE_SIG_PROTECT|MODULE_SIG_FORCE|TRIM_UNUSED_KSYMS|UNUSED_KSYMS_WHITELIST)=|# CONFIG_(MEMCOMP_DEBUG_STATS|MEMCOMP_PROACTIVE_CONTROLLER|ZSWAP|MODULE_SIG_PROTECT) is not set)' "$out/.config" || true
echo "PROFILE_CONFIG_ACCEPTED"
