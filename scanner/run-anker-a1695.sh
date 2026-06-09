#!/usr/bin/env bash
# 闲鱼好价盯梢 - 安克 A1695 能量舱充电宝
set -e
cd /c/tools/market-monitor

# 检查 session
if [ ! -f xianyu-session.json ]; then
  echo '{"level":"error","msg":"no session, run xianyu-login.py first"}'
  exit 0
fi

# 跑扫描
python market-scanner.py --config products/anker-a1695.json 2>&1
