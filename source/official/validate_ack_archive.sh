#!/bin/bash
set -o pipefail
ARCHIVE=/mnt/e/test/k90u_revalidation/official_kernel_common_0908354.tar.gz
MEMBERS=/tmp/ack0908354_members.txt
df -h /root /mnt/e | sed -n '1,5p'
rm -f "$MEMBERS"
tar -tzf "$ARCHIVE" > "$MEMBERS"
rc=$?
echo "TAR_LIST_RC=$rc"
wc -l "$MEMBERS"
grep -E '(^|/)Makefile$' "$MEMBERS" | head -8
cp "$MEMBERS" /mnt/e/test/k90u_revalidation/official_ack_members.txt
