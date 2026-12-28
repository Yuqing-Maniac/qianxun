#!/bin/sh
# Top-level entry for the Kylin / Linux portable archive.
# The archive root is this script plus the sibling qianxun/ folder.
# No root, no installer. The first launch writes a desktop shortcut.
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP=$HERE/qianxun
ENTRY=$HERE/qianxun.sh
if [ ! -f "$APP/app/qianxun.py" ] || [ ! -f "$APP/qianxun.sh" ]; then
  printf '%s\n' '请把 qianxun.sh 和旁边的 qianxun 文件夹放在一起，不要只拷走脚本。' >&2
  exit 1
fi

exec sh "$APP/qianxun.sh" "$@"
