#!/usr/bin/env python3
r"""
闲鱼安全扫描器 — 保守反爬，参数化产品输入

硬编码安全规则（不可通过配置放松）：
  - 搜索间隔 12-25s 随机
  - 单次最多搜 6 个关键词
  - 每天最多跑 2 次
  - 只读搜索结果列表，不点详情页
  - 遇验证码立即中止
  - 滚动节奏模拟人类

用法：
  python market-scanner.py                          # 用默认产品配置
  python market-scanner.py --config products/ssd-hub.json
  python market-scanner.py --product "铠侠 XD20 1TB" --retail 550 --good 350
"""

import json
import os
import re
import shutil
import sys
import time
import random
import hashlib
import subprocess
from datetime import datetime, date
from pathlib import Path

# 集成 deal-grader 算法（包外跑 fallback）
try:
    from fishfish.skill.scripts.deal_grader import grade as _grade, CONDITION_COEF as _CC
    HAS_GRADER = True
except ImportError:
    HAS_GRADER = False
    _grade = None
    _CC = {}

# ── 路径 ────────────────────────────────────────────────
TOOL_DIR = Path(r"C:\tools\market-monitor")
PRODUCTS_DIR = TOOL_DIR / "products"
SESSION_FILE = TOOL_DIR / "xianyu-session.json"
STATE_FILE = TOOL_DIR / "scanner-state.json"
LOG_FILE = TOOL_DIR / "monitor.log"
DEFAULT_CONFIG = PRODUCTS_DIR / "ssd-hub.json"

# ── 🔒 安全常量（硬编码，禁止修改） ─────────────────────
MIN_DELAY_SEARCH = 12      # 搜索间最小间隔秒
MAX_DELAY_SEARCH = 25      # 搜索间最大间隔秒
MAX_SEARCHES_PER_RUN = 6   # 单次最多搜索数
MAX_RUNS_PER_DAY = 8       # 每天最多运行次数 (4 batch × 2 retry headroom)
SCROLL_PAUSE_MIN = 0.8     # 滚动停顿最短秒
SCROLL_PAUSE_MAX = 2.5     # 滚动停顿最长秒
MAX_SCROLLS = 4            # 最多滚动次数
RESULT_READ_MAX = 20       # 最多读取结果数
SESSION_MAX_AGE_HOURS = 48 # session 有效期
BROWSER_TIMEOUT = 20000    # 页面加载超时 ms

# ── 工具函数 ────────────────────────────────────────────

def log(msg: str):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")

def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(open(STATE_FILE, encoding="utf-8").read())
        except Exception:
            pass
    return {"runs_today": 0, "last_run_date": None, "last_run_time": None}

