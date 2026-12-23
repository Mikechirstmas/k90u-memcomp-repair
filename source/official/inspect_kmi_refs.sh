#!/bin/bash
set -o pipefail
repo=/root/k90u_official_work
echo '--- references to xiaomi ABI list ---'
grep -R -n --include='build.config*' --include='*.bzl' --include='BUILD*' --include='*.sh' 'abi_gki_aarch64_xiaomi' "$repo" 2>/dev/null | head -30
echo '--- KMI refs in build configs ---'
grep -R -n --include='build.config*' -E 'GKI_KMI_SYMBOL_LIST|KMI_SYMBOL_LIST=' "$repo" 2>/dev/null | head -70
echo '--- generated artifacts preexisting ---'
find "$repo" -maxdepth 3 -type f \( -name 'Module.symvers' -o -name 'vmlinux.symvers' -o -name 'abi_symbollist.raw' -o -name '*.config' \) -print | head -30
