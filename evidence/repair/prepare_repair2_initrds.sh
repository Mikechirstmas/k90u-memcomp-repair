#!/bin/bash
# Variant B QEMU initramfs: NO generated-key-signed helpers are used. The stock
# rfkill/libarc4 are actual Xiaomi modules from system_dlkm; virtio modules are
# raw outputs (not sign-file processed). MODULE_SIG_PROTECT=n is what allows
# unsigned/module-trusted-key-mismatched exporters to load.
set -euo pipefail
out=/root/k90u_repair_nosig_out
ev=/mnt/e/test/k90u_revalidation
stock=/root/k90u_stock_dlkm/tree_system/flatten/lib/modules
vendor_stock=/root/k90u_stock_dlkm/tree_vendor/lib/modules

mem=/root/k90u_repair2_memcomp_initrd
rm -rf "$mem"
mkdir -p "$mem"/{proc,sys,root,tmp,dev}
for f in init memcomp_selftest; do install -m 0755 /root/k90u_repair_harness_inspect/$f "$mem/$f"; done
[ -e /root/k90u_repair_harness_inspect/dev/vda ] && cp -a /root/k90u_repair_harness_inspect/dev/vda "$mem/dev/vda"
install -m 0644 "$out/drivers/virtio/virtio_pci.ko" "$mem/virtio_pci.ko"
install -m 0644 "$out/drivers/virtio/virtio_pci_legacy_dev.ko" "$mem/virtio_pci_legacy_dev.ko"
install -m 0644 "$out/drivers/virtio/virtio_pci_modern_dev.ko" "$mem/virtio_pci_modern_dev.ko"
install -m 0644 "$out/drivers/block/virtio_blk.ko" "$mem/virtio_blk.ko"
(cd "$mem" && find . -print0 | LC_ALL=C sort -z | cpio --null -o -H newc --owner=0:0 --quiet | gzip -n) > "$ev/repair/memcomp_repair2_initrd.cpio.gz"

ven=/root/k90u_repair2_vendor_initrd
rm -rf "$ven"
mkdir -p "$ven/gki" "$ven/vendor"
install -m 0755 /root/k90u_clean_qemu_initrd/init "$ven/init"
for m in cfg80211.ko mac80211.ko; do install -m 0644 "$vendor_stock/$m" "$ven/vendor/$m"; done
for m in zsmalloc.ko zram.ko; do install -m 0644 "$stock/$m" "$ven/vendor/$m"; done
install -m 0644 "$stock/rfkill.ko" "$ven/gki/rfkill.ko"
install -m 0644 "$stock/libarc4.ko" "$ven/gki/libarc4.ko"
(cd "$ven" && find . -print0 | LC_ALL=C sort -z | cpio --null -o -H newc --owner=0:0 --quiet | gzip -n) > "$ev/repair/vendor_repair2_initrd.cpio.gz"

comb=/root/k90u_repair2_combined_initrd
rm -rf "$comb"
mkdir -p "$comb"
cp -a "$mem/." "$comb/"
install -m 0755 "$ev/repair/combined_init.bin" "$comb/init"
mkdir -p "$comb/vendor"
install -m 0644 "$stock/zsmalloc.ko" "$comb/vendor/zsmalloc.ko"
install -m 0644 "$stock/zram.ko" "$comb/vendor/zram.ko"
(cd "$comb" && find . -print0 | LC_ALL=C sort -z | cpio --null -o -H newc --owner=0:0 --quiet | gzip -n) > "$ev/repair/combined_repair2_initrd.cpio.gz"

echo '--- variant-B initrd hashes ---'
sha256sum "$ev/repair/memcomp_repair2_initrd.cpio.gz" "$ev/repair/vendor_repair2_initrd.cpio.gz" "$ev/repair/combined_repair2_initrd.cpio.gz"
echo '--- byte-identical stock DLKM modules ---'
sha256sum "$ven/vendor/"*.ko "$ven/gki/"*.ko
echo '--- raw rebuilt virtio modules (no sign-file applied) ---'
sha256sum "$mem"/virtio*.ko
for m in "$mem"/virtio*.ko; do printf '%s signer=[' "$m"; modinfo -F signer "$m" || true; printf ']\n'; done
