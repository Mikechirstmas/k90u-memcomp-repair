#!/bin/bash
for p in /root/k90u_baseline_out/net/rfkill/rfkill.ko /root/k90u_stock_dlkm/tree_system/flatten/lib/modules/rfkill.ko /root/k90u_baseline_out/lib/crypto/libarc4.ko; do
  echo "--- $p size=$(stat -c %s "$p")"
  grep -aob 'Module signature appended' "$p" || echo no_trailer
done
echo ---build-sign-lines---
grep -E '^  SIGN|^  CERT|^  GENKEY' /root/k90u_baseline_out/build.log | head -20
grep -E '^CONFIG_MODULE_SIG_ALL|^CONFIG_MODULE_SIG_PROTECT|^CONFIG_MODULE_SIG_KEY=' /root/k90u_baseline_out/.config
ls -lh /root/k90u_baseline_out/scripts/sign-file /root/k90u_baseline_out/scripts/extract-cert