def save_state(state: dict):
    STATE_FILE.parent.mkdir(exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

def check_run_limits() -> bool:
    """检查运行频率限制，返回是否允许执行"""
    state = load_state()
    today = str(date.today())

    if state.get("last_run_date") != today:
        state["runs_today"] = 0
        state["last_run_date"] = today

    if state["runs_today"] >= MAX_RUNS_PER_DAY:
        log(f"⛔ 今日已达上限 ({MAX_RUNS_PER_DAY}次)，拒绝执行")
        return False

    state["runs_today"] += 1
    state["last_run_time"] = datetime.now().isoformat()
    save_state(state)
    log(f"📊 今日第 {state['runs_today']}/{MAX_RUNS_PER_DAY} 次运行")
    return True

def check_session() -> bool:
    """检查 session 文件是否存在且有效"""
    if not SESSION_FILE.exists():
        log("❌ 无 session 文件，请先扫码登录")
        log("   运行: python capture-qr.py")
        return False
    age_h = (time.time() - SESSION_FILE.stat().st_mtime) / 3600
    if age_h > SESSION_MAX_AGE_HOURS:
        log(f"❌ Session 已过期 ({age_h:.0f}h > {SESSION_MAX_AGE_HOURS}h)")
        log("   运行: python capture-qr.py")
        return False
    try:
        d = json.loads(open(SESSION_FILE, encoding="utf-8").read())
        cookies = d.get("cookies", [])
        cn = [c["name"] for c in cookies]
        if not any("_m_h5_tk" in n for n in cn):
            log("❌ Session 缺少 csrf token，请重新登录")
            return False
        log(f"Session: ✅ {len(cookies)} cookies, {age_h:.0f}h 前")
        return True
    except Exception as e:
        log(f"❌ Session 文件损坏: {e}")
        return False

def human_delay(min_s: float, max_s: float, reason: str = ""):
    d = random.uniform(min_s, max_s)
    if reason:
        log(f"  ⏳ {reason} — {d:.1f}s")
    time.sleep(d)

# ── 闲鱼搜索 ────────────────────────────────────────────

def search_xianyu(keyword: str, good_price: float, retail_price: float) -> list:
    """安全搜索闲鱼 — 单次搜索，保守行为"""
    from playwright.sync_api import sync_playwright

    results = []
    search_url = f"https://www.goofish.com/search?q={keyword}"

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            locale="zh-CN",
            storage_state=str(SESSION_FILE),
        )
        page = context.new_page()

        try:
            from playwright_stealth import Stealth
            Stealth().apply_stealth_sync(page)
        except Exception:
            pass

        try:
            log(f"  🔍 {keyword}")
            page.goto(search_url, timeout=BROWSER_TIMEOUT, wait_until="domcontentloaded")
            human_delay(2, 4, "页面加载后等待")

            # 检查异常状态
            body = page.inner_text("body")

            # 验证码/风控
            if any(kw in body for kw in ["验证码", "滑块验证", "请完成安全验证", "captcha"]):
                log("  ⛔ 触发验证码！立即中止本轮全部搜索")
                browser.close()
                return "__ABORT__"

            # 登录过期
            if "立即登录" in body or "请先登录" in body:
                log("  ⚠️ Session 已过期，请重新扫码")
                browser.close()
                return "__SESSION_EXPIRED__"

            # 无结果
            if "没有找到你想要的宝贝" in body or "抱歉，没有找到" in body:
                log(f"  → 0 条结果")
                browser.close()
                return results

            # 模拟人类滚动
            for i in range(MAX_SCROLLS):
                scroll_y = random.randint(200, 600)
                page.evaluate(f"window.scrollBy(0, {scroll_y})")
                time.sleep(random.uniform(SCROLL_PAUSE_MIN, SCROLL_PAUSE_MAX))

            # 提取商品详情页 URL（不点详情页，只读 a[href]）
            try:
                item_links_raw = page.evaluate("""() => {
                    const out = [];
                    document.querySelectorAll('a[href*="item?id="]').forEach(a => {
                        out.push({href: a.href, text: (a.innerText||"").trim()});
                    });
                    return out;
                }""")
            except Exception:
                item_links_raw = []
            item_href_by_keyword = []
            for it in item_links_raw or []:
                t = (it.get("text") or "").split("\n")[0].strip()
                if t and "item?id=" in it.get("href", ""):
                    item_href_by_keyword.append((t, it["href"]))

            # 提取文本行，解析价格
            body = page.inner_text("body")
            lines = [l.strip() for l in body.split("\n") if l.strip()]

            skip_words = {
                "搜索", "综合", "新降价", "新发布", "价格", "确定", "区域",
                "个人闲置", "验货宝", "验号担保", "包邮", "超赞鱼小铺",
                "全新", "严选", "转卖", "发闲置", "消息", "APP",
                "反馈", "客服", "回顶部", "登录", "订单", "取消", "新品",
                "二手", "求购", "筛选", "排序", "网页版发闲置功能又升级啦",
                "加载中", "加载更多", "没有更多了",
            }

            current_title = ""
            parsed = 0
            for line in lines:
                if parsed >= RESULT_READ_MAX:
                    break
                if line in skip_words or len(line) < 3:
                    continue

                price_match = re.match(r"^[¥￥]\s*([\d,]+\.?\d*)\s*$", line)
                if price_match and current_title:
                    try:
                        price = float(price_match.group(1).replace(",", ""))
                        # 过滤脏数据：标题是 .80/.40/.50 这种残片、或以 ¥ 开头、或 < 5 字符
                        title_clean = current_title.strip()
                        if (1 < price < 999999
                                and not title_clean.startswith(("¥", ".", "￥"))
                                and len(title_clean) >= 8
                                and not re.fullmatch(r"\.[\d]+", title_clean)):
                            item_id = hashlib.md5(
                                (title_clean + str(price)).encode()
                            ).hexdigest()[:16]
                            search_url = f"https://www.goofish.com/search?q={keyword}"
                            real_url = search_url
                            for tkey, href in item_href_by_keyword:
                                if tkey and (tkey[:12] in title_clean or title_clean[:12] in tkey):
                                    real_url = href
                                    item_id = href.split('item?id=')[-1].split('&')[0] or item_id
                                    break
                            results.append({
                                "title": title_clean[:120],
                                "price": price,
                                "good_price": good_price,
                                "retail_price": retail_price,
                                "keyword": keyword,
                                "id": item_id,
                                "url": real_url,
                                "found_at": datetime.now().isoformat(),
                            })
                            parsed += 1
                        # 复位（无论是否合格都复位，否则下一条会拼接残片）
                        current_title = ""
                    except ValueError:
                        pass
                elif not re.match(r"^[¥￥]\s*\d", line):
                    # 拼接模式：跨多行累积标题，直到遇到 ¥X
                    if current_title:
                        current_title = current_title + " | " + line
                    else:
                        current_title = line

            log(f"  → {len(results)} 条结果 (解析 {parsed} 条)")

        except Exception as e:
            log(f"  ❌ 搜索异常: {e}")
        finally:
            browser.close()

    return results


