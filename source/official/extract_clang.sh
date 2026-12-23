#!/bin/bash
set -uo pipefail
dest=/root/official_clang_r510928
mkdir -p "$dest"
tar -xzf /mnt/e/test/k90u_revalidation/clang-r510928.tar.gz -C "$dest"
rc=$?
echo "TAR_EXTRACT_RC=$rc"
if [ "$rc" -eq 0 ]; then
  du -sh "$dest"
  "$dest/bin/clang" --version
  find "$dest" -type f | wc -l
fi
exit "$rc"
