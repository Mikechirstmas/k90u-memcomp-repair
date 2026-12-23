#!/bin/bash
for r in /root/k90u_patch_repo_exact /root/k90u_patch_repo; do
  echo "=== $r ==="
  git -c safe.directory="$r" -C "$r" status --short | head -12
  git -c safe.directory="$r" -C "$r" log -2 --oneline
done
echo ---memcomp paths---
find /root/k90u_patch_repo_exact -maxdepth 4 -iname '*memcomp*' -print | head -50
echo ---root candidates---
find /root -maxdepth 2 -type d -iname '*work66*' -o -maxdepth 2 -type d -iname '*Redmi*k90u*' 2>/dev/null | head -20
