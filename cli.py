"""
Browser Automation Agent — Command Line Interface
Run with: python cli.py "your extraction instruction here"
"""

import argparse
import asyncio
import sys
from pathlib import Path

from core.agent import BrowserAgent


async def main():
    parser = argparse.ArgumentParser(
        description="AI-powered browser automation agent for data extraction",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python cli.py "Go to https://quotes.toscrape.com and extract all quotes with authors"
  python cli.py "Visit https://news.ycombinator.com and get top 30 story titles and links" --format csv
  python cli.py "Extract product names and prices from https://books.toscrape.com" --provider gemini
        """,
    )
    parser.add_argument("instruction", help="Natural language extraction instruction")
    parser.add_argument("--provider", choices=["openai", "gemini"], default="openai", help="AI provider (default: openai)")
    parser.add_argument("--model", default=None, help="Override AI model name")
    parser.add_argument("--format", choices=["csv", "json", "both"], default="both", help="Export format (default: both)")
    parser.add_argument("--headed", action="store_true", help="Run browser with visible window")
    parser.add_argument("--output-dir", default="exports", help="Directory for exported data")
    parser.add_argument("--screenshot-dir", default="screenshots", help="Directory for screenshots")

    args = parser.parse_args()

    print(f"\n🌐 Browser Agent")
    print(f"{'─' * 50}")
    print(f"Provider: {args.provider}")
    print(f"Model: {args.model or 'default'}")
    print(f"Headless: {not args.headed}")
    print(f"{'─' * 50}\n")

    agent = BrowserAgent(
        ai_provider=args.provider,
        ai_model=args.model,
        headless=not args.headed,
        export_dir=args.output_dir,
        screenshot_dir=args.screenshot_dir,
    )

    try:
        await agent.start()

        async for progress in agent.execute_task(args.instruction):
            print(progress)

        result = agent.get_result()
        print(f"\n{'─' * 50}")
        print(f"📊 Results: {result['record_count']} records extracted")
        print(f"🔗 URL: {result['url']}")
        print(f"📄 Title: {result['title']}")

        # Export
        if args.format in ("csv", "both"):
            csv_path = agent.export_csv()
            if csv_path:
                print(f"📁 CSV: {csv_path}")

        if args.format in ("json", "both"):
            json_path = agent.export_json()
            if json_path:
                print(f"📁 JSON: {json_path}")

        # Screenshots
        if result["screenshots"]:
            print(f"📸 Screenshots: {', '.join(result['screenshots'])}")

        # Preview first few records
        if result["data"]:
            print(f"\n{'─' * 50}")
            print("📋 Data Preview (first 5 records):\n")
            for i, record in enumerate(result["data"][:5]):
                print(f"  Record {i+1}:")
                for key, value in record.items():
                    val_str = str(value)[:100]
                    print(f"    {key}: {val_str}")
                print()

    except KeyboardInterrupt:
        print("\n⛔ Interrupted by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)
    finally:
        await agent.stop()


if __name__ == "__main__":
    asyncio.run(main())
