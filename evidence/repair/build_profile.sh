#!/bin/bash
# Build one reviewed coexistence profile with the pinned official compiler.
# Usage: build_profile.sh A|B [outdir] [jobs]
# Does not package, flash, or overwrite the delivered artifacts.
set -uo pipefail
profile=${1:?profile A or B required}
case "$profile" in
  A) out=${2:-/root/k90u_repair_out} ;;
  B) out=${2:-/root/k90u_repair_nosig_out} ;;
  *) echo "unknown profile: $profile" >&2; exit 2 ;;
esac
jobs=${3:-${JOBS:-12}}
here=$(cd "$(dirname "$0")" && pwd)
src=${SRC:-/root/k90u_repair_work}
tc=/root/official_clang_r510928/bin
export PATH="$tc:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export LC_ALL=C
bash "$here/configure_profile.sh" "$profile" "$out" >"$out/configure.log" 2>&1
cfg_rc=$?
if [ "$cfg_rc" -ne 0 ]; then
  echo "BUILD_ABORT profile=$profile reason=config_rejected rc=$cfg_rc"
  cat "$out/configure.log"
  exit "$cfg_rc"
fi
echo "BUILD_START=$(date -Iseconds) profile=$profile src=$src out=$out jobs=$jobs"
echo "COMPILER=$("$tc/clang" --version | head -1)"
make -C "$src" O="$out" ARCH=arm64 LLVM=1 CC=clang LD=ld.lld AR=llvm-ar NM=llvm-nm \
  OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump READELF=llvm-readelf STRIP=llvm-strip \
  HOSTCC=gcc HOSTCXX=g++ -j"$jobs" Image modules >"$out/build.log" 2>&1
rc=$?
echo "BUILD_RC=$rc BUILD_END=$(date -Iseconds)"
if [ "$rc" -ne 0 ]; then
  grep -nE 'error:|fatal error:|undefined reference|Error [0-9]+' "$out/build.log" | head -50
  tail -30 "$out/build.log"
  exit "$rc"
fi
sha256sum "$out/arch/arm64/boot/Image" "$out/vmlinux" "$out/Module.symvers" "$out/vmlinux.symvers" "$out/.config" "$out/build.log"
echo "EXPORTS=$(wc -l < "$out/Module.symvers") MODULES_KO=$(find "$out" -name '*.ko' -type f | wc -l)"
echo "BUILD_OK profile=$profile out=$out"
