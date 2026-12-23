#!/bin/bash
# Load byte-identical extracted Xiaomi zsmalloc/zram (plus dependencies) on the
# repaired official kernel. Disposable TCG guest, no phone and no host device.
set -o pipefail
ev=/mnt/e/test/k90u_revalidation/repair
image=${1:-$ev/Image.repair1.img}
tag=${2:-repair1}
initrd=${3:-$ev/vendor_repair_initrd.cpio.gz}
log="$ev/qemu_vendor_${tag}.log"
rm -f "$log"
timeout 150 /usr/bin/qemu-system-aarch64 -M virt -cpu cortex-a57 -nographic -no-reboot \
  -smp 2 -m 2048 -kernel "$image" -initrd "$initrd" \
  -append 'console=ttyAMA0 earlycon=pl011,0x9000000 rdinit=/init panic=1' >"$log" 2>&1
rc=$?
echo "QEMU_RC=$rc"
grep -m1 'Linux version ' "$log" || true
grep -E '^CLEAN_INIT |disagrees about version|Unknown symbol|Invalid module format|finit_module|module verification failed|Kernel panic|reboot: Power down' "$log" | tail -40 || true
printf 'vendor_load_success_markers='; grep -Ec '^CLEAN_INIT LOAD /vendor/(zsmalloc|zram)\.ko rc=0' "$log" || true
printf 'summary_pass='; grep -c '^CLEAN_INIT SUMMARY failures=0 .*vendor_modules_loaded=PASS zram_io=PASS' "$log" || true
printf 'panic_or_oops='; grep -Ec 'Kernel panic|Oops:|BUG:|Internal error|Call trace:' "$log" || true
sha256sum "$log"
exit "$rc"
