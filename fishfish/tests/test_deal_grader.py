"""
deal-grader.py 单元测试

跑：python -m pytest tests/test_deal_grader.py -v
或：python tests/test_deal_grader.py
"""
import importlib
# 优先用包导入（pip install -e . 后可用），失败再 fallback 到文件路径
try:
    from fishfish.skill.scripts.deal_grader import (
        grade, depreciation_rate, CONDITION_COEF, credit_score, category_bonus,
    )
    CONDITION_DEFAULT = 0.50
except ImportError:
    import os, importlib.util
    HERE = os.path.dirname(os.path.abspath(__file__))
    # 兼容旧路径：tests/test_deal_grader.py → ../skill/scripts/deal-grader.py
    GRADER = os.path.join(HERE, '..', '..', 'skill', 'scripts', 'deal-grader.py')
    if not os.path.exists(GRADER):
        GRADER = os.path.join(HERE, '..', 'skill', 'scripts', 'deal-grader.py')
    spec = importlib.util.spec_from_file_location("deal_grader", GRADER)
    deal_grader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(deal_grader)
    grade = deal_grader.grade
    depreciation_rate = deal_grader.depreciation_rate
    CONDITION_COEF = deal_grader.CONDITION_COEF
    credit_score = deal_grader.credit_score
    category_bonus = deal_grader.category_bonus
    CONDITION_DEFAULT = deal_grader.CONDITION_DEFAULT


def condition_coef(c):
    return CONDITION_COEF.get(c, CONDITION_DEFAULT)


# ── 折旧率表 ────────────────────────────────────────────
def test_depreciation_rate():
    assert depreciation_rate(0) == 0.30
    assert depreciation_rate(3) == 0.30
    assert depreciation_rate(6) == 0.30
    assert depreciation_rate(7) == 0.40
    assert depreciation_rate(12) == 0.40
    assert depreciation_rate(13) == 0.55
    assert depreciation_rate(24) == 0.55
    assert depreciation_rate(25) == 0.70
    assert depreciation_rate(48) == 0.80
    assert depreciation_rate(60) == 0.88
    assert depreciation_rate(120) == 0.88
    print("✓ depreciation_rate OK")


# ── 成色系数 ────────────────────────────────────────────
def test_condition_coef():
    assert condition_coef("S") == 0.92
    assert condition_coef("A") == 0.82
    assert condition_coef("B") == 0.70
    assert condition_coef("C") == 0.40
    assert condition_coef("X") == 0.20
    print("✓ condition_coef OK")


# ── 卖家信用分（实测 A1695 银色全新 7年637件99%）────────
def test_credit_score_anker_silver():
    score = credit_score(
        credit="极好", sold=637, rating=99,
        desc="全新未拆封 Anker Zolo 能量舱 A1695 银色 3C 认证 支持验货",
        img_count=5, inspection="support",
    )
    # 信用 30 + 已售 10 + 好评 15 + 描述 5*3=15 + 图+10 + 验货+10 = 90
    assert score >= 80, f"expected ≥80, got {score}"
    print(f"✓ anker silver 7年637件99% → {score} (≥80)")


def test_credit_score_high_risk():
    score = credit_score(
        credit="较差", sold=2, rating=85,
        desc="朋友送的 自用便宜出",
        img_count=0, inspection="reject",
    )
    # 信用 -50 + 已售 -20 + 好评 -20 + 描述 -30 (朋友送) -20 (无图) -30 (拒验) = -170 → 截到 -100
    assert score <= -50, f"expected ≤-50, got {score}"
    print(f"✓ 高风险卖家 → {score} (≤-50)")


# ── 品类专项 ────────────────────────────────────────────
def test_category_bonus_power_bank():
    bonus, veto = category_bonus("power_bank", "全新未拆封 3C 认证 PD3.1 100W")
    assert veto is False
    assert bonus >= 30, f"expected ≥30, got {bonus}"  # 3C+20, PD3.1+10, 100W+10
    print(f"✓ power_bank 加分项 → {bonus} (≥30)")


def test_category_bonus_veto():
    bonus, veto = category_bonus("power_bank", "全新未拆封 拆机主板")
    assert veto is True
    print(f"✓ power_bank 拆机触发否决 → veto={veto}")


