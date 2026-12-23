#!/bin/bash
set -euo pipefail
base=/root/k90u_clean_base
off=/root/k90u_official_work
for f in arch/arm64/configs/gki_defconfig arch/arm64/configs/vendor/sun_perf.config arch/arm64/configs/vendor/warsaw_perf.config; do
  mkdir -p "$base/$(dirname "$f")"
  cp "$off/$f" "$base/$f"
  sha256sum "$base/$f"
done
cd "$base"
git diff --stat
