"""
Configuration settings for Browser Agent.
Load from environment variables or .env file.
"""

import os
from pathlib import Path
from dataclasses import dataclass, field

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


@dataclass
class Settings:
    """Application settings loaded from environment."""
    
    # AI Configuration
    ai_provider: str = os.getenv("AI_PROVIDER", "openai")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    ai_model: str = os.getenv("AI_MODEL", "")  # Empty = use default per provider
    
    # Browser Configuration
    headless: bool = os.getenv("HEADLESS", "true").lower() == "true"
    browser_timeout: int = int(os.getenv("BROWSER_TIMEOUT", "30000"))
    viewport_width: int = int(os.getenv("VIEWPORT_WIDTH", "1280"))
    viewport_height: int = int(os.getenv("VIEWPORT_HEIGHT", "900"))
    
    # Export Configuration
    export_dir: str = os.getenv("EXPORT_DIR", "exports")
    screenshot_dir: str = os.getenv("SCREENSHOT_DIR", "screenshots")
    
    # Streamlit
    streamlit_port: int = int(os.getenv("STREAMLIT_PORT", "8501"))

    def validate(self) -> list[str]:
        """Validate settings and return list of errors."""
        errors = []
        if self.ai_provider == "openai" and not self.openai_api_key:
            errors.append("OPENAI_API_KEY is required when using OpenAI provider")
        if self.ai_provider == "gemini" and not self.gemini_api_key:
            errors.append("GEMINI_API_KEY is required when using Gemini provider")
        return errors


# Singleton
settings = Settings()