def test_category_bonus_ssd_mining():
    bonus, veto = category_bonus("ssd", "全新 矿盘")
    assert veto is True
    print(f"✓ ssd 矿盘触发否决 → veto={veto}")


# ── 端到端 grade() ──────────────────────────────────────
def test_grade_anker_silver():
    result = grade({
        "new_price": 1499,
        "used_price": 346,
        "age_months": 6,
        "condition": "S",
        "credit": "极好",
        "sold": 637,
        "rating": 99,
        "desc": "全新未拆封 Anker Zolo 能量舱 A1695 银色 3C 认证",
        "img_count": 5,
        "inspection": "support",
        "category": "power_bank",
    })
    assert result["grade"] == "A", f"expected A, got {result['grade']}"
    assert result["total_score"] >= 80, f"expected ≥80, got {result['total_score']}"
    assert result["discount"] >= 0.60
    print(f"✓ 银色 A1695 ¥346 → {result['grade']} {result['total_score']} (折扣 {result['discount']*100:.0f}%)")


def test_grade_official_refurb():
    result = grade({
        "new_price": 1499,
        "used_price": 349,
        "age_months": 6,
        "condition": "S",
        "credit": "良好",
        "sold": 1285,
        "rating": 98,
        "desc": "官翻新国标3C Zolo 能量舱 黑色 重新封包 支持验货",
        "img_count": 4,
        "inspection": "support",
        "category": "power_bank",
    })
    # 官翻应该被识别并降分
    assert result["total_score"] < 80
    print(f"✓ 官翻 A1695 ¥349 → {result['grade']} {result['total_score']}")


def test_grade_too_expensive():
    """太贵应该被否决"""
    result = grade({
        "new_price": 1499,
        "used_price": 1300,  # 87% of new = too expensive
        "age_months": 6,
        "condition": "S",
        "credit": "极好",
        "sold": 1000,
        "rating": 99,
        "desc": "全新",
        "img_count": 5,
        "inspection": "support",
        "category": "power_bank",
    })
    assert result["grade"] in ("C", "D"), f"expected C/D, got {result['grade']}"
    print(f"✓ 太贵 ¥1300 → {result['grade']} {result['total_score']}")


def test_grade_ssd_healthy():
    result = grade({
        "new_price": 550,
        "used_price": 200,  # 64% off
        "age_months": 12,
        "condition": "A",
        "credit": "极好",
        "sold": 500,
        "rating": 99,
        "desc": "铠侠 XD20 1TB 通电次数低 4K 随机读写好 TBW 剩余 高",
        "img_count": 5,
        "inspection": "support",
        "category": "ssd",
    })
    assert result["grade"] in ("A", "B"), f"expected A/B, got {result['grade']}"
    print(f"✓ 健康 SSD ¥200 → {result['grade']} {result['total_score']}")


def test_grade_ssd_mining_veto():
    """SSD 矿盘应该被否决"""
    result = grade({
        "new_price": 550,
        "used_price": 100,  # 超便宜但矿盘
        "age_months": 24,
        "condition": "B",
        "credit": "一般",
        "sold": 5,
        "rating": 90,
        "desc": "全新 矿盘 P盘 便宜出",
        "img_count": 2,
        "inspection": "reject",
        "category": "ssd",
    })
    assert result["veto_triggered"] is True
    assert result["grade"] in ("C", "D")
    print(f"✓ 矿盘 SSD → {result['grade']} {result['total_score']} (veto={result['veto_triggered']})")


# ── 主入口 ──────────────────────────────────────────────
if __name__ == "__main__":
    test_depreciation_rate()
    test_condition_coef()
    test_credit_score_anker_silver()
    test_credit_score_high_risk()
    test_category_bonus_power_bank()
    test_category_bonus_veto()
    test_category_bonus_ssd_mining()
    test_grade_anker_silver()
    test_grade_official_refurb()
    test_grade_too_expensive()
    test_grade_ssd_healthy()
    test_grade_ssd_mining_veto()
    print("\n=== 全部测试通过 ===")
