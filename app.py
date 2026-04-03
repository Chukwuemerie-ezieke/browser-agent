"""
Browser Automation Agent — Streamlit Chat Interface
Run with: streamlit run app.py
"""

import asyncio
import os
import sys
from pathlib import Path

import streamlit as st

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).parent))

from core.agent import BrowserAgent


# ── Page Config ───────────────────────────────────────────────────────

st.set_page_config(
    page_title="Browser Agent",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom Styles ─────────────────────────────────────────────────────

st.markdown("""
<style>
    /* Main container */
    .main .block-container {
        padding-top: 2rem;
        max-width: 900px;
    }
    
    /* Chat message styling */
    .stChatMessage {
        border-radius: 12px;
    }
    
    /* Progress log styling */
    .progress-log {
        background: #1a1a2e;
        border: 1px solid #16213e;
        border-radius: 8px;
        padding: 12px 16px;
        margin: 4px 0;
        font-family: 'JetBrains Mono', 'Fira Code', monospace;
        font-size: 0.85em;
        color: #a8dadc;
    }
    
    /* Data preview table */
    .dataframe {
        font-size: 0.85em;
    }
    
    /* Sidebar styling */
    .sidebar .stButton > button {
        width: 100%;
    }
    
    /* Header */
    .agent-header {
        text-align: center;
        padding: 1rem 0 2rem 0;
    }
    .agent-header h1 {
        font-size: 1.8rem;
        font-weight: 700;
        margin-bottom: 0.3rem;
    }
    .agent-header p {
        color: #888;
        font-size: 0.95rem;
    }
</style>
""", unsafe_allow_html=True)


# ── Session State ─────────────────────────────────────────────────────

if "messages" not in st.session_state:
    st.session_state.messages = []

if "agent" not in st.session_state:
    st.session_state.agent = None

if "task_running" not in st.session_state:
    st.session_state.task_running = False

if "extraction_results" not in st.session_state:
    st.session_state.extraction_results = []


# ── Sidebar ───────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## ⚙️ Settings")
    
    # API Provider
    ai_provider = st.selectbox(
        "AI Provider",
        ["openai", "gemini"],
        index=0,
        help="Choose which LLM to use for planning extraction tasks",
    )
    
    # API Key input
    if ai_provider == "openai":
        api_key = st.text_input(
            "OpenAI API Key",
            type="password",
            value=os.getenv("OPENAI_API_KEY", ""),
            help="Your OpenAI API key (stored in session only)",
        )
        if api_key:
            os.environ["OPENAI_API_KEY"] = api_key
        
        model = st.selectbox(
            "Model",
            ["gpt-4o-mini", "gpt-4o", "gpt-4-turbo"],
            index=0,
        )
    else:
        api_key = st.text_input(
            "Gemini API Key",
            type="password",
            value=os.getenv("GEMINI_API_KEY", ""),
            help="Your Google Gemini API key (stored in session only)",
        )
        if api_key:
            os.environ["GEMINI_API_KEY"] = api_key
        
        model = st.selectbox(
            "Model",
            ["gemini-1.5-flash", "gemini-1.5-pro", "gemini-2.0-flash"],
            index=0,
        )
    
    headless = st.checkbox("Headless Mode", value=True, help="Run browser without visible window")
    
    st.divider()
    
    # Export section
    st.markdown("## 📁 Exports")
    
    if st.session_state.extraction_results:
        latest = st.session_state.extraction_results[-1]
        
        col1, col2 = st.columns(2)
        with col1:
            if st.button("📄 Export CSV", use_container_width=True):
                if st.session_state.agent:
                    path = st.session_state.agent.export_csv()
                    if path:
                        st.success(f"Saved: {Path(path).name}")
                    else:
                        st.warning("No data to export")
        with col2:
            if st.button("📋 Export JSON", use_container_width=True):
                if st.session_state.agent:
                    path = st.session_state.agent.export_json()
                    if path:
                        st.success(f"Saved: {Path(path).name}")
                    else:
                        st.warning("No data to export")
        
        st.caption(f"Last extraction: {latest.get('record_count', 0)} records")
    else:
        st.caption("No extractions yet")
    
    st.divider()
    
    # Task history
    st.markdown("## 📜 History")
    for i, msg in enumerate(st.session_state.messages):
        if msg["role"] == "user":
            st.caption(f"🔹 {msg['content'][:60]}...")
    
    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.extraction_results = []
        st.rerun()


# ── Main Chat Area ────────────────────────────────────────────────────

# Header
st.markdown("""
<div class="agent-header">
    <h1>🌐 Browser Agent</h1>
    <p>Describe what data you want to extract — I'll handle the rest.</p>
</div>
""", unsafe_allow_html=True)

# Example prompts
if not st.session_state.messages:
    st.markdown("#### Try these examples:")
    
    examples = [
        "Go to https://quotes.toscrape.com and extract all quotes with their authors",
        "Visit https://news.ycombinator.com and get the top 30 story titles and links",
        "Navigate to https://books.toscrape.com and extract book titles and prices from the first 2 pages",
    ]
    
    cols = st.columns(len(examples))
    for col, example in zip(cols, examples):
        with col:
            if st.button(example[:50] + "...", use_container_width=True, key=f"ex_{hash(example)}"):
                st.session_state.messages.append({"role": "user", "content": example})
                st.rerun()

# Render chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg["role"] == "assistant" and "data_preview" in msg:
            st.markdown(msg["content"])
            if msg["data_preview"]:
                import pandas as pd
                df = pd.DataFrame(msg["data_preview"][:20])
                st.dataframe(df, use_container_width=True)
                if len(msg["data_preview"]) > 20:
                    st.caption(f"Showing 20 of {len(msg['data_preview'])} records. Export for full data.")
            if msg.get("screenshots"):
                for ss in msg["screenshots"]:
                    if os.path.exists(ss):
                        st.image(ss, caption="Final screenshot", use_container_width=True)
        else:
            st.markdown(msg["content"])


# ── Chat Input ────────────────────────────────────────────────────────

if prompt := st.chat_input("Describe what you want to extract..."):
    # Validate API key
    if not api_key:
        st.error(f"Please enter your {ai_provider.upper()} API key in the sidebar.")
        st.stop()
    
    # Add user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # Execute task
    with st.chat_message("assistant"):
        progress_container = st.empty()
        status_text = st.empty()
        
        async def run_extraction():
            agent = BrowserAgent(
                ai_provider=ai_provider,
                ai_model=model,
                headless=headless,
                export_dir=str(Path(__file__).parent / "exports"),
                screenshot_dir=str(Path(__file__).parent / "screenshots"),
            )
            st.session_state.agent = agent
            
            progress_lines = []
            
            try:
                await agent.start()
                
                async for progress_msg in agent.execute_task(prompt):
                    progress_lines.append(progress_msg)
                    progress_container.markdown(
                        "\n\n".join(progress_lines)
                    )
                
                result = agent.get_result()
                st.session_state.extraction_results.append(result)
                
                return result, progress_lines
                
            except Exception as e:
                progress_lines.append(f"❌ Error: {e}")
                progress_container.markdown("\n\n".join(progress_lines))
                return None, progress_lines
            finally:
                await agent.stop()
        
        # Run the async extraction
        result, logs = asyncio.run(run_extraction())
        
        if result and result["data"]:
            # Build response message
            response_parts = ["\n\n".join(logs)]
            response_parts.append(f"\n\n---\n**Extracted {result['record_count']} records** from [{result['title']}]({result['url']})")
            
            response_content = "\n".join(response_parts)
            
            # Store in messages with data preview
            st.session_state.messages.append({
                "role": "assistant",
                "content": response_content,
                "data_preview": result["data"],
                "screenshots": result.get("screenshots", []),
            })
            
            # Show data table
            if result["data"] and len(result["data"][0]) > 1:  # Skip raw text results
                import pandas as pd
                df = pd.DataFrame(result["data"][:20])
                st.dataframe(df, use_container_width=True)
                if result["record_count"] > 20:
                    st.caption(f"Showing 20 of {result['record_count']} records. Use sidebar to export full data.")
            
            # Show screenshot
            for ss in result.get("screenshots", []):
                if os.path.exists(ss):
                    st.image(ss, caption="Final page screenshot", use_container_width=True)
        else:
            response_content = "\n\n".join(logs) if logs else "Something went wrong. Please try again."
            st.session_state.messages.append({
                "role": "assistant",
                "content": response_content,
            })
