#!/bin/bash
# Disposable TCG guest only. No host swap, no phone, no persistent guest disk.
set -o pipefail
ev=/mnt/e/test/k90u_revalidation/repair
image=${1:-$ev/Image.repair1.img}
tag=${2:-repair1}
initrd=${3:-$ev/memcomp_repair_initrd.cpio.gz}
disk=/root/k90u_repair_memcomp_swap_${tag}.raw
log="$ev/qemu_memcomp_${tag}.log"
rm -f "$disk" "$log"
fallocate -l 256M "$disk" || exit 90
chmod 0600 "$disk"
/usr/sbin/mkswap -f "$disk" >/dev/null || exit 91
timeout 180 qemu-system-aarch64 -M virt -cpu cortex-a57 -nographic -no-reboot \
  -smp 2 -m 2048 -kernel "$image" \
  -initrd "$initrd" \
  -drive file="$disk",format=raw,if=none,id=guestswap \
  -device virtio-blk-pci,drive=guestswap \
  -append 'console=ttyAMA0 earlycon=pl011,0x9000000 rdinit=/init panic=1 memcomp_selftest.allow_swapoff=1' \
  > "$log" 2>&1
rc=$?
echo "QEMU_RUNTIME_RC=$rc"
rm -f "$disk"
echo '--- build identity ---'
grep -m1 'Linux version ' "$log" || true
grep -m1 'memcomp: using' "$log" || true
echo '--- harness results ---'
grep -E '^MCINIT (module loaded|created /dev/vda|swapon|repetitions completed|iteration=(1/25|25/25)|end runtime)|^# Totals:|^not ok|reboot: Power down' "$log" | tail -10
printf 'nonzero_iterations='; grep -E '^MCINIT iteration=' "$log" | grep -vc 'code=0' || true
printf 'selftest_tap_full_pass_rows='; grep -c '^# Totals: pass:8 fail:0 xfail:0 xpass:0 skip:0 error:0' "$log" || true
printf 'full_checks='; grep -E '^ok ([1-8]) ' "$log" | grep -vc '# SKIP' || true
printf 'fatal_module_load_markers='; grep -Ec 'disagrees about version|finit_module.*(Permission denied|Exec format error|Invalid argument)|Unknown symbol' "$log" || true
printf 'verification_taint_lines='; grep -Ec 'module verification failed: signature and/or required key missing - tainting kernel' "$log" || true
printf 'panic_or_bug='; grep -Ec 'Kernel panic|Oops:|BUG:|Internal error|Call trace:' "$log" || true
echo '--- memcomp binding/stats ---'
grep -E -m6 '^MCSTAT summary' "$log" || true
sha256sum "$log"
exit "$rc"
