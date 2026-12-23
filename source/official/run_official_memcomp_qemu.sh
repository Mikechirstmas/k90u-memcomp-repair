#!/bin/bash
# Disposable TCG guest only: no host swap, no phone, no persistent guest disk.
set -o pipefail
tag=${1:-official_memcomp}
ev=/mnt/e/test/k90u_revalidation
image=${2:-/root/k90u_memcomp_official_out/arch/arm64/boot/Image}
disk=/root/k90u_official_memcomp_swap_${tag}.raw
log="$ev/qemu_${tag}.log"
rm -f "$disk"
fallocate -l 256M "$disk"
chmod 0600 "$disk"
# Signature is written only to the disposable guest image, never host swap.
/usr/sbin/mkswap -f "$disk" >/dev/null
timeout 180 qemu-system-aarch64 -M virt -cpu cortex-a57 -nographic -no-reboot \
  -smp 2 -m 2048 -kernel "$image" \
  -initrd "$ev/official_memcomp_initrd.cpio.gz" \
  -drive file="$disk",format=raw,if=none,id=guestswap \
  -device virtio-blk-pci,drive=guestswap \
  -append 'console=ttyAMA0 earlycon=pl011,0x9000000 rdinit=/init panic=1 memcomp_selftest.allow_swapoff=1' \
  > "$log" 2>&1
rc=$?
echo "QEMU_RUNTIME_RC=$rc"
rm -f "$disk"
echo '--- build identity ---'
grep -m1 '^\[.*Linux version ' "$log" || true
echo '--- harness results ---'
grep -E '^MCINIT (module loaded|created /dev/vda|swapon|repetitions completed|iteration=(1/25|25/25)|end runtime)|^# Totals:|^not ok|reboot: Power down' "$log" | tail -10
printf 'nonzero_iterations='; grep -E '^MCINIT iteration=' "$log" | grep -vc 'code=0' || true
printf 'selftest_tap_exit_ok_rows='; grep -c '^# Totals: pass:8 fail:0 xfail:0 xpass:0 skip:0 error:0' "$log" || true
printf 'full_checks='; grep -E '^ok ([1-8]) ' "$log" | grep -vc '# SKIP' || true
printf 'module_load_failures='; grep -Ec 'disagrees about version|finit_module.*(Permission denied|Exec format error|Invalid argument)|Unknown symbol|module verification failed' "$log" || true
printf 'panic_or_bug='; grep -Ec 'Kernel panic|Oops:|BUG:|Internal error|Call trace:' "$log" || true
echo '--- memcomp binding/stats ---'
grep -E -m6 'memcomp: using|^MCSTAT summary|^[0-9]+ [0-9]+ [0-9]+ *$' "$log" || true
sha256sum "$log"
