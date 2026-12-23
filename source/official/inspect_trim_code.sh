#!/bin/bash
repo=/home/hao/k90u_ack_0908354
sed -n '105,155p' "$repo/scripts/Makefile.modpost"
echo '---'
sed -n '20,55p' "$repo/kernel/module/Makefile"
echo '--- refs ---'
grep -R -n -E 'gen_autoksyms|CONFIG_TRIM_UNUSED_KSYMS' "$repo/scripts" "$repo/Makefile" "$repo/init" 2>/dev/null | head -70
