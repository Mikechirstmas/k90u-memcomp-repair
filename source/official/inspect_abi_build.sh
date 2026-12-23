#!/bin/bash
set -o pipefail
repo=/root/k90u_official_work
echo '--- build tooling files ---'
find "$repo" -maxdepth 3 -type f \( -name 'build_utils.sh' -o -name '*symbollist*' -o -name 'build.sh' -o -name 'build_abi.sh' -o -name 'gen_autoksyms*' \) -print
echo '--- KMI symbol tooling ---'
find "$repo/scripts" -maxdepth 3 -type f \( -name '*kmi*' -o -name '*symbol*' -o -name '*abi*' \) -print | head -50
echo '--- trimmed files count/size ---'
wc -l "$repo/android/abi_gki_aarch64" "$repo/android/abi_gki_aarch64_qcom" "$repo/android/abi_gki_aarch64_xiaomi" "$repo/android/abi_gki_aarch64.stg" "$repo/android/abi_gki_protected_exports_aarch64"
echo '--- qcom list head ---'
head -20 "$repo/android/abi_gki_aarch64_qcom"
echo '--- gki list head ---'
head -20 "$repo/android/abi_gki_aarch64"
