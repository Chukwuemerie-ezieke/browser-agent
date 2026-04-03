# 🌐 Browser Agent

An AI-powered browser automation agent for data extraction. Describe what you want to collect in plain English — the agent navigates websites, identifies the right elements, and returns structured data.

Built with **Python**, **Playwright**, and **OpenAI/Gemini** APIs.

---

## Features

- **Natural language input** — Describe what to extract in plain English
- **AI-powered planning** — LLM analyzes pages and creates extraction strategies
- **Automatic navigation** — Handles clicks, scrolling, pagination, and form filling
- **Structured data output** — Export to CSV and JSON
- **Screenshot capture** — Visual verification of what the agent sees
- **Dual interface** — Chat-style web UI (Streamlit) and command-line
- **Multiple AI providers** — OpenAI (GPT-4o) and Google Gemini support
- **Headless & headed modes** — Run invisibly or watch the browser work

---

## Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/YOUR_USERNAME/browser-agent.git
cd browser-agent

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your API key
```

At minimum, set one of:
- `OPENAI_API_KEY` — for OpenAI (default provider)
- `GEMINI_API_KEY` — for Google Gemini

### 3. Run

**Web UI (Streamlit):**
```bash
streamlit run app.py
```

**Command Line:**
```bash
python cli.py "Go to https://quotes.toscrape.com and extract all quotes with their authors"
```

---

## Usage Examples

### Web UI
Open the Streamlit app and type natural language instructions in the chat:

```
Extract all product names and prices from https://books.toscrape.com
```

```
Visit https://news.ycombinator.com and get the top 30 story titles with links
```

```
Go to https://quotes.toscrape.com, extract all quotes, authors, and tags from the first 3 pages
```

### CLI

```bash
# Basic extraction
python cli.py "Extract all quotes from https://quotes.toscrape.com"

# Specify output format
python cli.py "Get book titles and prices from https://books.toscrape.com" --format csv

# Use Gemini instead of OpenAI
python cli.py "Extract article headlines from https://news.ycombinator.com" --provider gemini

# Run with visible browser window
python cli.py "Navigate to https://example.com and extract all links" --headed

# Custom output directory
python cli.py "Extract data from https://example.com" --output-dir ./my-exports
```

---

## Project Structure

```
browser-agent/
├── app.py                  # Streamlit web UI
├── cli.py                  # Command-line interface
├── core/
│   ├── __init__.py
│   ├── browser_engine.py   # Playwright browser automation
│   ├── ai_planner.py       # LLM-powered action planning
│   └── agent.py            # Orchestrator (ties engine + planner)
├── config/
│   ├── __init__.py
│   └── settings.py         # Environment-based configuration
├── exports/                # Extracted data (CSV/JSON)
├── screenshots/            # Page screenshots
├── .env.example            # Environment variable template
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                  User Interface                      │
│           (Streamlit Chat / CLI)                     │
└──────────────────┬──────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────┐
│                BrowserAgent                          │
│          (Orchestrator / Runtime)                    │
│                                                     │
│  ┌─────────────────┐    ┌────────────────────────┐  │
│  │  BrowserEngine   │    │     AIPlanner          │  │
│  │  (Playwright)    │    │  (OpenAI / Gemini)     │  │
│  │                  │    │                        │  │
│  │  • Navigate      │◄──►│  • Create plan         │  │
│  │  • Click/Fill    │    │  • Refine strategy     │  │
│  │  • Extract data  │    │  • Analyze page        │  │
│  │  • Screenshot    │    │  • Decide next steps   │  │
│  └─────────────────┘    └────────────────────────┘  │
│                                                     │
│  ┌─────────────────────────────────────────────┐    │
│  │           ExtractionResult                   │    │
│  │  • Structured data  • Screenshots  • Logs   │    │
│  │  • Export CSV       • Export JSON            │    │
│  └─────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────┘
```

### How It Works

1. **You describe the task** in natural language
2. **AIPlanner** creates an action plan (which pages to visit, what to click, where to look)
3. **BrowserEngine** executes the plan step by step using Playwright
4. If the initial plan needs refinement, the agent **analyzes the actual page** and creates a more specific plan
5. Data is **extracted, structured, and exported** to CSV/JSON
6. You see **progress updates, data preview, and screenshots** in real time

---

## Configuration

All settings can be configured via environment variables (`.env` file):

| Variable | Default | Description |
|----------|---------|-------------|
| `AI_PROVIDER` | `openai` | AI provider: `openai` or `gemini` |
| `OPENAI_API_KEY` | — | OpenAI API key |
| `GEMINI_API_KEY` | — | Google Gemini API key |
| `AI_MODEL` | (auto) | Model override |
| `HEADLESS` | `true` | Run browser without window |
| `BROWSER_TIMEOUT` | `30000` | Page load timeout (ms) |
| `VIEWPORT_WIDTH` | `1280` | Browser viewport width |
| `VIEWPORT_HEIGHT` | `900` | Browser viewport height |
| `EXPORT_DIR` | `exports` | Data export directory |
| `SCREENSHOT_DIR` | `screenshots` | Screenshot directory |

---

## Cloud Deployment

### Deploy to a VPS (e.g., DigitalOcean, Linode, AWS EC2)

```bash
# On your server
git clone https://github.com/YOUR_USERNAME/browser-agent.git
cd browser-agent

# Install Python 3.11+
sudo apt update && sudo apt install python3.11 python3.11-venv

# Setup
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
playwright install chromium
playwright install-deps  # Install system dependencies

# Configure
cp .env.example .env
nano .env  # Add your API keys

# Run with Streamlit
streamlit run app.py --server.port 8501 --server.address 0.0.0.0
```

### Deploy with Docker (optional)

Create a `Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN playwright install chromium && playwright install-deps

COPY . .

EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

```bash
docker build -t browser-agent .
docker run -p 8501:8501 --env-file .env browser-agent
```

---

## Extending the Agent

### Add Custom Actions

Edit `core/browser_engine.py` to add new browser capabilities:

```python
async def custom_action(self, param: str) -> dict:
    """Your custom browser action."""
    # Use self.page (Playwright Page object) for any browser interaction
    result = await self.page.evaluate("() => { /* JS code */ }")
    return {"result": result}
```

Then register it in `core/agent.py` → `_execute_action()` method.

### Add New AI Providers

Edit `core/ai_planner.py` to add support for additional LLM providers (Anthropic, Mistral, local models, etc.) following the same pattern as OpenAI/Gemini.

---

## License

MIT License — use freely for personal and commercial projects.

---

## Author

Built by **Harmony Digital Consults Ltd**
