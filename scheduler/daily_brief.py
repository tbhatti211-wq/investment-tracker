# scheduler/daily_brief.py
# ---------------------------------------------------------
# Main pipeline orchestrator for the daily morning brief.
#
# Flow per run:
#   1. Fetch all confirmed users from Supabase
#   2. For each user:
#       a. Load holdings + interest categories from DB
#       b. Call the 4 data services to gather market intel
#       c. Package into one clean brief_data dict
#       d. Pass to claude_analyst → generate brief text
#       e. Pass to email_sender → deliver to user
#   3. Log success / failure per user
# ---------------------------------------------------------

import os
import sys
import logging
from datetime import datetime, timezone

# Make sure project root is on the path when called from scheduler/
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv
load_dotenv()

from services.supabase_client import supabase
from services.market_data import get_stock_data, get_news_for_tickers, get_top_market_headlines
from services.crypto_data import get_crypto_data
from services.earnings_calendar import get_upcoming_earnings
from services.ipo_calendar import get_upcoming_ipos
from services.claude_analyst import generate_brief
from services.email_sender import send_brief

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

# Crypto asset types stored in holdings table
CRYPTO_ASSET_TYPES = {"crypto"}


# ---------------------------------------------------------
# Data loaders
# ---------------------------------------------------------

def fetch_all_users() -> list[dict]:
    """Return all confirmed users from Supabase Auth."""
    try:
        response = supabase.auth.admin.list_users()
        users = [
            {"id": str(u.id), "email": u.email}
            for u in response
            if u.email and u.confirmed_at
        ]
        log.info(f"Found {len(users)} confirmed user(s).")
        return users
    except Exception as e:
        log.error(f"Failed to fetch users: {e}")
        return []


def fetch_user_holdings(user_id: str) -> list[dict]:
    """Return all holdings rows for a user."""
    try:
        result = (
            supabase.table("holdings")
            .select("*")
            .eq("user_id", user_id)
            .execute()
        )
        return result.data or []
    except Exception as e:
        log.warning(f"  Could not load holdings for {user_id}: {e}")
        return []


def fetch_user_categories(user_id: str) -> list[str]:
    """Return list of category names the user selected."""
    try:
        result = (
            supabase.table("user_categories")
            .select("category_name")
            .eq("user_id", user_id)
            .execute()
        )
        return [row["category_name"] for row in (result.data or [])]
    except Exception as e:
        log.warning(f"  Could not load categories for {user_id}: {e}")
        return []


# ---------------------------------------------------------
# Brief assembler
# ---------------------------------------------------------

