#!/bin/bash
set -uo pipefail
python3 /mnt/e/test/k90u_revalidation/repair/apply_private_allocator_fix.py /root/k90u_repair_work || exit $?
sha256sum /root/k90u_repair_work/mm/memcomp_zsmalloc.c /root/k90u_repair_work/include/linux/memcomp_zsmalloc.h
export PATH=/root/official_clang_r510928/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C
make -C /root/k90u_repair_work O=/root/k90u_repair_out ARCH=arm64 LLVM=1 CC=clang LD=ld.lld AR=llvm-ar NM=llvm-nm \
  OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump READELF=llvm-readelf STRIP=llvm-strip \
  HOSTCC=gcc HOSTCXX=g++ -j12 mm/memcomp.o mm/memcomp_zsmalloc.o > /tmp/repair_object_check.log 2>&1
rc=$?
echo OBJECT_COMPILE_RC=$rc
tail -45 /tmp/repair_object_check.log
exit "$rc"
