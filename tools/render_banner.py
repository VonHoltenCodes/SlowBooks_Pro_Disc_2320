"""Render tools/banner.html to assets/banner.png (2560 x 1040, shown at half size)."""
from pathlib import Path
from playwright.sync_api import sync_playwright

here = Path(__file__).resolve().parent
out = here.parent / "assets" / "banner.png"
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1280, "height": 520}, device_scale_factor=2)
    page.goto((here / "banner.html").as_uri())
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(300)
    page.screenshot(path=str(out))
    browser.close()
print(out)
