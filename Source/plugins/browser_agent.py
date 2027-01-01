import asyncio
import json
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

SHOTS_DIR = places.OUTPUT/'Browser_Captures'

@jarvis_tool(
    "browse_and_extract",
    "Open a real Chromium browser via Playwright to load dynamic websites (like Prisjakt.no, Komplett.no, dashboards, or JS-rendered pages), optionally click/search, and extract clean visible text.",
    schema(url=STRING, search_text=STRING, click_text=STRING),
    "low"
)
async def browse_and_extract(url: str, search_text: str = "", click_text: str = "") -> str:
    target = (url or "").strip()
    if not target:
        return "Provide a URL to open."
    if not target.startswith(("http://", "https://")):
        target = "https://" + target

    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page(viewport={"width": 1366, "height": 900})
            await page.goto(target, wait_until="domcontentloaded", timeout=25000)
            await page.wait_for_timeout(2000)

            if search_text.strip():
                box = page.locator("input[type='search'], input[type='text'], input[name*='q'], input[placeholder*='Søk'], input[placeholder*='Search']").first
                if await box.count() > 0:
                    await box.fill(search_text.strip())
                    await box.press("Enter")
                    await page.wait_for_timeout(2500)

            if click_text.strip():
                btn = page.get_by_text(click_text.strip(), exact=False).first
                if await btn.count() > 0:
                    await btn.click()
                    await page.wait_for_timeout(2000)

            title = await page.title()
            body_text = await page.inner_text("body")
            await browser.close()

        lines = [ln.strip() for ln in body_text.splitlines() if ln.strip()]
        cleaned = "\n".join(lines)[:4500]
        return f"Page: {title} ({page.url})\n\n{cleaned}"
    except Exception as exc:
        return f"Playwright browser error: {exc}"

@jarvis_tool(
    "browser_screenshot",
    "Render any webpage in a real Chromium browser and save a full-page screenshot to Browser_Captures.",
    schema(url=STRING),
    "low"
)
async def browser_screenshot(url: str) -> str:
    target = (url or "").strip()
    if not target:
        return "Provide a URL to capture."
    if not target.startswith(("http://", "https://")):
        target = "https://" + target

    try:
        from playwright.async_api import async_playwright
        SHOTS_DIR.mkdir(parents=True, exist_ok=True)
        safe_name = "".join(c if c.isalnum() else "_" for c in target)[:40].strip("_")
        out_png = SHOTS_DIR / f"{safe_name}.png"

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page(viewport={"width": 1440, "height": 900})
            await page.goto(target, wait_until="networkidle", timeout=25000)
            await page.screenshot(path=str(out_png), full_page=False)
            title = await page.title()
            await browser.close()

        return f"Captured '{title}' -> saved to {out_png}"
    except Exception as exc:
        return f"Browser screenshot error: {exc}"

def parse(text: str):
    return None

