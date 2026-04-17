# services/earnings_calendar.py
# ---------------------------------------------------------
# Fetches upcoming earnings reports for a list of tickers
# using yfinance. Filters to the next 7 days.
# ---------------------------------------------------------

import yfinance as yf
from datetime import datetime, timedelta, timezone


def get_upcoming_earnings(tickers: list[str], days_ahead: int = 7) -> list[dict]:
    """
    Return upcoming earnings reports within the next `days_ahead` days.

    Returns a list of dicts, sorted by report date:
        [
            {
                "ticker": "NVDA",
                "name": "NVIDIA Corporation",
                "report_date": "2026-04-16",
                "days_away": 3
            },
            ...
        ]
    """
    now = datetime.now(tz=timezone.utc)
    cutoff = now + timedelta(days=days_ahead)
    upcoming = []

    for ticker in tickers:
        ticker = ticker.strip().upper()
        try:
            stock = yf.Ticker(ticker)
            cal = stock.calendar

            if not cal or "Earnings Date" not in cal:
                continue

            earnings_dates = cal["Earnings Date"]
            if not earnings_dates:
                continue

            # yfinance returns a list of date objects
            report_date = earnings_dates[0]

            # Normalise to date object
            if hasattr(report_date, "date"):
                report_date = report_date.date()

            report_dt = datetime.combine(report_date, datetime.min.time(), tzinfo=timezone.utc)

            if now <= report_dt <= cutoff:
                name = stock.info.get("shortName") or stock.info.get("longName") or ticker
                days_away = (report_date - now.date()).days

                upcoming.append({
                    "ticker": ticker,
                    "name": name,
                    "report_date": report_date.strftime("%Y-%m-%d"),
                    "days_away": days_away,
                })

        except Exception:
            continue

    upcoming.sort(key=lambda x: x["report_date"])
    return upcoming


if __name__ == "__main__":
    import json
    tickers = ["OKLO", "NVDA", "PLTR", "UNH"]
    print(f"Checking earnings in next 7 days for: {tickers}\n")
    result = get_upcoming_earnings(tickers, days_ahead=7)
    if result:
        print(json.dumps(result, indent=2))
    else:
        print("No earnings in the next 7 days. Showing all upcoming dates:\n")
        for t in tickers:
            cal = yf.Ticker(t).calendar
            date = cal.get("Earnings Date", [None])[0] if cal else None
            print(f"  {t}: {date}")
