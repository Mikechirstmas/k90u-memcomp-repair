#!/bin/bash
cd /root/k90u_repair_harness_inspect || exit 1
file init memcomp_selftest
ls -lh init memcomp_selftest ./*.ko
echo '=== init head ==='
if head -c 256 init | grep -q ELF; then
  strings init | grep -E 'MCINIT|insmod|memcomp_selftest|/proc|/sys|virtio|sleep' | head -75
else
  sed -n '1,180p' init
fi
