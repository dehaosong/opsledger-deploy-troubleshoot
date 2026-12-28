#!/usr/bin/env bash
# 把参考解应用到初始 workspace 上：
#   bash ref-solution/apply.sh
set -euo pipefail
cd "$(dirname "$0")/.."

git apply -p1 ref-solution/solution.patch
echo "[ok] 参考解已应用到 workspace/（需要回滚：git checkout -- workspace）"