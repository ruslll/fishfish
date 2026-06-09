#!/usr/bin/env python3
r"""
闲鱼登录 — 手动扫码获取 Session
运行后会打开浏览器窗口，请在 120 秒内用闲鱼 App 扫码登录。
登录成功后自动保存 session 到 C:/tools/market-monitor/xianyu-session.json
"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

SESSION_FILE = Path(r"C:\tools\market-monitor\xianyu-session.json")
SESSION_FILE.parent.mkdir(exist_ok=True)


def login():
    print("正在启动浏览器...")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ],
        )
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            locale="zh-CN",
        )
        page = context.new_page()

        # Apply stealth
        from playwright_stealth import Stealth
        stealth = Stealth()
        stealth.apply_stealth_sync(page)

        # Go to login page
        print("正在打开闲鱼登录页...")
        page.goto("https://www.goofish.com/", timeout=30000, wait_until="domcontentloaded")

        # Click login button
        try:
            login_btn = page.wait_for_selector("text=登录", timeout=10000)
            login_btn.click()
            print("已点击登录按钮，请用闲鱼 App 扫描二维码...")
        except Exception:
            print("未找到登录按钮，请手动点击页面上的「登录」并用闲鱼 App 扫码...")

        print("\n⏳ 等待扫码登录（最多 120 秒）...")
        print("   （登录成功后浏览器会自动关闭）\n")

        # Wait for login by detecting username/avatar in page
        try:
            # Wait until the login modal disappears or user info appears
            page.wait_for_function(
                """
                () => {
                    const body = document.body.innerText;
                    return !body.includes('立即登录') || body.includes('我的');
                }
                """,
                timeout=120000,
            )
            print("检测到登录状态变化，等待页面稳定...")
            page.wait_for_timeout(3000)

            # Save session state
            context.storage_state(path=str(SESSION_FILE))
            print(f"\n✅ 登录成功！Session 已保存到 {SESSION_FILE}")
            print(f"   文件大小: {SESSION_FILE.stat().st_size} bytes")
            print("   现在可以运行: python market-monitor.py --notify")

        except Exception as e:
            print(f"\n❌ 登录超时或失败: {e}")
            print("   请重新运行此脚本尝试登录")
            sys.exit(1)

        browser.close()


if __name__ == "__main__":
    login()
