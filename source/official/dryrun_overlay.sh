#!/bin/bash
cd /root/k90u_prod_memcomp || exit 1
patch -p1 --dry-run --forward --batch < /root/k90u_memcomp_overlay/prior_semantic.diff > /root/k90u_memcomp_overlay/dryrun.log 2>&1
rc=$?
echo PATCH_RC=$rc
grep -E '^(patching file|checking file)|FAILED|Hunk .*FAILED|Reversed|can.t find file|malformed' /root/k90u_memcomp_overlay/dryrun.log | tail -180
