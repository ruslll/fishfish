# Changelog

## v0.2.0 (2026-06-09)

### 升级
- 算法数学化：5 步法 → 残值公式 + 卖家评分 + 性价比综合分
- 加 5 品类（充电宝/SSD/HUB/耳机/镜头）
- 适应性准则：动态加品类
- deal-grader.py 独立模块（CLI + Python API）
- 12 个单元测试全过
- 详情页抓取（拿真商品 URL + 成色 + 卖家）

### 修复
- scanner parser bug：价格标题错位（"¥199 ¥80" 拆错）
- lark-cli 路径探测 + bot 身份
- run-batch.sh 硬编码 hermes venv python
- chat_id fallback 修正

### 文件
- `skill/SKILL.md` 主入口
- `skill/references/algorithm-v0.2.md` 数学推导
- `skill/references/category-rules.md` 5 品类准则
- `skill/references/scanner-config.md` 配置规范
- `skill/references/anti-fraud.md` 风控+骗子话术
- `skill/scripts/deal-grader.py` 独立评分模块
- `scanner/market-scanner.py` 主扫描器
- `scanner/capture-once.py` 扫码登录
- `tests/test_deal_grader.py` 12 单元测试

## v0.1.0 (2026-06-09 上午)

### 初始
- market-scanner.py 第一版
- 5 个 cron 跑 4 个 batch
- 推飞书 home

## Roadmap

### v0.3.0 (待)
- 同款近 7 日成交价（市场修正）
- 用户心理价位阈值
- 把 market-scanner.py 改造成"调用 deal-grader.grade()"

### v0.4.0 (待)
- 加 HUB/耳机/镜头 准则（先放占位）
- scanner 加 product title → category 自动匹配

### v0.5.0 (待)
- ML 模型：训练数据来自历史成交价
- 离线模式：不用 Playwright，导入历史 CSV 评分

### v1.0.0 (待)
- GitHub Actions CI（跑测试 + 语法检查）
- Docker 镜像
- 公开 benchmark 数据集
