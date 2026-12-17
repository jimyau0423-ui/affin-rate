import json
import re
from datetime import datetime, timezone, timedelta
from playwright.sync_api import sync_playwright

URL = "https://www.affinalways.com/rates-and-pricing"
URL_BM = "https://www.affinalways.com/bm/rates-and-pricing"

def parse_usd(text):
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines() if l.strip()]
    for i, line in enumerate(lines):
        if not re.search(r"(?:\(\s*USD\s*\)|\bUS\s*DOLLAR\b|\bUSD\b)", line, re.I):
            continue
        block = line + " " + (lines[i + 1] if i + 1 < len(lines) else "")
        nums = [float(x) for x in re.findall(r"\b\d+\.\d{2,6}\b", block) if 2.5 <= float(x) <= 6.5]
        if nums:
            sell = nums[0]
            buy = nums[1] if len(nums) >= 2 and nums[1] <= sell else None
            return sell, buy
    return None, None

def main():
    sell = buy = None
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            locale="en-MY",
            viewport={"width": 1280, "height": 800},
        )
        context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        page = context.new_page()
        for target in [URL, URL_BM]:
            try:
                page.goto(target, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(8000)
                title = page.title()
                body_text = page.inner_text("body")
                print(f"--- {target} ---")
                print(f"Title: {title}")
                print(f"Preview: {body_text[:300].replace(chr(10), ' ')}")
                s, b = parse_usd(body_text)
                if s:
                    sell, buy = s, b
                    break
            except Exception as e:
                print(f"Attempt {target} failed: {e}")
        browser.close()

    if not sell:
        raise RuntimeError("未能从 Affin 页面解析出 USD 汇率（请看上方 Title 和 Preview）")

    kl_tz = timezone(timedelta(hours=8))
    now_kl = datetime.now(kl_tz)
    data = {
        "bank": "AFFIN",
        "currency": "USD",
        "sell": round(sell, 4),
        "buy": round(buy, 4) if buy is not None else None,
        "updated_at": now_kl.strftime("%H:%M, %-d %b %Y"),
        "timestamp": int(now_kl.timestamp() * 1000)
    }

    with open("affin.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("Saved:", data)

if __name__ == "__main__":
    main()
