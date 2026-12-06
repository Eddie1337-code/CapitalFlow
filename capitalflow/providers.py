import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Iterable


USER_AGENT = "CapitalFlow/1.0"


def get_json(url: str, timeout: int = 20):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_coingecko_markets(limit: int = 100):
    params = urllib.parse.urlencode({
        "vs_currency": "usd",
        "order": "market_cap_desc",
        "per_page": limit,
        "page": 1,
        "sparkline": "false",
        "price_change_percentage": "24h",
    })
    data = get_json(f"https://api.coingecko.com/api/v3/coins/markets?{params}")
    timestamp = datetime.now(timezone.utc).isoformat()

    for item in data:
        yield {
            "observed_at": timestamp,
            "asset_type": "crypto",
            "market": "global",
            "instrument": item["symbol"].upper(),
            "market_value_usd": item.get("market_cap"),
            "net_flow_usd": None,
            "price_usd": item.get("current_price"),
            "price_change_1d": item.get("price_change_percentage_24h"),
            "source": "coingecko",
            "quality": "estimated",
        }


INDEXES = {
    "S&P 500": "^GSPC",
    "Nasdaq 100": "^NDX",
    "DAX": "^GDAXI",
    "Euro STOXX 50": "^STOXX50E",
    "Nikkei 225": "^N225",
    "Hang Seng": "^HSI",
}


def fetch_yahoo_quote(symbol: str, instrument: str):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol, safe='')}?range=1d&interval=1d"
    data = get_json(url)["chart"]["result"][0]
    meta = data["meta"]
    quote = data["indicators"]["quote"][0]["close"]
    closes = [value for value in quote if value is not None]
    previous = meta.get("chartPreviousClose")
    price = meta.get("regularMarketPrice")
    change = None
    if previous and price:
        change = ((price / previous) - 1) * 100

    timestamp = datetime.now(timezone.utc).isoformat()
    return {
        "observed_at": timestamp,
        "asset_type": "equity",
        "market": "index",
        "instrument": instrument,
        "market_value_usd": None,
        "net_flow_usd": None,
        "price_usd": price,
        "price_change_1d": change,
        "source": "yahoo",
        "quality": "market_data",
    }


def fetch_public_markets() -> list[dict]:
    records = list(fetch_coingecko_markets())
    for instrument, symbol in INDEXES.items():
        try:
            records.append(fetch_yahoo_quote(symbol, instrument))
        except Exception as exc:
            print(f"Yahoo quote failed for {instrument}: {exc}")
    return records
