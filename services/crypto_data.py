# services/crypto_data.py
# ---------------------------------------------------------
# Fetches live crypto prices and 24hr change via
# CoinGecko's free public API — no API key required.
# ---------------------------------------------------------

import json
import requests


COINGECKO_URL = (
    "https://api.coingecko.com/api/v3/simple/price"
    "?ids={ids}&vs_currencies=usd&include_24hr_change=true"
)

# Map ticker → (CoinGecko ID, display name)
TICKER_TO_ID = {
    "BTC":   ("bitcoin",      "Bitcoin"),
    "ETH":   ("ethereum",     "Ethereum"),
    "SOL":   ("solana",       "Solana"),
    "XRP":   ("ripple",       "XRP"),
    "DOGE":  ("dogecoin",     "Dogecoin"),
    "ADA":   ("cardano",      "Cardano"),
    "AVAX":  ("avalanche-2",  "Avalanche"),
    "LINK":  ("chainlink",    "Chainlink"),
    "DOT":   ("polkadot",     "Polkadot"),
    "MATIC": ("matic-network","Polygon"),
}


def get_crypto_data(tickers: list[str]) -> dict[str, dict]:
    """
    Fetch current USD price and 24hr change % for each ticker.

    Returns:
        {
            "BTC": {
                "ticker": "BTC",
                "price": 83000.12,
                "change_pct": 1.45,
                "error": None
            },
            ...
        }
    """
    results = {}
    tickers = [t.strip().upper() for t in tickers]

    # Separate known and unknown tickers
    known   = {t: TICKER_TO_ID[t] for t in tickers if t in TICKER_TO_ID}
    unknown = [t for t in tickers if t not in TICKER_TO_ID]

    for t in unknown:
        results[t] = {
            "ticker": t,
            "name": t,
            "price": None,
            "change_pct": None,
            "error": f"'{t}' not in supported coin list",
        }

    if not known:
        return results

    ids_param = ",".join(coin_id for coin_id, _ in known.values())
    url = COINGECKO_URL.format(ids=ids_param)

    try:
        resp = requests.get(url, timeout=10, headers={"User-Agent": "investment-tracker/1.0"})
        resp.raise_for_status()
        data = resp.json()

        for ticker, (coin_id, display_name) in known.items():
            coin   = data.get(coin_id, {})
            price  = coin.get("usd")
            change = coin.get("usd_24h_change")

            if price is None:
                results[ticker] = {
                    "ticker": ticker,
                    "name": display_name,
                    "price": None,
                    "change_pct": None,
                    "error": "No data returned from CoinGecko",
                }
            else:
                results[ticker] = {
                    "ticker": ticker,
                    "name": display_name,
                    "price": round(price, 4),
                    "change_pct": round(change, 2) if change is not None else None,
                    "error": None,
                }

    except Exception as e:
        for ticker, (_, display_name) in known.items():
            results[ticker] = {
                "ticker": ticker,
                "name": display_name,
                "price": None,
                "change_pct": None,
                "error": str(e),
            }

    return results


if __name__ == "__main__":
    tickers = ["BTC", "ETH"]
    print(f"Fetching crypto data for: {tickers}\n")
    result = get_crypto_data(tickers)
    print(json.dumps(result, indent=2))
