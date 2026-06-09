#!/usr/bin/env bash
# 闲鱼好价盯梢 - 通用 batch runner
set -e

# 硬编码 hermes venv 的 python（cron 的 bash PATH 找不到 uv-managed python）
PYTHON="C:/Users/Rus/AppData/Roaming/uv/tools/hermes-agent/Scripts/python.exe"
if [ ! -f "$PYTHON" ]; then
  echo "[$(date '+%F %T')] FATAL: 找不到 python @ $PYTHON"
  exit 1
fi

cd /c/tools/market-monitor

BATCH="${1:-batch-morning}"

# 停止检查
if [ -f "stop.flag" ]; then
  echo "[$(date '+%F %T')] 闲鱼盯梢已被用户叫停 (stop.flag 存在)。本次不跑。"
  exit 0
fi

# 检查 session
if [ ! -f xianyu-session.json ]; then
  echo '{"level":"error","msg":"no session, run xianyu-login.py first"}'
  exit 0
fi

# 跑扫描 + 抓输出
OUT=$("$PYTHON" market-scanner.py --config "products/${BATCH}.json" 2>&1)
echo "$OUT"

# 触发提醒
if echo "$OUT" | grep -q "Session 已过期"; then
  echo ""
  echo "⚠️ 闲鱼 session 已被闲鱼服务器判过期（文件可能没到期），需重新扫码"
  echo "   运行: python C:\tools\market-monitor\xianyu-login.py"
fi
if echo "$OUT" | grep -q "触发验证码"; then
  echo ""
  echo "⚠️ 闲鱼触发风控（验证码），本批中止。明日再试。"
fi
