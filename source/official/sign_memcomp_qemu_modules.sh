#!/bin/bash
# QEMU-ONLY: sign copies of rebuilt transport modules with the embedded public
# key's matching build-time private key generated inside this build directory.
# Original build outputs are untouched. This does not sign/install for a phone.
set -euo pipefail
o=/root/k90u_memcomp_official_out
d="$o/qemu_test_signed"
mkdir -p "$d"
for path in drivers/virtio/virtio_pci_legacy_dev.ko \
            drivers/virtio/virtio_pci_modern_dev.ko \
            drivers/virtio/virtio_pci.ko drivers/block/virtio_blk.ko; do
    name=$(basename "$path")
    "$o/scripts/sign-file" sha1 "$o/certs/signing_key.pem" \
      "$o/certs/signing_key.x509" "$o/$path" "$d/$name"
done
sha256sum "$d"/*.ko
for m in "$d"/*.ko; do
    printf '%s signer=' "$(basename "$m")"
    modinfo -F signer "$m"
done
