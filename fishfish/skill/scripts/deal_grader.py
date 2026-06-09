"""deal_grader - deal-grader.py 的桥接（文件名连字符 Python 无法直接 import）。"""
#!/usr/bin/env python3
"""
deal-grader.py — 二手商品评分算法独立模块

脱离 scanner 单独使用：
  python deal-grader.py --new-price 1499 --used-price 346 --age-months 6 --condition S \\
                        --credit 极好 --sold 637 --rating 99 \\
                        --desc "全新未拆封 3C 认证" --category power_bank

或者 Python API:
  from deal_grader import grade
  result = grade(item_dict)
"""
import argparse
import json
import sys
from typing import Optional


# ── 折旧率表（v0.2）───────────────────────────────────
def depreciation_rate(age_months: int) -> float:
    if age_months <= 6:   return 0.30
    if age_months <= 12:  return 0.40
    if age_months <= 24:  return 0.55
    if age_months <= 36:  return 0.70
    if age_months <= 48:  return 0.80
    return 0.88


# ── 成色系数表（v0.2）─────────────────────────────────
CONDITION_COEF = {
    "S": 0.92,    # 全新未拆
    "A": 0.82,    # 准新
    "B": 0.70,    # 正常使用
    "C": 0.40,    # 战损
    "X": 0.20,    # 拆机
}
CONDITION_DEFAULT = 0.50


# ── 卖家信用分（−100 ~ +100）─────────────────────────
def credit_score(credit: str, sold: int, rating: float,
                 desc: str, img_count: int, inspection: str) -> int:
    s = 0
    s += {"极好": 30, "优秀": 20, "良好": 0, "较差": -50, "一般": -50}.get(credit, -50)

    if sold >= 1000:   s += 20
    elif sold >= 100:  s += 10
    elif sold >= 10:   s += 0
    else:              s -= 20

    if rating >= 98:   s += 15
    elif rating >= 95: s += 5
    else:              s -= 20

    desc_pos = ["全新未拆封", "塑封", "未激活", "支持验货", "准新", "九成新", "自用", "闲置"]
    desc_neg = ["官翻", "翻新", "拆机", "主板", "料板", "矿盘", "外贸尾单", "P盘"]
    desc_too_bad = ["捡的", "中奖", "朋友送", "单位发的", "公司发的"]
    for kw in desc_pos:
        if kw in desc: s += 5
    for kw in desc_neg:
        if kw in desc: s -= 10
    for kw in desc_too_bad:
        if kw in desc: s -= 30

    if img_count >= 3:   s += 10
    elif img_count == 0: s -= 20

    if inspection == "support": s += 10
    elif inspection == "reject": s -= 30

    return max(-100, min(100, s))


# ── 品类专项（v0.2）────────────────────────────────────
CATEGORY_RULES = {
    "power_bank": {
        "must_have_bonus": [("3C 认证", 20), ("3C认证", 20),
                            ("PD3.1", 10), ("100W", 10), ("165W", 5)],
        "veto": ["拆机", "主板", "料板", "保护套", "收纳包"],
        "veto_score": -50,
    },
    "ssd": {
        "must_have_bonus": [("4K 随机", 10), ("TBW", 10), ("CrystalDiskInfo", 5),
                            ("通电次数", 5), ("保修", 15)],
        "veto": ["矿盘", "P盘", "拆机", "无保修"],
        "veto_score": -50,
    },
    "hub": {
        "must_have_bonus": [("雷电 4", 15), ("雷电4", 15), ("USB4", 15),
                            ("100W", 10), ("PD", 5)],
        "veto": ["USB-C 3.2", "虚标"],
        "veto_score": -20,
    },
    "earphone": {
        "must_have_bonus": [("序列号", 15), ("电池循环", 10)],
        "veto": ["外贸尾单", "工厂流出"],
        "veto_score": -50,
    },
    "lens": {
        "must_have_bonus": [("序列号", 15), ("防伪", 10), ("无霉", 10)],
        "veto": ["翻新", "霉斑", "进灰", "拆过"],
        "veto_score": -50,
    },
}


