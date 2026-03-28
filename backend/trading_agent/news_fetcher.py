"""Optional CryptoPanic news fetcher — fails silently."""
import time
from datetime import datetime, timezone, timedelta
from typing import Optional
import urllib.request
import urllib.error
import json

_CACHE: dict = {}  # date_str → list of articles
_CACHE_TTL = 3600  # 1 hour


def fetch_news(date: str, symbol: str = "BTC") -> list[dict]:
    """
    Fetch crypto news for a given date.
    Returns list of {title, url, sentiment, published_at}.
    Returns empty list on any failure — this feature is optional.
    """
    cache_key = f"{date}_{symbol}"
    if cache_key in _CACHE:
        cached_at, articles = _CACHE[cache_key]
        if time.time() - cached_at < _CACHE_TTL:
            return articles

    try:
        # CryptoPanic free API (no auth needed for public feed)
        url = f"https://cryptopanic.com/api/v1/posts/?auth_token=free&currencies={symbol}&public=true&kind=news"
        req = urllib.request.Request(url, headers={"User-Agent": "StrategyIQ/1.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())

        target_date = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        window_start = target_date - timedelta(hours=12)
        window_end = target_date + timedelta(hours=12)

        articles = []
        for post in data.get("results", []):
            try:
                pub = datetime.fromisoformat(post["published_at"].replace("Z", "+00:00"))
                if window_start <= pub <= window_end:
                    articles.append({
                        "title": post.get("title", ""),
                        "url": post.get("url", ""),
                        "sentiment": post.get("votes", {}).get("positive", 0) - post.get("votes", {}).get("negative", 0),
                        "published_at": post["published_at"],
                    })
            except Exception:
                continue

        _CACHE[cache_key] = (time.time(), articles[:10])  # keep top 10
        return articles[:10]

    except Exception:
        return []
