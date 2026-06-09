r"""截取闲鱼二维码 — 每 60 秒刷新，直到用户扫码成功"""
import time, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(r"C:/tools/market-monitor/xianyu-qr.png")
SESSION = Path(r"C:/tools/market-monitor/xianyu-session.json")
CHAT_ID = "oc_6f35f704da90055606a72fab813f076d"

def send_qr():
    subprocess.run([
        "C:/Users/Rus/.npm-global/lark-cli.cmd", "im", "+messages-send",
        "--chat-id", CHAT_ID, "--image", "xianyu-qr.png", "--as", "user",
    ], cwd=str(OUT.parent), timeout=15, capture_output=True)

def verify_and_save(context, page):
    """二次验证登录态确实生效后再保存 session"""
    print("Verifying login session...")
    time.sleep(5)  # 等 csrf token / cookie 全部到位

    # 导航回首页验证
    try:
        page.goto("https://www.goofish.com/", timeout=15000, wait_until="networkidle")
        time.sleep(3)
    except Exception as e:
        print(f"  nav warning: {e}")

    body = page.inner_text("body")
    has_passport = any("passport" in f.url or "mini_login" in f.url for f in page.frames)
    cookies = context.cookies()
    cookie_names = [c["name"] for c in cookies]
    has_csrf = any("_m_h5_tk" in n for n in cookie_names)
    has_user = any("_un_" in n or "unb" in n for n in cookie_names)

    print(f"  passport={has_passport}, cookies={len(cookies)}, csrf={has_csrf}, user={has_user}, has_我的={'我的' in body}")

    if not has_passport and len(cookies) >= 10 and has_csrf:
        print("Session verified OK!")
        context.storage_state(path=str(SESSION))
        print(f"Saved: {SESSION.stat().st_size} bytes, {len(cookies)} cookies")
        return True
    else:
        print("Session verification FAILED, continuing to wait...")
        return False

def capture_and_wait():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            locale="zh-CN",
            device_scale_factor=2,
        )
        page = context.new_page()
        page.goto("https://www.goofish.com/", timeout=30000, wait_until="networkidle")
        time.sleep(2)

        # Click login
        for sel in ["text=登录", "[class*='login']"]:
            try:
                btn = page.wait_for_selector(sel, timeout=3000)
                if btn and btn.is_visible():
                    btn.click()
                    break
            except Exception:
                continue

        time.sleep(5)
        send_count = 0
        start = time.time()

        while time.time() - start < 600:  # 10 minute total
            # Check if already logged in
            try:
                body = page.inner_text("body")
                has_passport = any("passport" in f.url or "mini_login" in f.url for f in page.frames)
                cookie_count = len(context.cookies())

                if not has_passport and "我的" in body and cookie_count >= 10:
                    print(f"DETECTED LOGIN! cookies={cookie_count}")
                    if verify_and_save(context, page):
                        browser.close()
                        return True
            except Exception:
                pass

            # Check if QR still visible, if not, refresh login
            has_passport_now = any("passport" in f.url or "mini_login" in f.url for f in page.frames)

            if not has_passport_now and send_count > 0:
                print("Login modal closed, reopening...")
                for sel in ["text=登录", "[class*='login']"]:
                    try:
                        btn = page.wait_for_selector(sel, timeout=2000)
                        if btn and btn.is_visible():
                            btn.click()
                            time.sleep(4)
                            break
                    except Exception:
                        continue

            # Screenshot and send QR every cycle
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
                body_el = passport_frame.wait_for_selector("body", timeout=3000)
                body_el.screenshot(path=str(OUT))
                send_count += 1
                print(f"QR #{send_count}: {OUT.stat().st_size} bytes")
                send_qr()
                print(f"  sent to Feishu")

            # Wait 60 seconds with quick login checks
            for _ in range(30):  # 30 x 2s = 60s
                time.sleep(2)
                try:
                    if not any("passport" in f.url or "mini_login" in f.url for f in page.frames):
                        body = page.inner_text("body")
                        if "我的" in body and len(context.cookies()) >= 10:
                            print(f"Login detected during wait! cookies={len(context.cookies())}")
                            break
                except Exception:
                    pass

            # Break inner loop early if logged in
            if not any("passport" in f.url or "mini_login" in f.url for f in page.frames):
                body = page.inner_text("body")
                if "我的" in body and len(context.cookies()) >= 10:
                    if verify_and_save(context, page):
                        browser.close()
                        return True

            # Refresh the page to get new QR
            if time.time() - start < 540:
                print("Refreshing for new QR...")
                try:
                    page.reload(wait_until="networkidle")
                    time.sleep(3)
                    for sel in ["text=登录", "[class*='login']"]:
                        try:
                            btn = page.wait_for_selector(sel, timeout=2000)
                            if btn and btn.is_visible():
                                btn.click()
                                time.sleep(4)
                                break
                        except Exception:
                            continue
                except Exception:
                    pass

        # Timeout
        browser.close()
        return False

if __name__ == "__main__":
    ok = capture_and_wait()
    print(f"Result: {'OK' if ok else 'TIMEOUT'}")