def category_bonus(category: str, desc: str) -> tuple:
    """返回 (bonus_score, veto_triggered)"""
    if not category or category not in CATEGORY_RULES:
        return 0, False
    rules = CATEGORY_RULES[category]
    bonus = 0
    for kw, val in rules["must_have_bonus"]:
        if kw in desc:
            bonus += val
    veto = any(v in desc for v in rules["veto"])
    return bonus, veto


# ── 综合评分（v0.2 主入口）───────────────────────────
def grade(item: dict) -> dict:
    """
    输入 item dict:
      new_price, used_price, age_months, condition
      credit, sold, rating, desc, img_count, inspection
      category (可选), market_price (可选)
    """
    new_price = item["new_price"]
    used_price = item["used_price"]
    age_months = item.get("age_months", 12)
    condition = item.get("condition", "B")
    market_price = item.get("market_price")

    # Step 1: 理论残值
    dep = depreciation_rate(age_months)
    coef = CONDITION_COEF.get(condition, CONDITION_DEFAULT)
    theoretical = round(new_price * (1 - dep) * coef, 2)

    # Step 2: 市场校准
    ref_price = market_price if market_price and market_price > 0 else theoretical
    discount = round(1 - (used_price / ref_price), 4) if ref_price > 0 else 0

    # Step 3: 卖家分
    seller = credit_score(
        item.get("credit", "良好"),
        item.get("sold", 0),
        item.get("rating", 95.0),
        item.get("desc", ""),
        item.get("img_count", 0),
        item.get("inspection", "unknown"),
    )

    # Step 4: 综合分
    discount_score = max(0, min(60, discount * 100 * 0.6))
    seller_normalized = max(0, min(40, (seller + 100) / 200 * 40))
    total = discount_score + seller_normalized

    # Step 5: 品类
    category = item.get("category")
    cat_bonus, veto = category_bonus(category, item.get("desc", ""))
    total += cat_bonus
    if veto:
        total = min(total, 30)  # 否决项 ≤ 30

    # 评级
    if total >= 80:    grade_lv = "A"
    elif total >= 60:  grade_lv = "B"
    elif total >= 40:  grade_lv = "C"
    else:              grade_lv = "D"

    return {
        "used_price": used_price,
        "new_price": new_price,
        "theoretical_value": theoretical,
        "market_price_used": market_price,
        "ref_price": ref_price,
        "discount": discount,
        "discount_score": round(discount_score, 1),
        "seller_score": seller,
        "seller_normalized": round(seller_normalized, 1),
        "category_bonus": cat_bonus,
        "veto_triggered": veto,
        "total_score": round(total, 1),
        "grade": grade_lv,
    }


# ── CLI ───────────────────────────────────────────────
def main():
    p = argparse.ArgumentParser(description="二手商品评分算法 v0.2")
    p.add_argument("--new-price", type=float, required=True)
    p.add_argument("--used-price", type=float, required=True)
    p.add_argument("--age-months", type=int, default=12)
    p.add_argument("--condition", choices=["S", "A", "B", "C", "X"], default="B")
    p.add_argument("--credit", default="良好", choices=["极好", "优秀", "良好", "较差", "一般"])
    p.add_argument("--sold", type=int, default=0)
    p.add_argument("--rating", type=float, default=95.0)
    p.add_argument("--desc", default="")
    p.add_argument("--img-count", type=int, default=0)
    p.add_argument("--inspection", default="unknown", choices=["support", "reject", "unknown"])
    p.add_argument("--category", default="", choices=["power_bank", "ssd", "hub", "earphone", "lens", ""])
    p.add_argument("--market-price", type=float, default=None)
    args = p.parse_args()

    result = grade({
        "new_price": args.new_price,
        "used_price": args.used_price,
        "age_months": args.age_months,
        "condition": args.condition,
        "credit": args.credit,
        "sold": args.sold,
        "rating": args.rating,
        "desc": args.desc,
        "img_count": args.img_count,
        "inspection": args.inspection,
        "category": args.category or None,
        "market_price": args.market_price,
    })
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
