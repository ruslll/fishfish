# 🐟 fishfish

> 闲鱼好价扫描 + 二手商品评估算法的完整封装

## 名字由来

**fishfish** = 闲鱼（"闲鱼"拼音 xian yú 的"鱼"）+ fish（"鱼"的英文）。

闲鱼的 logo 就是一条鱼，这个项目是**鱼鱼**（fishfish）：
- 一条是**算法鱼**（deal-grader 评估好价）
- 一条是**扫描鱼**（market-scanner 自动抓商品）

两条鱼一起游，才能在闲鱼这片海里找到真正值得入手的商品。

## 这是什么

一个 **Skill（评估算法）+ Tool（扫描器）** 的整合项目，用来在闲鱼上找真正值得入手的二手商品。

- **Skill 层**：`deal-grader.py` 实现 v0.2 评估算法（残值公式 + 卖家信用 + 性价比综合分），可独立调用
- **Tool 层**：`market-scanner.py` 跑 Playwright 自动扫商品，调用 deal-grader 评分，推送飞书

## 算法核心

**性价比分 = (1 - 闲鱼价/市场价) × 60 + 卖家分归一×40 + 品类专项**

```
Step 1 估价        理论残值 = 新品价 × (1-折旧率) × 成色系数
Step 2 市场校准   闲鱼价/市场价 ≤ 0.7 = 真好价
Step 3 可信度     卖家信用 + 已售 + 好评率 + 描述风险
Step 4 性价比     综合分 ≥ 80 A / 60-79 B / 40-59 C / <40 D
Step 5 品类专项   充电宝看 3C 认证、SSD 看 4K 随机读写 等
```

完整数学推导：`skill/references/algorithm-v0.2.md`

## 目录结构

```
fishfish/
├── README.md                          ← 你在看
├── LICENSE                            MIT
├── skill/                             ← Skill 部分（可独立装到 ~/.hermes/skills/）
│   ├── SKILL.md                       主入口
│   ├── references/
│   │   ├── algorithm-v0.2.md          算法数学推导
│   │   ├── category-rules.md          5 品类（充电宝/SSD/HUB/耳机/镜头）准则
│   │   ├── scanner-config.md          batch-XX.json 配置规范
│   │   └── anti-fraud.md              闲鱼风控+骗子话术
│   ├── scripts/
│   │   └── deal-grader.py             独立评分模块（CLI + Python API）
│   └── templates/
│       ├── batch-morning.json         配置示例
│       └── graded-deal.json           评分后输出示例
├── scanner/                           ← Tool 部分（生产用）
│   ├── market-scanner.py              主扫描器（Playwright + 飞书推送）
│   ├── capture-once.py                闲鱼二维码登录
│   ├── check-session.sh               session 过期检查
│   ├── run-batch.sh                   cron 调用的 bash 包装
│   ├── products/                      batch-*.json 配置文件
│   └── probes/                        详情页抓取探针
├── tests/                             测试用例
│   ├── test_deal_grader.py            deal-grader 单元测试
│   └── test_batch_e2e.py              scanner 端到端测试
├── docs/                              设计文档
│   ├── architecture.md                整体架构
│   ├── changelog.md                   版本历史
│   └── lessons-learned.md             踩坑记录
└── .github/workflows/                 CI（待补）
```

## 快速使用

### 1. 算法独立评分（不需要 scanner）

```bash
git clone git@github.com:ruslll/fishfish.git
cd fishfish
pip install -e ".[test]"
playwright install chromium

# CLI
python -m fishfish.skill.scripts.deal_grader \
  --new-price 1499 --used-price 346 --age-months 6 --condition S \
  --credit 极好 --sold 637 --rating 99 \
  --desc "全新未拆封 Anker Zolo 能量舱 A1695 银色 3C 认证" \
  --img-count 5 --inspection support --category power_bank

# 或装包后
pip install -e .
fishfish-grade --new-price 1499 --used-price 346 ...
```

输出：

```json
{
  "total_score": 94.5,
  "grade": "A",
  "discount": 0.64,
  "seller_score": 80,
  "category_bonus": 20
}
```

### 2. 装成 Hermes Skill

```bash
cp -r skill/ ~/.hermes/skills/productivity/xianyu-deal-finder/
```

然后读 `skill/SKILL.md` 触发。

### 3. 跑扫描器

```bash
# 1. 装依赖
pip install -e ".[test]"
playwright install chromium

# 2. 闲鱼扫码登录（生成 session）
python -m fishfish.scanner.capture_once
# 或装包后
fishfish-login

# 3. 单次跑
python -m fishfish.scanner.market_scanner --config fishfish/scanner/products/batch-morning.json
# 或装包后
fishfish-scan --config fishfish/scanner/products/batch-morning.json

# 4. cron 跑（每天 4 次）
# 早 9:00 / 中 12:00 / 晚 18:00 / 夜 21:00
# 调用：bash fishfish/scanner/run-batch.sh batch-morning
```

## 添加新商品类目

skill 写了"适应性准则"——你只要说"加镜头"，skill 走 4 步：

1. 搜"二手镜头怎么挑"+"避坑"+"鉴别"
2. 提炼该品类的必看字段（序列号、防伪、镜片霉斑……）
3. 写新章节到 `skill/references/category-rules.md`
4. 在 batch-XX.json 产品条目加 `category: "lens"`

下次跑 scanner 自动套用。

## 跑测试

```bash
cd fishfish
pip install -e ".[test]"
pytest fishfish/tests/ -v
```

## CI

GitHub Actions 自动跑：
- **每次 push / PR**：3.11 + 3.12 跑 12 个单元测试
- **每次 release**：自动 build + publish 到 PyPI

查看 `.github/workflows/`。

## 贡献

PR 之前请看：
- `docs/architecture.md` — 整体架构
- `docs/lessons-learned.md` — 踩过的坑

## License

MIT
