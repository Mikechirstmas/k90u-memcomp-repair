#!/bin/bash
for m in cfg80211 mac80211 rfkill libarc4 zsmalloc zram; do
  f=/mnt/e/test/k90u_revalidation/ramdisk_tree/lib/modules/$m.ko
  if [ -f "$f" ]; then echo "stock $m depends=$(modinfo -F depends "$f")"; fi
done
for p in net/rfkill/rfkill.ko lib/crypto/libarc4.ko mm/zsmalloc.ko drivers/block/zram.ko; do
  ls -lh "/root/k90u_baseline_out/$p"
  modinfo -F depends "/root/k90u_baseline_out/$p"
  modinfo -F vermagic "/root/k90u_baseline_out/$p"
done
