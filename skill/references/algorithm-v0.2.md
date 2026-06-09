# 二手商品评估算法 v0.2 — 数学推导

## 输入字段

```
For each candidate item:
  new_price         # 新品零售价（来自新品电商或官方）
  age_months        # 距发布月数
  condition         # S/A/B/C/拆机
  used_price        # 闲鱼当前价
  market_price      # 同款近 7 日成交均价（可空）
  seller_credit     # 极好/优秀/良好/较差
  seller_sold       # 已售件数
  seller_rating     # 好评率 %
  desc_keywords     # 描述里出现的关键词列表
  img_count         # 实物图数
  inspection        # 支持验货/拒绝验货
  category          # 品类：power_bank / ssd / hub / ...
```

## Step 1: 理论残值

```python
def depreciation_rate(age_months):
    if age_months <= 6:   return 0.30
    if age_months <= 12:  return 0.40
    if age_months <= 24:  return 0.55
    if age_months <= 36:  return 0.70
    if age_months <= 48:  return 0.80
    return 0.88

def condition_coef(cond):
    return {
        'S': 0.92,    # 全新未拆
        'A': 0.82,    # 准新
        'B': 0.70,    # 正常使用
        'C': 0.40,    # 战损
        'X': 0.20,    # 拆机
    }.get(cond, 0.50)

theoretical_value = new_price * (1 - depreciation_rate(age_months)) * condition_coef(condition)
```

## Step 2: 市场校准

```python
if market_price is not None and market_price > 0:
    ref_price = market_price
else:
    ref_price = theoretical_value  # 兜底

discount = 1 - (used_price / ref_price)

# 评级
if discount >= 0.30:    market_grade = 'A'  # 真好价
elif discount >= 0.15:  market_grade = 'B'  # 正常
else:                   market_grade = 'C'  # 偏贵
```

## Step 3: 可信度评分

```python
credit_score = 0
credit_score += {'极好': 30, '优秀': 20, '良好': 0, '较差': -50, '一般': -50}.get(seller_credit, -50)

if seller_sold >= 1000:  credit_score += 20
elif seller_sold >= 100: credit_score += 10
elif seller_sold >= 10:  credit_score += 0
else:                     credit_score -= 20

if seller_rating >= 98:   credit_score += 15
elif seller_rating >= 95: credit_score += 5
else:                     credit_score -= 20

# 描述关键词
desc_pos = ['全新未拆封', '塑封', '未激活', '支持验货', '准新', '九成新', '自用', '闲置']
desc_neg = ['官翻', '翻新', '捡的', '中奖', '朋友送', '拆机', '主板', '料板', '矿盘', '外贸尾单']
for kw in desc_pos:
    if kw in desc_text: credit_score += 5
for kw in desc_neg:
    if kw in desc_text: credit_score -= 10  # 官翻要明示所以只扣 10，"捡的"这种扣 30
if '捡的' in desc_text or '中奖' in desc_text or '朋友送' in desc_text:
    credit_score -= 20  # 额外扣

# 实物图
if img_count >= 3:   credit_score += 10
elif img_count == 0: credit_score -= 20

# 验货
if inspection == 'support': credit_score += 10
elif inspection == 'reject': credit_score -= 30
```

## Step 4: 性价比综合分

```python
# 折扣分（0-60）
discount_score = max(0, min(60, discount * 100 * 0.6))  # 30% off = 18, 50% off = 30

# 卖家分归一化（-100~+100 → 0-40）
seller_normalized = max(0, min(40, (credit_score + 100) / 200 * 40))

total_score = discount_score + seller_normalized

if total_score >= 80:    grade = 'A'  # 强烈推荐
elif total_score >= 60:  grade = 'B'  # 可考虑
elif total_score >= 40:  grade = 'C'  # 不值得
else:                    grade = 'D'  # 跳过
```

## Step 5: 品类专项

每个品类有附加分和否决项，详见 `category-rules.md`。

```python
# 示例：充电宝
if category == 'power_bank':
    if '3C 认证' in desc_text or '3C认证' in desc_text:
        total_score += 20
    if 'PD3.1' in desc_text or '100W' in desc_text:
        total_score += 10
    if '拆机' in desc_text or '主板' in desc_text or '料板' in desc_text:
        total_score -= 50
        grade = 'D'  # 一票否决
```

## 输出 schema

```json
{
  "item_id": "1051614944307",
  "title": "Anker Zolo 能量舱",
  "used_price": 346,
  "new_price": 1499,
  "theoretical_value": 965,
  "discount": 0.64,
  "grade": "A",
  "total_score": 95,
  "reasoning": "64% off + 7年老店637件99%好评 + 全新未拆 + 3C认证",
  "url": "https://www.goofish.com/item?id=1051614944307"
}
```

## 升级日志

- v0.1 (2026-06-09 上午)：手写五步法，凭经验
- v0.2 (2026-06-09 下午)：加数学公式 + 折旧率表 + 成色系数表，结构化字段
- v0.3 (待)：加同款近 7 日成交价（市场修正）
- v0.4 (待)：加用户心理价位（个性化折扣阈值）
- v0.5 (待)：ML 模型训（用历史成交价训练折扣区间）
