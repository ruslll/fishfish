#!/usr/bin/env bash
# 闲鱼 session 失效提醒
# 每天 08:00 跑：检查 session 年龄，>40h 提醒重扫
set -e
cd /c/tools/market-monitor

if [ ! -f xianyu-session.json ]; then
  echo "⚠️ 闲鱼 session 文件不存在，请运行 python xianyu-login.py 重新扫码登录"
  exit 0
fi

# Python 算年龄（h）
python -c "
import os, time
sf = r'C:\\tools\\market-monitor\\xianyu-session.json'
age_h = (time.time() - os.path.getmtime(sf)) / 3600
if age_h > 40:
    print(f'⚠️ 闲鱼 session 即将过期（{age_h:.0f}h/48h），请运行 python xianyu-login.py 重新扫码')
elif age_h > 36:
    print(f'⚠️ 闲鱼 session 还剩 {48-age_h:.0f}h，建议今天重扫一次')
else:
    print(f'✅ 闲鱼 session 还剩 {48-age_h:.0f}h，无需处理')
"
