#!/bin/bash
set -euo pipefail
ev=/mnt/e/test/k90u_revalidation
work=/root/k90u_clean_qemu_initrd
rm -rf "$work"
mkdir -p "$work/vendor" "$work/gki"
cp "$ev/vendor_test_init" "$work/init"
chmod 0755 "$work/init"
# Byte-identical copies of the backed-up stock modules; no rebuilt module is substituted here.
cp "$ev/ramdisk_tree/lib/modules/zsmalloc.ko" "$work/vendor/zsmalloc.ko"
cp "$ev/ramdisk_tree/lib/modules/zram.ko" "$work/vendor/zram.ko"
# Rebuilt GKI companions (not substitutes for any of the 431 stock modules)
# supply the two module-exported symbol families that vmlinux does not export.
# They are signed by THIS test kernel's embedded build-time key so that its
# MODULE_SIG_PROTECT permits them to export protected symbols. The real stock
# GKI rfkill/libarc4 were separately recovered from system_dlkm_a for the audit.
cp "$ev/ramdisk_tree/lib/modules/cfg80211.ko" "$work/vendor/cfg80211.ko"
cp "$ev/ramdisk_tree/lib/modules/mac80211.ko" "$work/vendor/mac80211.ko"
cp /root/k90u_baseline_out/qemu_test_signed/rfkill.ko "$work/gki/rfkill.ko"
cp /root/k90u_baseline_out/qemu_test_signed/libarc4.ko "$work/gki/libarc4.ko"
cd "$work"
find . -print0 | cpio --null -o -H newc --quiet | gzip -n -9 > "$ev/vendor_smoke_initrd.cpio.gz"
stat -c 'initrd_bytes=%s' "$ev/vendor_smoke_initrd.cpio.gz"
sha256sum "$ev/vendor_smoke_initrd.cpio.gz" "$work/init" "$work/vendor/zsmalloc.ko" "$work/vendor/zram.ko" "$work/vendor/cfg80211.ko" "$work/vendor/mac80211.ko" "$work/gki/rfkill.ko" "$work/gki/libarc4.ko"
