#!/bin/bash
echo ---baseline-config---
grep -E '^CONFIG_(MODULE_SIG|SYSTEM_TRUSTED|SECONDARY_TRUSTED|SYSTEM_REVOCATION|MODULE_COMPRESS|MODULES=|MODVERSIONS)' /root/k90u_baseline_out/.config
echo ---stock-config---
grep -E '^CONFIG_(MODULE_SIG|SYSTEM_TRUSTED|SECONDARY_TRUSTED|SYSTEM_REVOCATION|MODULE_COMPRESS|MODULES=|MODVERSIONS)' /mnt/e/test/memcomp_k90u/extracted/stock_kernel.config
echo ---source---
grep -R -n 'exports protected symbol' /root/k90u_clean_base/kernel /root/k90u_clean_base/scripts 2>/dev/null | head -10
for desc_path in \
  'stock-rfkill:/root/k90u_stock_dlkm/tree_system/flatten/lib/modules/rfkill.ko' \
  'stock-zram:/mnt/e/test/k90u_revalidation/ramdisk_tree/lib/modules/zram.ko' \
  'rebuilt-rfkill:/root/k90u_baseline_out/net/rfkill/rfkill.ko'; do
  desc=${desc_path%%:*}; path=${desc_path#*:}
  echo "---$desc---"
  modinfo -F signer "$path"
  modinfo -F sig_id "$path"
  modinfo -F sig_key "$path"
done