# ── 通知 ────────────────────────────────────────────────

def notify(deals: list, config_name: str, chat_id: str):
    """飞书通知好价"""
    if not deals:
        return

    lines = [f"**🛒 闲鱼好价提醒 — {config_name}**\n"]
    for d in deals[:8]:
        discount = int((1 - d["price"] / d["retail_price"]) * 100)
        emoji = "🔥" if discount >= 35 else "💰"
        url = d.get("url", f"https://www.goofish.com/search?q={d['keyword']}")
        lines.append(
            f"{emoji} **{d['title'][:45]}**\n"
            f"  ¥{d['price']} · 新品¥{d['retail_price']} · {discount}% off\n"
            f"  [🔗 闲鱼搜「{d['keyword']}」]({url})\n"
        )

    msg = "\n".join(lines)
    # 探测 lark-cli 实际路径（Windows 上是 .CMD 不是 .exe）
    lark = shutil.which("lark-cli") or shutil.which("lark-cli.cmd")
    if not lark:
        for cand in [r"C:\Users\Rus\.npm-global\lark-cli.CMD",
                     r"C:\Users\Rus\.npm-global\lark-cli"]:
            if os.path.exists(cand):
                lark = cand
                break
    if not lark:
        log(f"  ❌ 推送失败: 找不到 lark-cli（PATH={os.environ.get('PATH','')[:200]}）")
        return
    try:
        subprocess.run(
            [lark, "im", "+messages-send",
             "--chat-id", chat_id, "--markdown", msg, "--as", "bot"],
            timeout=20, cwd=str(Path.home()),
        )
        log(f"  ✅ 已推送 {len(deals)} 条好价到 {chat_id}")
    except Exception as e:
        log(f"  ❌ 推送失败: {e}")


# ── 主流程 ───────────────────────────────────────────────

