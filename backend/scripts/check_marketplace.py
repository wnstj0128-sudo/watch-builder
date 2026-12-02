"""One official keyword search per configured provider; no seeds or DB mutations.

Run from backend: .\.venv\Scripts\python.exe scripts/check_marketplace.py
Only public product summaries and configuration booleans are printed.
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.marketplace.live import get_live_providers


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", default="Seiko SKX007 bezel")
    parser.add_argument("--provider", choices=["ALIEXPRESS", "EBAY", "AMAZON", "COUPANG"])
    args = parser.parse_args()
    for name, provider in get_live_providers().items():
        if args.provider and name != args.provider:
            continue
        result = await provider.search_products(args.query, limit=5)
        print(json.dumps({"provider": name, "implementation": provider.implementation,
            "configured": provider.configured, "status": result.status, "error": result.error,
            "result_count": len(result.items), "items": [{"title": p.title, "price": p.price,
                "currency": p.currency, "image_present": bool(p.image_url),
                "purchase_url_present": bool(p.purchase_url), "affiliate": bool(p.affiliate_url),
                "availability": p.availability} for p in result.items]}, ensure_ascii=True))


if __name__ == "__main__":
    asyncio.run(main())
