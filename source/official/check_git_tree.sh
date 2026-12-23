#!/bin/bash
repo=/home/hao/k90u_ack_0908354
echo "staged=$(git -C "$repo" ls-files | wc -l)"
echo "files=$(find "$repo" -path "$repo/.git" -prune -o -type f -print | wc -l)"
echo "symlinks=$(find "$repo" -path "$repo/.git" -prune -o -type l -print | wc -l)"
echo 'ignored/untracked sample:'
git -C "$repo" status --short --ignored | grep '^!!' | head -12
