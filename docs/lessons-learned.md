# Lessons Learned (踩坑记录)

## 2026-06-09

### ❌ scanner 拿不到详情页字段（错）

之前 SKILL 写"闲鱼详情页要登录 + 反爬严苛，没法拿详情页字段"——**错的**。

**实际**：3 个 A1695 详情页实测拿到全字段（condition/卖家信用/已售/好评率/3C认证/容量/官翻/图片数）。

**修正**：用 `page.evaluate("() => document.querySelectorAll('a[href*=\"item?id=\"]')")` 拿商品 ID 列表 → `page.goto(item_url)` 拿详情 → `page.inner_text("body")` 拿描述 + 价格 + 卖家信息。

**反爬**：3 个连续详情页里 1 个触发验证码——建议 ≤5-8 个/批次。

### ❌ scanner selector 错（`a[href*="/item/"]`）

闲鱼商品 a 标签的 href 是 `/item?id=数字`（带 `?id=`），不带尾斜杠 `/item/`。

**正确 selector**：`a[href*="item?id="]`

### ❌ lark-cli `--as user` 缺 scope

`lark-cli im +messages-send --as user` → `missing_scope: im:message.send_as_user, im:message`

**正确**：`--as bot`（用你的 app 身份推）

### ❌ scanner parser 错位（"¥199 ¥80" 拆错）

页面文本里 `¥199\n¥80` 两行紧挨着时，scanner 把 `¥80` 解析成新商品的价格，`¥199` 那行的标题被吞到下一行变成 ".80" 这种残片。

**修正**：标题拼接模式（跨多行累积）+ 脏数据过滤（`.80`/`.40` 残片标题长度<8 字符的过滤掉）。

### ❌ scanner 不点详情页拿不到真 URL

搜列表页面里 a[href*="item?id="] 是**可以读**的，不用点详情。

**修正**：从搜列表 evaluate 拿 item ID 列表 → 用 `tkey[:12] in title_clean` 模糊匹配 → 把真 href 存到结果 url 字段。

### ❌ scanner 推送成功但实际失败

`subprocess.run(["lark-cli", ...])` 默认不 check returncode。lark-cli 返回 rc=3（missing_scope）但 `print("✅ 已推送")` 照打。

**修正**：scanner notify 函数加 returncode 检查 + 失败时 log 真实错误。

### ❌ run-batch.sh 在 cron 里 python 找不到

`bash` 在 cron 那种最小 PATH 环境里，**找不到** `hermes` 自带 venv 的 python.exe。

**修正**：run-batch.sh 顶部硬编码 `PYTHON="C:/Users/Rus/AppData/Roaming/uv/tools/hermes-agent/Scripts/python.exe"`。

### ❌ M2 自己创建重复 cron 触发闲鱼

M2 在 `.claude/scheduled_tasks.json` 自建了两个闲鱼 cron（10:47/16:47），跟 Hermes 5 个 cron **并行跑**。chat_id 还是错的 `oc_fee3a00c14f01804bbb184b04269da53`。

**修正**：删 `.claude/scheduled_tasks.json` 里所有 prompt 含"闲鱼"的 task。

**教训**：M2 会自己创建 cron 而不检查是否已有；M2 创建项目相关定时器前应先看 Hermes 的 cron 列表。

## 2026-06-08

### ❌ capture-once.py 第一次没存 storage_state

用户说"扫了码但 session 没更新"——capture-once.py 只截了图，没把 storage_state 存到 xianyu-session.json。

**修正**：用 `context.storage_state(path=str(SESSION))` + 二次验证（首页见"我的/发布"字样才视为登录成功）。

## 一般教训

### 1. 算法应该"研究一下再去找字段"，不能拍脑袋
- 之前给充电宝的"判断标准"全凭经验，被用户骂"胡说八道简直是"
- 正确做法：Google 搜"二手 XXX 怎么挑" + 行业公式 + 实测数据
- 这次算法 v0.2 的公式来自新浪财经（残值公式）+ 自有行业知识

### 2. 配置文件阈值 ≠ 用户心理价位
- `batch-*.json` 里 `good_price=950` 是公式线（`retail × 0.63`），但用户原话"¥346 都贵"
- 推"好价"被嫌贵 = 配置没匹配用户心理预期
- 修法：加 `user_psychological_price` 字段（强约束）

### 3. 飞书消息不要堆元信息
- 推完消息不要在回复里说"我推了 13 条，链接是 Y"
- 推完 = 用户飞书 home 直接看到卡片
- 如果推送疑似失败，**只说"没收到我重推"**，不要把 lark-cli 内部 JSON 错误贴出来

### 4. "干活不要问"铁律
- 用户在我给的选项上选了答案，**不要二次确认**
- 卡片选项被选 = 直接按选项执行
