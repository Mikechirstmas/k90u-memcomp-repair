#!/bin/bash
# Build fresh disposable QEMU initramfs images from the repaired build outputs.
# Never modifies the extracted phone images or the original staging trees.
set -euo pipefail
out=/root/k90u_repair_out
ev=/mnt/e/test/k90u_revalidation

mem=/root/k90u_repair_memcomp_initrd
rm -rf "$mem"
mkdir -p "$mem"
install -m 0755 "$ev/official_memcomp_initrd_tree/init" "$mem/init" 2>/dev/null || {
  # The extracted staging tree already contains the two static test binaries.
  install -m 0755 /root/k90u_repair_harness_inspect/init "$mem/init"
  install -m 0755 /root/k90u_repair_harness_inspect/memcomp_selftest "$mem/memcomp_selftest"
}
[ -x "$mem/memcomp_selftest" ] || install -m 0755 /root/k90u_repair_harness_inspect/memcomp_selftest "$mem/memcomp_selftest"
# QEMU-ONLY: sign copies of rebuilt generic transport modules with this build's
# disposable embedded signing key. The unrestricted build exports GKI protected
# symbols; an unsigned helper is rejected before its KMI is even considered.
# Original build outputs and phone partitions are never modified or signed.
for pair in drivers/virtio/virtio_pci.ko:virtio_pci.ko \
            drivers/virtio/virtio_pci_legacy_dev.ko:virtio_pci_legacy_dev.ko \
            drivers/virtio/virtio_pci_modern_dev.ko:virtio_pci_modern_dev.ko \
            drivers/block/virtio_blk.ko:virtio_blk.ko; do
  src=${pair%%:*}; dst=${pair##*:}
  "$out/scripts/sign-file" sha1 "$out/certs/signing_key.pem" \
    "$out/certs/signing_key.x509" "$out/$src" "$mem/$dst"
  chmod 0644 "$mem/$dst"
done
# The harness init expects the tmpfs mountpoints and virtio block device node
# present in the original test initramfs. cpio does not invent empty dirs.
mkdir -p "$mem/proc" "$mem/sys" "$mem/root" "$mem/tmp" "$mem/dev"
if [ -e /root/k90u_repair_harness_inspect/dev/vda ]; then
  cp -a /root/k90u_repair_harness_inspect/dev/vda "$mem/dev/vda"
fi
# Include directory entries as well as files. The kernel initramfs unpacker
# needs those entries to create /proc, /sys and /vendor before init runs.
(cd "$mem" && find . -print0 | LC_ALL=C sort -z | cpio --null -o -H newc --owner=0:0 --quiet | gzip -n) > "$ev/repair/memcomp_repair_initrd.cpio.gz"

ven=/root/k90u_repair_vendor_initrd
rm -rf "$ven"
mkdir -p "$ven/gki" "$ven/vendor"
install -m 0755 /root/k90u_clean_qemu_initrd/init "$ven/init"
# These four are byte-for-byte the extracted Xiaomi vendor modules and remain
# untouched. Generic GKI helpers are rebuilt by this build and signed ONLY as
# disposable QEMU copies using its generated key. This does not make a
# phone-flashable signed kernel/module package.
install -m 0644 /root/k90u_clean_qemu_initrd/vendor/cfg80211.ko "$ven/vendor/cfg80211.ko"
install -m 0644 /root/k90u_clean_qemu_initrd/vendor/mac80211.ko "$ven/vendor/mac80211.ko"
install -m 0644 /root/k90u_clean_qemu_initrd/vendor/zsmalloc.ko "$ven/vendor/zsmalloc.ko"
install -m 0644 /root/k90u_clean_qemu_initrd/vendor/zram.ko "$ven/vendor/zram.ko"
for pair in lib/crypto/libarc4.ko:libarc4.ko net/rfkill/rfkill.ko:rfkill.ko; do
  src=${pair%%:*}; dst=${pair##*:}
  "$out/scripts/sign-file" sha1 "$out/certs/signing_key.pem" \
    "$out/certs/signing_key.x509" "$out/$src" "$ven/gki/$dst"
  chmod 0644 "$ven/gki/$dst"
done
(cd "$ven" && find . -print0 | LC_ALL=C sort -z | cpio --null -o -H newc --owner=0:0 --quiet | gzip -n) > "$ev/repair/vendor_repair_initrd.cpio.gz"

# Combined stress variant: the modified disposable init loads byte-identical
# stock zsmalloc.ko/zram.ko first, then runs the same 25x runtime self-test with
# signed QEMU-only virtio helpers. This exercises actual coexistence.
comb=/root/k90u_repair_combined_initrd
rm -rf "$comb"
mkdir -p "$comb"
cp -a "$mem/." "$comb/"
install -m 0755 "$ev/repair/combined_init.bin" "$comb/init"
mkdir -p "$comb/vendor"
install -m 0644 "$ven/vendor/zsmalloc.ko" "$comb/vendor/zsmalloc.ko"
install -m 0644 "$ven/vendor/zram.ko" "$comb/vendor/zram.ko"
(cd "$comb" && find . -print0 | LC_ALL=C sort -z | cpio --null -o -H newc --owner=0:0 --quiet | gzip -n) > "$ev/repair/combined_repair_initrd.cpio.gz"

echo '--- repaired initrd hashes and sizes ---'
sha256sum "$ev/repair/memcomp_repair_initrd.cpio.gz" "$ev/repair/vendor_repair_initrd.cpio.gz" "$ev/repair/combined_repair_initrd.cpio.gz"
ls -l "$ev/repair/"*repair_initrd.cpio.gz
echo '--- stock vendor modules used by smoke test ---'
sha256sum "$ven/vendor/zsmalloc.ko" "$ven/vendor/zram.ko" "$ven/vendor/cfg80211.ko" "$ven/vendor/mac80211.ko"
echo '--- QEMU-only signed helper copies ---'
sha256sum "$mem"/virtio*.ko "$ven"/gki/*.ko
for m in "$mem"/virtio*.ko "$ven"/gki/*.ko; do printf '%s signer=' "$m"; modinfo -F signer "$m"; done
