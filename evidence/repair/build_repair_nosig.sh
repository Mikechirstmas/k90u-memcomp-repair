#!/bin/bash
set -uo pipefail
src=/root/k90u_repair_work
out=/root/k90u_repair_nosig_out
tc=/root/official_clang_r510928/bin
ev=/mnt/e/test/k90u_revalidation/repair
export PATH="$tc:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export LC_ALL=C
test -s "$out/.config"
test -s "$out/abi_symbollist.raw"
grep -qx '# CONFIG_MODULE_SIG_PROTECT is not set' "$out/.config" || { echo 'missing intended MODULE_SIG_PROTECT=n'; exit 2; }
echo "BUILD_START=$(date -Iseconds)"
echo "COMPILER=$("$tc/clang" --version | head -1)"
echo "CONFIG_SHA256=$(sha256sum "$out/.config" | cut -d' ' -f1)"
echo "PRIVATE_ALLOC_SHA256=$(sha256sum "$src/mm/memcomp_zsmalloc.c" | cut -d' ' -f1)"
df -h "$out" | tail -1
make -C "$src" O="$out" ARCH=arm64 LLVM=1 CC=clang LD=ld.lld AR=llvm-ar NM=llvm-nm \
  OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump READELF=llvm-readelf STRIP=llvm-strip \
  HOSTCC=gcc HOSTCXX=g++ -j12 Image modules >"$out/build.log" 2>&1
rc=$?
echo "BUILD_RC=$rc"
echo "BUILD_END=$(date -Iseconds)"
if [ "$rc" -eq 0 ]; then
  cp "$out/arch/arm64/boot/Image" "$ev/Image.repair2.img"
  cp "$out/vmlinux" "$ev/vmlinux.repair2"
  cp "$out/Module.symvers" "$ev/Module.symvers.repair2"
  cp "$out/.config" "$ev/config.repair2"
  cp "$out/build.log" "$ev/build.repair2.log"
  cp "$out/vmlinux.symvers" "$ev/vmlinux.symvers.repair2"
  echo '--- artifact hashes ---'
  sha256sum "$out/arch/arm64/boot/Image" "$out/vmlinux" "$out/Module.symvers" "$out/.config" "$out/build.log"
  echo "EXPORTS=$(wc -l < "$out/Module.symvers")"
  echo "MODULES_KO=$(find "$out" -name '*.ko' -type f | wc -l)"
else
  cp "$out/build.log" "$ev/build.repair2.log"
  echo '--- errors ---'
  grep -nE 'error:|fatal error:|undefined reference|Error [0-9]' "$out/build.log" | head -70
  echo '--- last log lines ---'
  tail -35 "$out/build.log"
fi
exit "$rc"
