#!/bin/bash
for p in /root/k90u_clean_base/certs/signing_key.pem /root/k90u_clean_base/certs/signing_key.x509 /root/k90u_baseline_out/certs/signing_key.pem /root/k90u_baseline_out/certs/signing_key.x509; do
  ls -l "$p" 2>&1
done
grep -Ei 'sign-file|openssl|certificate|signing_key|private key' /root/k90u_baseline_out/build.log | head -20
echo ---sections---
readelf -SW /root/k90u_baseline_out/net/rfkill/rfkill.ko | grep -E 'module|signature' | head -15
echo ---openssl---
command -v openssl
openssl version
echo ---sign-file---
ls -l /root/k90u_clean_base/scripts/sign-file /root/k90u_clean_base/scripts/extract-cert 2>&1
file /root/k90u_clean_base/scripts/sign-file /root/k90u_clean_base/scripts/extract-cert 2>&1