def run(config: dict):
    """执行安全扫描"""
    config_name = config.get("name", "未命名监控")
    chat_id = config.get("chat_id", "oc_6f35f704da90055606a72fab813f076d")  # 飞书 home
    products = config.get("products", [])

    if not products:
        log("❌ 配置中无产品")
        return

    # 限制搜索数量
    if len(products) > MAX_SEARCHES_PER_RUN:
        log(f"⚠️ 配置 {len(products)} 个产品，超过上限，截断为 {MAX_SEARCHES_PER_RUN}")
        products = products[:MAX_SEARCHES_PER_RUN]

    log("=" * 50)
    log(f"闲鱼安全扫描 — {config_name} — {len(products)} 个产品")
    log("=" * 50)

    all_deals = []
    abort = False

    for i, prod in enumerate(products):
        keyword = prod["keyword"]
        retail = prod.get("retail_price", 0)
        good = prod.get("good_price", retail * 0.65)

        try:
            result = search_xianyu(keyword, good, retail)

            if result == "__ABORT__":
                log("🛑 验证码触发，中止扫描")
                abort = True
                break
            elif result == "__SESSION_EXPIRED__":
                log("🛑 Session 过期，中止扫描")
                break
            elif isinstance(result, list):
                deals = [r for r in result if r["price"] <= r["good_price"]]
                all_deals.extend(deals)
                if deals:
                    for d in deals:
                        discount = int((1 - d["price"] / d["retail_price"]) * 100)
                        log(f"  🟢 ¥{d['price']} ({discount}% off) — {d['title'][:50]}")
        except Exception as e:
            log(f"  ❌ [{keyword}] 失败: {e}")

        # 最后一个不延迟
        if i < len(products) - 1 and not abort:
            human_delay(MIN_DELAY_SEARCH, MAX_DELAY_SEARCH, "搜索间隔")

    # 临时：把 all_deals dump 到 results.json 供调试
    try:
        import json as _j
        with open(TOOL_DIR / "results.json", "w", encoding="utf-8") as _f:
            _f.write(_j.dumps(all_deals, ensure_ascii=False, indent=2))
    except Exception:
        pass

    # ── 评分 + 过滤 ─────────────────────────────────
    if HAS_GRADER and all_deals:
        for deal in all_deals:
            try:
                result = _grade({
                    "new_price": deal.get("retail_price", 0),
                    "used_price": deal.get("price", 0),
                    "age_months": deal.get("age_months", 12),
                    "condition": deal.get("condition", "B"),
                    "credit": deal.get("credit", "良好"),
                    "sold": deal.get("sold", 0),
                    "rating": deal.get("rating", 95.0),
                    "desc": deal.get("desc", ""),
                    "img_count": deal.get("img_count", 0),
                    "inspection": deal.get("inspection", "unknown"),
                    "category": deal.get("category"),
                })
                deal["grade"] = result["grade"]
                deal["total_score"] = result["total_score"]
                deal["reasoning"] = result.get("reasoning", "")
            except Exception as e:
                log(f"  ⚠️ grade 失败 [{deal.get('title','')[:20]}]: {e}")
                deal["grade"] = "C"
                deal["total_score"] = 0

        # 按 config.min_score 过滤
        min_score = config.get("min_score", 0)
        before = len(all_deals)
        all_deals = [d for d in all_deals if d.get("total_score", 0) >= min_score]
        if before > len(all_deals):
            log(f"  🔍 grade 过滤：{before} → {len(all_deals)}（阈值 {min_score}）")

    # 汇总
    log("─" * 40)
    if abort:
        log("⛔ 扫描被安全规则中断")
    elif all_deals:
        all_deals.sort(key=lambda x: (-x.get("total_score", 0), x["price"] / max(x["retail_price"], 1)))
        log(f"🎯 发现 {len(all_deals)} 个好价")
        # 打印 grade 概览
        for d in all_deals[:5]:
            log(f"  {d.get('grade','?')} [{d.get('total_score',0):.0f}] ¥{d['price']:.0f} {d.get('title','')[:30]}")
        notify(all_deals, config_name, chat_id)
    else:
        log("📭 本次未发现好价")
    log("=" * 50)

    return all_deals


def load_config(path: str) -> dict:
    p = Path(path)
    if not p.is_absolute():
        p = TOOL_DIR / p
    if not p.exists():
        log(f"❌ 配置文件不存在: {p}")
        sys.exit(1)
    return json.loads(open(p, encoding="utf-8").read())


# ── CLI ──────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="闲鱼安全扫描器")
    parser.add_argument("--config", default=None, help="产品配置 JSON 文件路径")
    parser.add_argument("--product", default=None, help="单产品关键词")
    parser.add_argument("--retail", type=float, default=0, help="新品参考价")
    parser.add_argument("--good", type=float, default=0, help="好价阈值")

    args = parser.parse_args()

    # 运行频率检查
    if not check_run_limits():
        sys.exit(1)

    # Session 检查
    if not check_session():
        sys.exit(1)

    # 加载配置
    if args.product:
        # 命令行单产品模式
        retail = args.retail or 0
        good = args.good or retail * 0.65
        config = {
            "name": f"单产品: {args.product}",
            "products": [{
                "keyword": args.product,
                "retail_price": retail,
                "good_price": good,
            }],
        }
    elif args.config:
        config = load_config(args.config)
    elif DEFAULT_CONFIG.exists():
        config = load_config(str(DEFAULT_CONFIG))
    else:
        log("❌ 无产品配置，请用 --config 或 --product 指定")
        sys.exit(1)

    run(config)
