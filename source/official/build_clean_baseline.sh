#!/bin/bash
set -uo pipefail
src=/root/k90u_clean_base
out=/root/k90u_baseline_out
tc=/root/official_clang_r510928/bin
export PATH="$tc:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export LC_ALL=C
test -s "$out/.config"
test -s "$out/abi_symbollist.raw"
echo "BUILD_START=$(date -Iseconds)"
echo "COMPILER=$("$tc/clang" --version | head -1)"
echo "CONFIG_SHA256=$(sha256sum "$out/.config" | cut -d' ' -f1)"
echo "WHITELIST_SHA256=$(sha256sum "$out/abi_symbollist.raw" | cut -d' ' -f1)"
df -h "$out" | tail -1
make -C "$src" O="$out" ARCH=arm64 LLVM=1 CC=clang LD=ld.lld AR=llvm-ar NM=llvm-nm \
  OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump READELF=llvm-readelf STRIP=llvm-strip \
  HOSTCC=gcc HOSTCXX=g++ -j12 Image modules >"$out/build.log" 2>&1
rc=$?
echo "BUILD_RC=$rc"
echo "BUILD_END=$(date -Iseconds)"
if [ "$rc" -eq 0 ]; then
  cp "$out/arch/arm64/boot/Image" /mnt/e/test/k90u_revalidation/Image.clean_base.img
  cp "$out/vmlinux" /mnt/e/test/k90u_revalidation/vmlinux.clean_base
  cp "$out/Module.symvers" /mnt/e/test/k90u_revalidation/Module.symvers.clean_base
  cp "$out/.config" /mnt/e/test/k90u_revalidation/config.clean_base.final
  cp "$out/build.log" /mnt/e/test/k90u_revalidation/build_clean_baseline.log
  echo '--- artifact hashes ---'
  sha256sum "$out/arch/arm64/boot/Image" "$out/vmlinux" "$out/Module.symvers" "$out/.config" "$out/build.log"
  echo "EXPORTS=$(wc -l < "$out/Module.symvers")"
  echo "MODULES_KO=$(find "$out" -name '*.ko' -type f | wc -l)"
else
  cp "$out/build.log" /mnt/e/test/k90u_revalidation/build_clean_baseline.log
  echo '--- last log lines ---'
  tail -40 "$out/build.log"
fi
exit "$rc"
