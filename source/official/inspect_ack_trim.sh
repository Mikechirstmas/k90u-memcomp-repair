#!/bin/bash
set -o pipefail
repo=/home/hao/k90u_ack_0908354
echo '--- trim/unused ksyms references ---'
grep -R -n -E 'abi_symbollist\.raw|TRIM_NONLISTED_KMI|UNUSED_KSYMS_WHITELIST' "$repo/scripts" "$repo/Makefile" "$repo/init" "$repo/kernel" "$repo/arch/arm64/Kconfig" "$repo/security" 2>/dev/null | head -80
echo '--- ACK android ABI files ---'
ls -la "$repo/android" | head -35
echo '--- gen_autoksyms ---'
ls -l "$repo/scripts/gen_autoksyms.sh" "$repo/scripts/gen-ksyms.sh" "$repo/scripts/kconfig/streamline_config.pl" 2>/dev/null || true
echo '--- tools available in ACK ---'
find "$repo/tools" -maxdepth 3 -type f -iname '*bzl*' -o -iname '*abi*' -o -iname '*symbollist*' | head -30
