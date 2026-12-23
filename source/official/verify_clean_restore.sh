#!/bin/bash
set -uo pipefail
orig=/home/hao/k90u_ack_0908354
base=/root/k90u_clean_base
for f in arch/arm64/configs/gki_defconfig; do
  cp "$orig/$f" "$base/$f"
done
find "$base/arch/arm64/configs/vendor" -type f -printf '%f\n' 2>/dev/null || true
rm -rf "$base/arch/arm64/configs/vendor"
echo '--- source tree comparison ---'
diff -qr --exclude=.git "$orig" "$base" | head -30
echo "DIFF_RC=${PIPESTATUS[0]}"
ls -ld "$orig/.git" "$base/.git" 2>&1 | head
