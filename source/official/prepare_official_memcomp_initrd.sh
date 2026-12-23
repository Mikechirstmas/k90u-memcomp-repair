#!/bin/bash
# Repack previously reviewed static userspace runtime harness only. Replace the
# four transport modules with those built against the official-derived kernel.
set -euo pipefail
ev=/mnt/e/test/k90u_revalidation
prior=/mnt/e/test/memcomp_k90u/evidence/memcomp_initramfs_repeat_final.cpio.gz
out=/root/k90u_memcomp_official_out
work=/root/k90u_official_memcomp_test_initrd
rm -rf "$work"
mkdir -p "$work"
cd "$work"
gzip -dc "$prior" | cpio -idmu --quiet
rm -f ./*.ko
for ko in virtio_pci_legacy_dev.ko virtio_pci_modern_dev.ko \
          virtio_pci.ko virtio_blk.ko; do
    cp "$out/qemu_test_signed/$ko" "$work/$ko"
done
find . -print0 | cpio --null -o -H newc --quiet | gzip -n -9 > "$ev/official_memcomp_initrd.cpio.gz"
stat -c 'official_memcomp_test_initrd_bytes=%s' "$ev/official_memcomp_initrd.cpio.gz"
sha256sum "$ev/official_memcomp_initrd.cpio.gz" "$work"/*.ko "$work/init" "$work/memcomp_selftest"
