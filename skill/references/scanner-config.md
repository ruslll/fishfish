# batch-XX.json 配置规范

## 字段定义

```json
{
  "name": "早间批-A1695+SSD前3",
  "chat_id": "oc_6f35f704da90055606a72fab813f076d",
  "min_discount": 0.30,           // 最低折扣（0.30 = 30% off 才推）
  "min_score": 60,                // 最低性价比分（0-100）
  "min_seller_sold": 100,         // 卖家最低已售件数
  "min_seller_rating": 95,        // 卖家最低好评率
  "require_3c_cert": true,        // 充电宝类是否强制 3C 认证
  "products": [
    {
      "keyword": "安克 能量舱 A1695",
      "new_price": 1499,           // 新品零售价
      "category": "power_bank",    // 引用 category-rules.md
      "condition_required": "S",   // S/A/B/C/X，限定最低成色
      "min_score_override": 70     // 该商品单独阈值（可选）
    }
  ]
}
```

## 字段优先级

```
1. product.min_score_override   （单商品最高优先级）
2. min_score                    （批次默认）
3. min_discount                 （折扣兜底）
4. require_3c_cert              （品类必看）
5. min_seller_sold / rating     （卖家兜底）
```

## 4 个 batch 当前配置

| batch | 时间 | 商品数 | 用途 |
|---|---|---|---|
| batch-morning | 09:00 | 6 | 早间热门扫（能量舱 + SSD 前 3） |
| batch-noon | 12:00 | 3 | 中间时段（SSD 后 2 + HUB） |
| batch-evening | 18:00 | 5 | 晚间全量复核 |
| batch-night | 21:00 | 4 | 夜间剩余 |

## 调参标准

| 你想…… | 改哪个字段 |
|---|---|
| 推得更严 | min_score: 60 → 75 |
| 推得更广 | min_discount: 0.30 → 0.15 |
| 排掉小卖家 | min_seller_sold: 100 → 500 |
| 排掉官翻 | 每个 product 加 `condition_required: "S"` |
| 排掉无 3C 认证 | `require_3c_cert: true`（仅充电宝生效） |

## 加新商品步骤

```json
{
  "keyword": "英睿达 X9 Pro 2TB",
  "new_price": 900,
  "category": "ssd",
  "condition_required": "S"
}
```

加到 `products` 数组末尾。如果新加品类，**先**写 `references/category-rules.md` 新章节，**再**改 batch。
