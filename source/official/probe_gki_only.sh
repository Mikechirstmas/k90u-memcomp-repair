#!/bin/bash
set -uo pipefail
src=/root/k90u_clean_base
# Restore the exact-ACK GKI defconfig; keep Xiaomi fragments only as separately audited inputs.
cp /home/hao/k90u_ack_0908354/arch/arm64/configs/gki_defconfig "$src/arch/arm64/configs/gki_defconfig"
out=/root/k90u_probe_gki_only
rm -rf "$out"
mkdir -p "$out"
make -C "$out" -f "$src/Makefile" O="$out" ARCH=arm64 LLVM=1 CC=clang-18 LD=ld.lld-18 AR=llvm-ar-18 NM=llvm-nm-18 OBJCOPY=llvm-objcopy-18 OBJDUMP=llvm-objdump-18 READELF=llvm-readelf-18 STRIP=llvm-strip-18 HOSTCC=gcc HOSTCXX=g++ gki_defconfig >"$out/config_generation.log" 2>&1
rc=$?
echo "gki_only rc=$rc"
tail -15 "$out/config_generation.log"
exit "$rc"
