# services/ipo_calendar.py
# ---------------------------------------------------------
# Fetches upcoming IPOs for the next 30 days using
# the free NASDAQ IPO calendar API (no key required).
# ---------------------------------------------------------

import json
import requests
from datetime import datetime, timedelta, timezone


NASDAQ_IPO_URL = "https://api.nasdaq.com/api/ipo/calendar?date={year}-{month:02d}"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Origin": "https://www.nasdaq.com",
    "Referer": "https://www.nasdaq.com/",
}


def get_upcoming_ipos(days_ahead: int = 30) -> list[dict]:
    """
    Fetch upcoming IPOs within the next `days_ahead` days.

    Returns a list of dicts sorted by expected date:
        [
            {
                "name": "Some Company Inc.",
                "ticker": "SMCI",
                "expected_date": "2026-04-18",
                "exchange": "NASDAQ",
                "price_range": "$18.00 - $20.00",
                "shares": "10,000,000"
            },
            ...
        ]
    """
    now = datetime.now(tz=timezone.utc)
    cutoff = now + timedelta(days=days_ahead)
    ipos = []

    # Collect months we need to query (current + next if window spans two months)
    months_to_fetch = {(now.year, now.month)}
    if cutoff.month != now.month or cutoff.year != now.year:
        months_to_fetch.add((cutoff.year, cutoff.month))

    for year, month in sorted(months_to_fetch):
        url = NASDAQ_IPO_URL.format(year=year, month=month)
        try:
            resp = requests.get(url, headers=HEADERS, timeout=10)
            resp.raise_for_status()
            data = resp.json()

            # NASDAQ nests upcoming IPOs under data -> upcoming -> upcomingTable -> rows
            upcoming = (
                data.get("data", {})
                    .get("upcoming", {})
                    .get("upcomingTable", {})
                    .get("rows", [])
            ) or []

            for row in upcoming:
                # NASDAQ uses "expectedPriceDate" for upcoming IPOs, format: M/DD/YYYY
                date_str = row.get("expectedPriceDate", "").strip()
                if not date_str:
                    continue

                try:
                    ipo_date = datetime.strptime(date_str, "%m/%d/%Y").replace(tzinfo=timezone.utc)
                except ValueError:
                    continue

                if now <= ipo_date <= cutoff:
                    ipos.append({
                        "name": row.get("companyName", "").strip(),
                        "ticker": row.get("proposedTickerSymbol", "").strip(),
                        "expected_date": ipo_date.strftime("%Y-%m-%d"),
                        "exchange": row.get("proposedExchange", "").strip(),
                        "price_range": row.get("proposedSharePrice", "").strip(),
                        "shares": row.get("sharesOffered", "").strip(),
                    })

        except Exception as e:
            print(f"  Warning: failed to fetch IPO data for {year}-{month:02d}: {e}")
            continue

    ipos.sort(key=lambda x: x["expected_date"])
    return ipos


if __name__ == "__main__":
    print("Fetching upcoming IPOs (next 30 days)...\n")
    result = get_upcoming_ipos(days_ahead=30)
    if result:
        print(f"Found {len(result)} upcoming IPO(s):\n")
        print(json.dumps(result, indent=2))
    else:
        print("No upcoming IPOs found in the next 30 days.")
