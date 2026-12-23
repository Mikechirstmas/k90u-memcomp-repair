#!/bin/bash
set -u
Z=/root/k90u_stock_dlkm/tree_system/flatten/lib/modules/zsmalloc.ko
echo '=== stock zsmalloc symbol table ==='
nm -g "$Z" 2>/dev/null | grep -E ' zs_|__ksymtab|__kcrctab' | head -100
echo '=== stock kallsyms names via strings ==='
strings -a "$Z" | grep -E '^zs_[a-z_]+$' | sort -u
echo '=== memcomp zs usage ==='
grep -RIn --include='*.c' --include='*.h' -E '\bzs_(obj_write|create_pool|destroy_pool|malloc|free|map_object|unmap_object|pool_stats|compact|huge_class_size|lookup_class_index)\b' \
  /root/k90u_prod_memcomp/mm/memcomp.c \
  /root/k90u_prod_memcomp/mm/memcomp \
  /root/k90u_prod_memcomp/include/linux/memcomp.h | head -140
echo '=== zs_obj_write definitions/uses whole tree ==='
grep -RIn --include='*.c' --include='*.h' 'zs_obj_write' /root/k90u_prod_memcomp/mm /root/k90u_prod_memcomp/include | head -30
