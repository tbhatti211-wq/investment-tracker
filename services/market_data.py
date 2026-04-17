# services/market_data.py
# ---------------------------------------------------------
# Fetches live stock/ETF prices via yfinance.
# Uses history(period='5d') — reliable on weekends and after hours.
# Also provides news headlines per ticker.
# ---------------------------------------------------------

import yfinance as yf
from datetime import datetime, timezone


def get_stock_data(tickers: list[str]) -> dict[str, dict]:
    """
    Fetch current price, daily change %, and company name.
    Uses history() instead of fast_info — avoids stale/None prices.
    """
    results = {}

    for ticker in tickers:
        ticker = ticker.strip().upper()
        try:
            data = yf.Ticker(ticker)
            hist = data.history(period="5d")

            if hist.empty or len(hist) < 1:
                raise ValueError("No price history returned")

            price      = float(hist["Close"].iloc[-1])
            prev_close = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else price
            change_pct = ((price - prev_close) / prev_close) * 100

            # Company name — info can fail for some ETFs; catch separately
            try:
                info = data.info
                name = info.get("shortName") or info.get("longName") or ticker
            except Exception:
                name = ticker

            results[ticker] = {
                "ticker":     ticker,
                "name":       name,
                "price":      round(price, 4),
                "change_pct": round(change_pct, 2),
                "error":      None,
            }

        except Exception as e:
            results[ticker] = {
                "ticker":     ticker,
                "name":       ticker,
                "price":      None,
                "change_pct": None,
                "error":      str(e),
            }

    return results


def get_news_for_tickers(tickers: list[str], max_per_ticker: int = 2) -> dict[str, list[dict]]:
    """
    Fetch recent news headlines for each ticker via yfinance.

    Returns:
        {
            "NVDA": [
                {"title": "...", "publisher": "Reuters", "time_str": "3h ago"},
                ...
            ],
            ...
        }
    """
    now     = datetime.now(tz=timezone.utc)
    results = {}

    for ticker in tickers:
        ticker = ticker.strip().upper()
        headlines = []
        try:
            news_items = yf.Ticker(ticker).news or []
            for item in news_items[:max_per_ticker * 2]:   # fetch extra to filter
                # yfinance v0.2+ nests everything under 'content'
                content   = item.get("content", item)      # fall back to item itself
                title     = content.get("title", "").strip()
                publisher = (content.get("provider") or {}).get("displayName", "").strip()
                pub_date  = content.get("pubDate", "") or content.get("displayTime", "")
                pub_ts    = 0

                if not title:
                    continue

                if pub_date:
                    try:
                        dt        = datetime.fromisoformat(pub_date.replace("Z", "+00:00"))
                        pub_ts    = int(dt.timestamp())
                        hours_ago = int((now - dt).total_seconds() / 3600)
                        time_str  = f"{hours_ago}h ago" if hours_ago < 48 else f"{hours_ago // 24}d ago"
                    except Exception:
                        time_str = ""
                else:
                    time_str = ""

                headlines.append({
                    "title":     title,
                    "publisher": publisher,
                    "time_str":  time_str,
                    "pub_ts":    pub_ts,
                })

                if len(headlines) >= max_per_ticker:
                    break
        except Exception:
            pass

        results[ticker] = headlines

    return results


def get_top_market_headlines(ticker_news: dict[str, list[dict]], top_n: int = 3) -> list[dict]:
    """
    Collect all headlines across all tickers, deduplicate by title,
    sort by recency, and return the top N.
    """
    seen   = set()
    all_hl = []

    for ticker, headlines in ticker_news.items():
        for h in headlines:
            title = h["title"]
            if title not in seen:
                seen.add(title)
                all_hl.append({**h, "ticker": ticker})

    all_hl.sort(key=lambda x: x.get("pub_ts", 0), reverse=True)
    return all_hl[:top_n]


if __name__ == "__main__":
    import json
    tickers = ["OKLO", "NVDA", "PLTR"]
    print(f"Fetching prices for: {tickers}\n")
    prices = get_stock_data(tickers)
    print(json.dumps(prices, indent=2))

    print(f"\nFetching news for: {tickers}\n")
    news = get_news_for_tickers(tickers)
    for t, items in news.items():
        print(f"{t}:")
        for h in items:
            print(f"  📰 {h['title']} — {h['publisher']}, {h['time_str']}")
