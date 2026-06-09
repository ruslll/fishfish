#!/usr/bin/env python3
"""截闲鱼二维码 + 持续等待 + 登录成功后保存 session + 发飞书通知。"""
import time, subprocess, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(r"C:\tools\market-monitor\xianyu-qr.png")
SESSION = Path(r"C:\tools\market-monitor\xianyu-session.json")
CHAT_ID = "oc_6f35f704da90055606a72fab813f076d"
SCREENSHOT_DIR = Path(r"C:\Users\Rus\.hermes\cache\screenshots")


def send_img(path: Path, caption: str = ""):
    """本地文件 → screenshots 目录 → lark-cli 发飞书"""
    dst = SCREENSHOT_DIR / path.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(path, dst)
    cmd = f'cd /d "{dst.parent}" && lark-cli im +messages-send --as bot --chat-id {CHAT_ID} --file ./"{path.name}"'
    if caption:
        cmd += f' --text "{caption}"'
    r = subprocess.run(cmd, capture_output=True, text=True, shell=True, timeout=30)
    print(f"  sent {path.name} rc={r.returncode}")
    if r.returncode != 0:
        print("  stderr:", r.stderr)


def send_text(text: str):
    r = subprocess.run(
        f'lark-cli im +messages-send --as bot --chat-id {CHAT_ID} --text "{text}"',
        capture_output=True, text=True, shell=True, timeout=30,
    )
    print(f"  text sent rc={r.returncode}")


def capture_and_wait():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            locale="zh-CN",
        )
        page = context.new_page()
        try:
            from playwright_stealth import Stealth
            Stealth().apply_stealth_sync(page)
        except Exception as e:
            print("stealth:", e)

        page.goto("https://www.goofish.com/", timeout=30000, wait_until="domcontentloaded")
        time.sleep(3)

        # 点登录
        clicked = False
        for sel in ["text=登录", "[class*='login']"]:
            try:
                btn = page.wait_for_selector(sel, timeout=3000)
                if btn and btn.is_visible():
                    btn.click()
                    clicked = True
                    print("clicked:", sel)
                    break
            except Exception:
                continue
        if not clicked:
            send_text("⚠️ 闲鱼登录：未找到登录按钮，请手动打开浏览器扫码")
            return False

        time.sleep(5)
        send_text("🛒 闲鱼盯梢：二维码已就绪，请打开闲鱼 App 扫码（10 分钟内有效）")

        # 等 10 分钟（每 60s 重截 + 推送 + 检查登录态）
        start = time.time()
        send_count = 0
        while time.time() - start < 600:
            # 检查登录态
            try:
                body = page.inner_text("body")
                has_passport = any("passport" in f.url or "mini_login" in f.url for f in page.frames)
                cookie_count = len(context.cookies())
                cookie_names = [c["name"] for c in context.cookies()]
                has_user = any("_un_" in n or n.startswith("unb") for n in cookie_names)
                has_csrf = any("_m_h5_tk" in n for n in cookie_names)

                if not has_passport and has_csrf and has_user and cookie_count >= 12:
                    print(f"LOGIN OK: {cookie_count} cookies, csrf+user present")
                    # 二次验证：回首页确认
                    page.goto("https://www.goofish.com/", timeout=15000, wait_until="domcontentloaded")
                    time.sleep(3)
                    body = page.inner_text("body")
                    if "我的" in body or "发布" in body:
                        context.storage_state(path=str(SESSION))
                        print(f"Session saved: {SESSION.stat().st_size} bytes")
                        send_text(f"✅ 闲鱼登录成功！Session 已保存（{cookie_count} cookies）")
                        browser.close()
                        return True
                    else:
                        print("二次验证失败：首页未见登录态")
            except Exception as e:
                print("check err:", e)

            # 截 QR + 发飞书
            passport_frame = None
            for frame in page.frames:
                if "passport" in frame.url or "mini_login" in frame.url:
                    passport_frame = frame
                    break

            if passport_frame:
                try:
                    passport_frame.wait_for_load_state("networkidle", timeout=5000)
                except Exception:
                    pass
                time.sleep(1)
                try:
                    body_el = passport_frame.wait_for_selector("body", timeout=3000)
                    body_el.screenshot(path=str(OUT))
                    send_count += 1
                    print(f"QR #{send_count}: {OUT.stat().st_size} bytes")
                    if send_count <= 3:  # 只前 3 次发飞书（避免刷屏）
                        send_img(OUT)
                except Exception as e:
                    print("qr cap err:", e)

            # 60s 后刷新
            for _ in range(30):
                time.sleep(2)
                try:
                    if not any("passport" in f.url or "mini_login" in f.url for f in page.frames):
                        b = page.inner_text("body")
                        if "我的" in b and len(context.cookies()) >= 12:
                            print("logged in during wait")
                            break
                except Exception:
                    pass

            # 刷新页面拿新 QR
            try:
                page.reload(wait_until="domcontentloaded")
                time.sleep(3)
                for sel in ["text=登录", "[class*='login']"]:
                    try:
                        btn = page.wait_for_selector(sel, timeout=2000)
                        if btn and btn.is_visible():
                            btn.click()
                            break
                    except Exception:
                        continue
            except Exception as e:
                print("reload err:", e)

        send_text("⏰ 闲鱼登录超时（10 分钟），未检测到登录成功。session 未更新。")
        browser.close()
        return False


if __name__ == "__main__":
    ok = capture_and_wait()
    print(f"\n=== {'OK' if ok else 'TIMEOUT'} ===")