def build_brief_data(user: dict) -> dict:
    """
    Fetch all market data relevant to this user and return
    a single structured dict ready for the AI analyst.

    Structure:
    {
        "user_id":          str,
        "email":            str,
        "generated_at":     ISO timestamp,
        "interests":        [str, ...],
        "holdings": {
            "NVDA": {
                "ticker":           str,
                "name":             str,
                "shares":           float,
                "cost_basis":       float,   # per unit
                "total_cost":       float,
                "price":            float,
                "change_pct":       float,
                "current_value":    float,
                "gain_loss":        float,
                "gain_loss_pct":    float,
                "asset_type":       str,
            },
            ...
        },
        "portfolio_summary": {
            "total_cost":           float,
            "current_value":        float,
            "total_gain_loss":      float,
            "total_gain_loss_pct":  float,
        },
        "earnings":   [ {ticker, name, report_date, days_away}, ... ],
        "ipos":       [ {name, ticker, expected_date, exchange, price_range, shares}, ... ],
    }
    """
    user_id = user["id"]
    email   = user["email"]
    log.info(f"  Building brief for {email}")

    # ── 1. Load user data from DB ──────────────────────────
    holdings_rows = fetch_user_holdings(user_id)
    interests     = fetch_user_categories(user_id)

    # ── 2. Split holdings by asset type ───────────────────
    stock_tickers  = [h["ticker"] for h in holdings_rows if h["asset_type"] not in CRYPTO_ASSET_TYPES]
    crypto_tickers = [h["ticker"] for h in holdings_rows if h["asset_type"] in CRYPTO_ASSET_TYPES]

    # ── 3. Fetch live prices ───────────────────────────────
    stock_prices  = get_stock_data(stock_tickers)  if stock_tickers  else {}
    crypto_prices = get_crypto_data(crypto_tickers) if crypto_tickers else {}
    all_prices    = {**stock_prices, **crypto_prices}

    # ── 4. Build enriched holdings dict ───────────────────
    enriched_holdings = {}
    total_cost         = 0.0
    current_value      = 0.0

    for row in holdings_rows:
        ticker     = row["ticker"]
        shares     = float(row["shares"])
        cost_basis = float(row["cost_basis"])
        asset_type = row["asset_type"]
        total_cost_pos = shares * cost_basis

        price_data  = all_prices.get(ticker, {})
        price       = price_data.get("price")
        change_pct  = price_data.get("change_pct")
        name        = price_data.get("name", ticker)

        if price is not None:
            curr_val   = shares * price
            gain_loss  = curr_val - total_cost_pos
            gl_pct     = (gain_loss / total_cost_pos * 100) if total_cost_pos else 0.0
        else:
            curr_val  = None
            gain_loss = None
            gl_pct    = None

        enriched_holdings[ticker] = {
            "ticker":        ticker,
            "name":          name,
            "asset_type":    asset_type,
            "shares":        shares,
            "cost_basis":    cost_basis,
            "total_cost":    round(total_cost_pos, 2),
            "price":         round(price, 4)       if price       is not None else None,
            "change_pct":    round(change_pct, 2)  if change_pct  is not None else None,
            "current_value": round(curr_val, 2)    if curr_val    is not None else None,
            "gain_loss":     round(gain_loss, 2)   if gain_loss   is not None else None,
            "gain_loss_pct": round(gl_pct, 2)      if gl_pct      is not None else None,
        }

        total_cost    += total_cost_pos
        if curr_val is not None:
            current_value += curr_val

    total_gain_loss     = current_value - total_cost
    total_gain_loss_pct = (total_gain_loss / total_cost * 100) if total_cost else 0.0

    portfolio_summary = {
        "total_cost":          round(total_cost, 2),
        "current_value":       round(current_value, 2),
        "total_gain_loss":     round(total_gain_loss, 2),
        "total_gain_loss_pct": round(total_gain_loss_pct, 2),
    }

    # ── 5. Earnings — for tickers in holdings ─────────────
    all_tickers = list(enriched_holdings.keys())
    earnings = get_upcoming_earnings(all_tickers, days_ahead=7) if all_tickers else []

    # ── 6. IPOs — only if user selected IPOs interest ─────
    ipos = get_upcoming_ipos(days_ahead=30) if "IPOs" in interests else []

    # ── 7. News — per ticker + top market headlines ────────
    ticker_news       = get_news_for_tickers(all_tickers, max_per_ticker=2)
    market_headlines  = get_top_market_headlines(ticker_news, top_n=3)

    # Attach news to each holding
    for ticker in enriched_holdings:
        enriched_holdings[ticker]["news"] = ticker_news.get(ticker, [])

    # ── 8. Assemble ───────────────────────────────────────
    return {
        "user_id":          user_id,
        "email":            email,
        "generated_at":     datetime.now(tz=timezone.utc).isoformat(),
        "interests":        interests,
        "holdings":         enriched_holdings,
        "portfolio_summary": portfolio_summary,
        "earnings":         earnings,
        "ipos":             ipos,
        "market_headlines": market_headlines,
    }


# ---------------------------------------------------------
# Pipeline entry point
# ---------------------------------------------------------

def run():
    log.info("=== Daily Brief Pipeline Starting ===")
    users = fetch_all_users()

    if not users:
        log.warning("No users found. Exiting.")
        return

    success = 0
    failed  = 0

    for user in users:
        try:
            brief_data = build_brief_data(user)
            brief      = generate_brief(brief_data)
            send_brief(user["email"], brief, brief_data)
            log.info(f"  ✓ Brief sent to {user['email']}")
            success += 1
        except Exception as e:
            log.error(f"  ✗ Failed for {user['email']}: {e}")
            failed += 1

    log.info(f"=== Done. {success} sent, {failed} failed ===")


if __name__ == "__main__":
    # When run directly: build and print one user's brief_data (dry run)
    import json

    log.info("--- Dry run: building brief data for all users ---")
    users = fetch_all_users()

    if not users:
        log.warning("No users found.")
    else:
        for user in users:
            data = build_brief_data(user)
            print(f"\n{'='*60}")
            print(f"Brief data for: {data['email']}")
            print('='*60)
            print(json.dumps(data, indent=2, default=str))
