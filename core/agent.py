"""
Agent — Orchestrates the browser engine and AI planner to execute extraction tasks.
This is the main runtime that interprets plans and drives the browser.
"""

import asyncio
import csv
import json
import os
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator, Optional

from .browser_engine import BrowserEngine
from .ai_planner import AIPlanner


class ExtractionResult:
    """Container for extraction results."""

    def __init__(self):
        self.data: list[dict] = []
        self.screenshots: list[str] = []
        self.logs: list[str] = []
        self.url: str = ""
        self.title: str = ""

    def add_log(self, message: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.logs.append(f"[{timestamp}] {message}")

    def to_dict(self) -> dict:
        return {
            "data": self.data,
            "screenshots": self.screenshots,
            "logs": self.logs,
            "url": self.url,
            "title": self.title,
            "record_count": len(self.data),
        }


class BrowserAgent:
    """
    High-level agent that combines browser automation with AI planning
    to execute natural language data extraction tasks.
    """

    def __init__(
        self,
        ai_provider: str = "openai",
        ai_model: Optional[str] = None,
        headless: bool = True,
        export_dir: str = "exports",
        screenshot_dir: str = "screenshots",
    ):
        self.browser = BrowserEngine(headless=headless, screenshot_dir=screenshot_dir)
        self.planner = AIPlanner(provider=ai_provider, model=ai_model)
        self.export_dir = Path(export_dir)
        self.export_dir.mkdir(parents=True, exist_ok=True)
        self.result = ExtractionResult()

    async def start(self):
        """Start the browser engine."""
        await self.browser.start()
        self.result.add_log("Browser started")

    async def stop(self):
        """Stop the browser engine."""
        await self.browser.stop()
        self.result.add_log("Browser stopped")

    async def execute_task(self, user_instruction: str) -> AsyncGenerator[str, None]:
        """
        Execute a data extraction task from a natural language instruction.
        Yields progress messages as the task runs.
        
        Args:
            user_instruction: Natural language description of the extraction task.
        
        Yields:
            Progress messages as strings.
        """
        self.result = ExtractionResult()

        yield "🧠 Analyzing your request..."
        self.result.add_log(f"User request: {user_instruction}")

        # Step 1: Create initial plan
        try:
            plan = await self.planner.create_plan(user_instruction)
        except Exception as e:
            yield f"❌ Failed to create plan: {e}"
            return

        summary = plan.get("plan_summary", "Executing extraction plan")
        yield f"📋 Plan: {summary}"
        self.result.add_log(f"Plan created: {summary}")

        steps = plan.get("steps", [])
        needs_replan = plan.get("needs_replan", False)

        # Step 2: Execute plan steps
        for i, step in enumerate(steps):
            action = step.get("action", "")
            params = step.get("params", {})
            description = step.get("description", action)

            yield f"⚙️ Step {i+1}/{len(steps)}: {description}"
            self.result.add_log(f"Executing: {action} — {description}")

            try:
                result = await self._execute_action(action, params)
                
                if result:
                    self.result.add_log(f"Result: {str(result)[:200]}")
                
                # If this step is for reconnaissance and we need to replan
                if needs_replan and action in ("goto", "get_text", "get_links"):
                    yield "🔍 Analyzing page structure..."
                    page_info = await self.browser.get_page_info()
                    page_text = await self.browser.get_page_text()
                    elements = await self.browser.get_interactive_elements()
                    links = await self.browser.get_links()

                    refined_plan = await self.planner.refine_plan(
                        original_request=user_instruction,
                        url=page_info["url"],
                        title=page_info["title"],
                        page_content=page_text,
                        elements=elements,
                        links=links,
                    )

                    refined_steps = refined_plan.get("steps", [])
                    if refined_steps:
                        yield f"📋 Refined plan: {refined_plan.get('plan_summary', 'Updated extraction strategy')}"
                        self.result.add_log("Plan refined after page analysis")
                        
                        # Execute refined steps
                        for j, rstep in enumerate(refined_steps):
                            raction = rstep.get("action", "")
                            rparams = rstep.get("params", {})
                            rdesc = rstep.get("description", raction)
                            
                            yield f"⚙️ Step {j+1}/{len(refined_steps)}: {rdesc}"
                            self.result.add_log(f"Executing refined: {raction} — {rdesc}")
                            
                            try:
                                rresult = await self._execute_action(raction, rparams)
                                if rresult:
                                    self.result.add_log(f"Result: {str(rresult)[:200]}")
                            except Exception as e:
                                yield f"⚠️ Step warning: {e}"
                                self.result.add_log(f"Step error: {e}")
                        
                        # After refined steps, try extraction
                        extraction = refined_plan.get("extraction_strategy", plan.get("extraction_strategy", {}))
                        if extraction:
                            yield "📊 Extracting data..."
                            data = await self._execute_extraction(extraction)
                            if data:
                                self.result.data.extend(data)
                                yield f"✅ Extracted {len(data)} records"
                        break  # Exit outer loop after refined plan completes

            except Exception as e:
                yield f"⚠️ Step error: {e}"
                self.result.add_log(f"Step error: {e}")
                continue

        # Step 3: If no replan happened, execute the extraction strategy from initial plan
        if not needs_replan:
            extraction = plan.get("extraction_strategy", {})
            if extraction and extraction.get("type") != "none":
                yield "📊 Extracting data..."
                data = await self._execute_extraction(extraction)
                if data:
                    self.result.data.extend(data)
                    yield f"✅ Extracted {len(data)} records"

        # Step 4: Take a final screenshot
        screenshot_path = await self.browser.take_screenshot("final_result")
        self.result.screenshots.append(screenshot_path)

        # Update result metadata
        page_info = await self.browser.get_page_info()
        self.result.url = page_info["url"]
        self.result.title = page_info["title"]

        # Step 5: If no structured data extracted, try getting page text
        if not self.result.data:
            yield "📝 No structured data found — extracting raw text..."
            text = await self.browser.get_page_text()
            self.result.data = [{"content": text}]

        yield f"✅ Task complete — {len(self.result.data)} records extracted"

    async def _execute_action(self, action: str, params: dict) -> Optional[dict | list | str]:
        """Execute a single browser action."""
        action_map = {
            "goto": lambda: self.browser.goto(params.get("url", "")),
            "click": lambda: self.browser.click(params.get("selector", "")),
            "click_text": lambda: self.browser.click_text(params.get("text", "")),
            "fill_input": lambda: self.browser.fill_input(
                params.get("selector", ""), params.get("value", "")
            ),
            "press_key": lambda: self.browser.press_key(params.get("key", "Enter")),
            "scroll_down": lambda: self.browser.scroll_down(params.get("pixels", 800)),
            "scroll_to_bottom": lambda: self.browser.scroll_to_bottom(
                params.get("max_scrolls", 10)
            ),
            "wait_for": lambda: self.browser.wait_for_selector(params.get("selector", "")),
            "get_text": lambda: self.browser.get_page_text(),
            "get_links": lambda: self.browser.get_links(),
            "get_structured_data": lambda: self.browser.get_structured_data(
                params.get("container_selector", ""),
                params.get("fields", {}),
            ),
            "take_screenshot": lambda: self.browser.take_screenshot(
                params.get("name", None),
                params.get("full_page", False),
            ),
            "go_back": lambda: self.browser.go_back(),
        }

        handler = action_map.get(action)
        if handler:
            return await handler()
        else:
            self.result.add_log(f"Unknown action: {action}")
            return None

    async def _execute_extraction(self, strategy: dict) -> list[dict]:
        """Execute the extraction strategy."""
        extraction_type = strategy.get("type", "text")
        
        if extraction_type == "structured":
            container = strategy.get("container_selector", "")
            fields = strategy.get("fields", {})
            if container and fields:
                return await self.browser.get_structured_data(container, fields)
        
        elif extraction_type == "links":
            links = await self.browser.get_links()
            return links
        
        elif extraction_type == "text":
            text = await self.browser.get_page_text()
            return [{"content": text}]
        
        elif extraction_type == "custom":
            # For custom extraction, try to get structured data if selectors exist
            container = strategy.get("container_selector", "")
            fields = strategy.get("fields", {})
            if container and fields:
                return await self.browser.get_structured_data(container, fields)
            # Fallback to text
            text = await self.browser.get_page_text()
            return [{"content": text}]
        
        return []

    # ── Export Methods ────────────────────────────────────────────────

    def export_csv(self, filename: Optional[str] = None) -> str:
        """Export extracted data as CSV."""
        if not self.result.data:
            return ""
        
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"extraction_{timestamp}.csv"
        
        path = self.export_dir / filename
        keys = list(self.result.data[0].keys())
        
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(self.result.data)
        
        return str(path)

    def export_json(self, filename: Optional[str] = None) -> str:
        """Export extracted data as JSON."""
        if not self.result.data:
            return ""
        
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"extraction_{timestamp}.json"
        
        path = self.export_dir / filename
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.result.data, f, indent=2, ensure_ascii=False)
        
        return str(path)

    def get_result(self) -> dict:
        """Get the full extraction result."""
        return self.result.to_dict()
