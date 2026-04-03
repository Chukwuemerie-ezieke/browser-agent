"""
AI Planner — Translates natural language instructions into browser action plans.
Supports OpenAI and Google Gemini APIs.
"""

import json
import os
from typing import Optional

import openai
import google.generativeai as genai


SYSTEM_PROMPT = """You are an intelligent browser automation agent. The user describes a data extraction task in natural language, and you produce a structured action plan to accomplish it.

You can use these browser actions:
- goto(url): Navigate to a URL
- click(selector): Click a CSS selector
- click_text(text): Click an element containing this text
- fill_input(selector, value): Type into an input field
- press_key(key): Press a keyboard key like Enter, Tab
- scroll_down(pixels): Scroll down the page
- scroll_to_bottom(): Scroll to the very bottom (for infinite scroll)
- wait_for(selector): Wait for an element to appear
- get_text(): Get all visible text on the page
- get_links(): Get all links on the page
- get_structured_data(container_selector, fields): Extract structured data from repeating elements
  - fields is a dict mapping field names to CSS selectors within each container
  - Use @attr syntax to extract attributes, e.g. "a@href" for the href of a link
- take_screenshot(name): Take a screenshot with an optional name
- go_back(): Navigate back

When you analyze page content to decide next steps, think step by step:
1. What is the user trying to extract?
2. What page structure do I see?
3. What CSS selectors target the data?
4. Is there pagination I need to handle?

Always respond with valid JSON in this format:
{
    "plan_summary": "Brief description of what you'll do",
    "steps": [
        {
            "action": "action_name",
            "params": {"param1": "value1"},
            "description": "Human-readable description of this step",
            "expect": "What we expect to see/get after this step"
        }
    ],
    "extraction_strategy": {
        "type": "structured|text|links|custom",
        "container_selector": "CSS selector for repeating items (if structured)",
        "fields": {"field_name": "CSS selector within container"},
        "description": "How the data will be extracted"
    }
}

If you need more information about the page to create a plan, include a step with action "get_text" or "get_links" first, and set "needs_replan": true in your response. After seeing the page content, you'll be asked to create a refined plan.
"""

REPLAN_PROMPT = """Based on the page content below, refine your extraction plan. Create specific CSS selectors that will work on this page.

Current URL: {url}
Page Title: {title}

Page Content (truncated):
{content}

Interactive Elements:
{elements}

Links on page:
{links}

Original user request: {original_request}

Respond with a refined JSON action plan. Be very specific with CSS selectors based on what you see in the page content. If the data needs pagination, include steps to handle it.
"""


class AIPlanner:
    """Translates natural language to browser action plans using LLM APIs."""

    def __init__(self, provider: str = "openai", model: Optional[str] = None):
        """
        Initialize the AI planner.
        
        Args:
            provider: "openai" or "gemini"
            model: Model name override. Defaults to gpt-4o-mini or gemini-1.5-flash.
        """
        self.provider = provider.lower()
        
        if self.provider == "openai":
            self.model = model or "gpt-4o-mini"
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OPENAI_API_KEY environment variable is required for OpenAI provider")
            self.client = openai.AsyncOpenAI(api_key=api_key)
        elif self.provider == "gemini":
            self.model = model or "gemini-1.5-flash"
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise ValueError("GEMINI_API_KEY environment variable is required for Gemini provider")
            genai.configure(api_key=api_key)
            self.genai_model = genai.GenerativeModel(self.model)
        else:
            raise ValueError(f"Unsupported provider: {provider}. Use 'openai' or 'gemini'.")

    async def create_plan(self, user_request: str) -> dict:
        """
        Create an initial action plan from a natural language request.
        
        Args:
            user_request: The user's natural language description of what to extract.
        
        Returns:
            Dict with plan_summary, steps, and extraction_strategy.
        """
        if self.provider == "openai":
            return await self._openai_plan(user_request)
        else:
            return await self._gemini_plan(user_request)

    async def refine_plan(
        self,
        original_request: str,
        url: str,
        title: str,
        page_content: str,
        elements: list[dict],
        links: list[dict],
    ) -> dict:
        """
        Refine the plan after seeing actual page content.
        
        Args:
            original_request: The user's original instruction
            url: Current page URL
            title: Current page title
            page_content: Visible text from the page
            elements: Interactive elements on the page
            links: Links found on the page
        
        Returns:
            Refined action plan dict.
        """
        prompt = REPLAN_PROMPT.format(
            url=url,
            title=title,
            content=page_content[:8000],
            elements=json.dumps(elements[:30], indent=2),
            links=json.dumps(links[:30], indent=2),
            original_request=original_request,
        )
        
        if self.provider == "openai":
            return await self._openai_plan(prompt)
        else:
            return await self._gemini_plan(prompt)

    async def analyze_and_decide(self, context: str, question: str) -> str:
        """
        Ask the LLM a question about what to do next given the current context.
        Returns free-text response.
        """
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
        ]
        
        if self.provider == "openai":
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.2,
                max_tokens=1000,
            )
            return response.choices[0].message.content.strip()
        else:
            response = self.genai_model.generate_content(
                f"System: {SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {question}",
                generation_config=genai.GenerationConfig(temperature=0.2, max_output_tokens=1000),
            )
            return response.text.strip()

    # ── Private methods ───────────────────────────────────────────────

    async def _openai_plan(self, user_message: str) -> dict:
        """Generate a plan using OpenAI API."""
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            temperature=0.2,
            max_tokens=2000,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content
        return json.loads(content)

    async def _gemini_plan(self, user_message: str) -> dict:
        """Generate a plan using Google Gemini API."""
        full_prompt = (
            f"System instructions: {SYSTEM_PROMPT}\n\n"
            f"User request: {user_message}\n\n"
            "Respond with ONLY valid JSON, no markdown formatting."
        )
        response = self.genai_model.generate_content(
            full_prompt,
            generation_config=genai.GenerationConfig(
                temperature=0.2,
                max_output_tokens=2000,
                response_mime_type="application/json",
            ),
        )
        text = response.text.strip()
        # Clean potential markdown wrapping
        if text.startswith("```"):
            text = text.split("\n", 1)[1]
            text = text.rsplit("```", 1)[0]
        return json.loads(text)
