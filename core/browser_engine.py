"""
Browser Engine — Playwright-based browser automation core.
Handles page navigation, element interaction, content extraction, and screenshots.
"""

import asyncio
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright, Browser, BrowserContext, Page


class BrowserEngine:
    """Core browser automation engine using Playwright."""

    def __init__(self, headless: bool = True, screenshot_dir: str = "screenshots"):
        self.headless = headless
        self.screenshot_dir = Path(screenshot_dir)
        self.screenshot_dir.mkdir(parents=True, exist_ok=True)
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None

    async def start(self) -> None:
        """Launch the browser instance."""
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
            ],
        )
        self._context = await self._browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        self._page = await self._context.new_page()

    async def stop(self) -> None:
        """Close the browser and clean up resources."""
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None

    @property
    def page(self) -> Page:
        if not self._page:
            raise RuntimeError("Browser not started. Call start() first.")
        return self._page

    # ── Navigation ────────────────────────────────────────────────────

    async def goto(self, url: str, wait_until: str = "domcontentloaded") -> dict:
        """Navigate to a URL and return page metadata."""
        response = await self.page.goto(url, wait_until=wait_until, timeout=30000)
        await self.page.wait_for_timeout(1500)  # allow dynamic content to load
        return {
            "url": self.page.url,
            "title": await self.page.title(),
            "status": response.status if response else None,
        }

    async def go_back(self) -> dict:
        """Navigate back in history."""
        await self.page.go_back(wait_until="domcontentloaded")
        return {"url": self.page.url, "title": await self.page.title()}

    # ── Content Extraction ────────────────────────────────────────────

    async def get_page_text(self, max_chars: int = 15000) -> str:
        """Extract visible text content from the current page."""
        text = await self.page.evaluate("""
            () => {
                const walker = document.createTreeWalker(
                    document.body,
                    NodeFilter.SHOW_TEXT,
                    {
                        acceptNode: (node) => {
                            const el = node.parentElement;
                            if (!el) return NodeFilter.FILTER_REJECT;
                            const style = window.getComputedStyle(el);
                            if (style.display === 'none' || style.visibility === 'hidden') {
                                return NodeFilter.FILTER_REJECT;
                            }
                            const tag = el.tagName.toLowerCase();
                            if (['script', 'style', 'noscript', 'svg'].includes(tag)) {
                                return NodeFilter.FILTER_REJECT;
                            }
                            return NodeFilter.FILTER_ACCEPT;
                        }
                    }
                );
                const texts = [];
                let node;
                while (node = walker.nextNode()) {
                    const t = node.textContent.trim();
                    if (t) texts.push(t);
                }
                return texts.join('\\n');
            }
        """)
        return text[:max_chars]

    async def get_page_html(self, max_chars: int = 30000) -> str:
        """Get the outer HTML of the page body."""
        html = await self.page.evaluate("() => document.body.outerHTML")
        return html[:max_chars]

    async def get_links(self) -> list[dict]:
        """Extract all links from the current page."""
        return await self.page.evaluate("""
            () => {
                return Array.from(document.querySelectorAll('a[href]')).map(a => ({
                    text: a.textContent.trim().substring(0, 100),
                    href: a.href,
                })).filter(l => l.text && l.href.startsWith('http'));
            }
        """)

    async def get_structured_data(self, selector: str, fields: dict) -> list[dict]:
        """
        Extract structured data from repeating elements.
        
        Args:
            selector: CSS selector for the repeating container element
            fields: Dict mapping field names to CSS selectors within each container
                     e.g. {"name": "h2.title", "price": ".price-tag", "url": "a@href"}
        
        Returns:
            List of dicts with extracted data
        """
        js_fields = json.dumps(fields)
        return await self.page.evaluate(f"""
            (selector, fieldsJson) => {{
                const fields = JSON.parse(fieldsJson);
                const containers = document.querySelectorAll(selector);
                return Array.from(containers).map(container => {{
                    const item = {{}};
                    for (const [key, sel] of Object.entries(fields)) {{
                        // Support attribute extraction with @ syntax
                        const [cssSelector, attr] = sel.split('@');
                        const el = container.querySelector(cssSelector);
                        if (el) {{
                            item[key] = attr ? (el.getAttribute(attr) || '') : el.textContent.trim();
                        }} else {{
                            item[key] = '';
                        }}
                    }}
                    return item;
                }});
            }}
        """, selector, js_fields)

    async def query_selector_text(self, selector: str) -> Optional[str]:
        """Get text content of a single element."""
        el = await self.page.query_selector(selector)
        if el:
            return (await el.text_content() or "").strip()
        return None

    async def query_selector_all_text(self, selector: str) -> list[str]:
        """Get text content of all matching elements."""
        elements = await self.page.query_selector_all(selector)
        texts = []
        for el in elements:
            text = (await el.text_content() or "").strip()
            if text:
                texts.append(text)
        return texts

    # ── Interaction ───────────────────────────────────────────────────

    async def click(self, selector: str, wait_after: int = 1500) -> dict:
        """Click an element and wait for navigation or content to load."""
        await self.page.click(selector, timeout=10000)
        await self.page.wait_for_timeout(wait_after)
        return {"url": self.page.url, "title": await self.page.title()}

    async def click_text(self, text: str, wait_after: int = 1500) -> dict:
        """Click an element containing specific text."""
        await self.page.get_by_text(text, exact=False).first.click(timeout=10000)
        await self.page.wait_for_timeout(wait_after)
        return {"url": self.page.url, "title": await self.page.title()}

    async def fill_input(self, selector: str, value: str) -> None:
        """Fill an input field with a value."""
        await self.page.fill(selector, value, timeout=10000)

    async def press_key(self, key: str) -> None:
        """Press a keyboard key (e.g. 'Enter', 'Tab')."""
        await self.page.keyboard.press(key)

    async def scroll_down(self, pixels: int = 800) -> None:
        """Scroll the page down by a number of pixels."""
        await self.page.evaluate(f"window.scrollBy(0, {pixels})")
        await self.page.wait_for_timeout(1000)

    async def scroll_to_bottom(self, max_scrolls: int = 10) -> int:
        """Scroll to the bottom of the page for infinite scroll pages."""
        scrolls = 0
        prev_height = 0
        for _ in range(max_scrolls):
            current_height = await self.page.evaluate("document.body.scrollHeight")
            if current_height == prev_height:
                break
            await self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await self.page.wait_for_timeout(2000)
            prev_height = current_height
            scrolls += 1
        return scrolls

    async def wait_for_selector(self, selector: str, timeout: int = 10000) -> bool:
        """Wait for an element to appear on the page."""
        try:
            await self.page.wait_for_selector(selector, timeout=timeout)
            return True
        except Exception:
            return False

    # ── Screenshots ───────────────────────────────────────────────────

    async def take_screenshot(self, name: Optional[str] = None, full_page: bool = False) -> str:
        """Take a screenshot and save to the screenshots directory."""
        if not name:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            name = f"screenshot_{timestamp}"
        
        # Sanitize filename
        name = re.sub(r'[^\w\-.]', '_', name)
        if not name.endswith('.png'):
            name += '.png'
        
        path = self.screenshot_dir / name
        await self.page.screenshot(path=str(path), full_page=full_page)
        return str(path)

    # ── Page Info ─────────────────────────────────────────────────────

    async def get_page_info(self) -> dict:
        """Get current page URL, title, and metadata."""
        return {
            "url": self.page.url,
            "title": await self.page.title(),
            "description": await self.page.evaluate("""
                () => {
                    const meta = document.querySelector('meta[name="description"]');
                    return meta ? meta.getAttribute('content') : '';
                }
            """),
        }

    async def get_interactive_elements(self) -> list[dict]:
        """Get all interactive elements (buttons, inputs, links) on the page."""
        return await self.page.evaluate("""
            () => {
                const elements = [];
                // Buttons
                document.querySelectorAll('button, [role="button"], input[type="submit"]').forEach((el, i) => {
                    elements.push({
                        type: 'button',
                        text: el.textContent.trim().substring(0, 80),
                        selector: el.id ? `#${el.id}` : `button:nth-of-type(${i+1})`,
                    });
                });
                // Inputs
                document.querySelectorAll('input:not([type="hidden"]), textarea, select').forEach((el, i) => {
                    elements.push({
                        type: el.tagName.toLowerCase() === 'select' ? 'select' : 'input',
                        name: el.name || el.placeholder || '',
                        input_type: el.type || '',
                        selector: el.id ? `#${el.id}` : `input:nth-of-type(${i+1})`,
                    });
                });
                return elements.slice(0, 50);
            }
        """)
