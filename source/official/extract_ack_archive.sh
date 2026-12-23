#!/bin/bash
set -e
dest=/home/hao/k90u_ack_0908354
if [ -e "$dest" ]; then
  echo "DEST_ALREADY_EXISTS $dest"
  exit 2
fi
mkdir "$dest"
tar -xzf /mnt/e/test/k90u_revalidation/official_kernel_common_0908354.tar.gz -C "$dest"
rc=$?
echo "EXTRACT_RC=$rc"
du -sh "$dest"
find "$dest" -type f | wc -l
