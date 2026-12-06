import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone


USER_AGENT = "CapitalFlow/1.0"
STABLECOIN_SYMBOLS = {"USDT","USDC","USDS","DAI","FDUSD","USDE","TUSD","BUSD","USDD","PYUSD","BFUSD","EURC","USYC","USTB","USR","CUSD","USDX","USDP","GUSD","LUSD","SUSD","FRAX"}


def get_json(url: str, timeout: int = 20):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_coingecko_markets(limit: int = 50):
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
        if item["symbol"].upper() in STABLECOIN_SYMBOLS:
            continue
        yield {
            "observed_at": timestamp,
            "asset_type": "crypto",
            "market": "global",
            "instrument": item["symbol"].upper(),
            "sector": "Crypto",
            "market_value_usd": item.get("market_cap"),
            "net_flow_usd": None,
            "price_usd": item.get("current_price"),
            "price_change_1d": item.get("price_change_percentage_24h"),
            "source": "coingecko",
            "quality": "estimated",
        }


EQUITY_MARKETS = {
    "S&P 500": ("US", "^GSPC"),
    "Nasdaq 100": ("US", "^NDX"),
    "Dow Jones": ("US", "^DJI"),
    "Russell 2000": ("US", "^RUT"),
    "DAX": ("Germany", "^GDAXI"),
    "Euro STOXX 50": ("Europe", "^STOXX50E"),
    "Nikkei 225": ("Japan", "^N225"),
    "Hang Seng": ("China/Hong Kong", "^HSI"),
    "Shanghai Composite": ("China", "000001.SS"),
    "CSI 300": ("China", "000300.SS"),
}

SECTOR_ETFS = {
    "Technology": ("US", "XLK"),
    "Financials": ("US", "XLF"),
    "Healthcare": ("US", "XLV"),
    "Consumer Discretionary": ("US", "XLY"),
    "Communication Services": ("US", "XLC"),
}

COMMODITIES = {
    "Gold": ("GC=F", "Metals"),
    "Silver": ("SI=F", "Metals"),
    "Crude Oil": ("CL=F", "Energy"),
    "Natural Gas": ("NG=F", "Energy"),
    "Copper": ("HG=F", "Industrial Metals"),
}

CURRENCIES = {
    "EUR/USD": ("EURUSD=X", "EUR"),
    "USD/JPY": ("USDJPY=X", "JPY"),
    "USD/CNY": ("USDCNY=X", "CNY"),
    "US Dollar Index": ("DX-Y.NYB", "USD"),
}

REAL_ESTATE = {
    "US REITs": ("VNQ", "US"),
    "US Real Estate": ("IYR", "US"),
}


def fetch_yahoo_quote(symbol: str, instrument: str, asset_type: str, market: str, sector: str = "General"):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol, safe='')}?range=5y&interval=1wk"
    data = get_json(url)["chart"]["result"][0]
    meta = data["meta"]
    quote = data["indicators"]["quote"][0]["close"]
    timestamps = data["timestamp"]
    closes = [value for value in quote if value is not None]
    previous = meta.get("chartPreviousClose")
    price = meta.get("regularMarketPrice")
    change = None
    if previous and price:
        change = ((price / previous) - 1) * 100

    records = []
    pairs = [(timestamps[index], value) for index, value in enumerate(quote) if value is not None]
    for unix_timestamp, close in pairs:
        observed = datetime.fromtimestamp(unix_timestamp, timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
        market_value = None
        if instrument == "Gold":
            ounces = 216000 * 1000 * 31.1034768
            market_value = close * ounces
        elif instrument == "Silver":
            ounces = 1_740_000 * 1000 * 31.1034768
            market_value = close * ounces
        records.append({
            "observed_at": observed,
            "asset_type": asset_type,
            "market": market,
            "instrument": instrument,
            "sector": sector,
            "market_value_usd": market_value,
            "net_flow_usd": None,
            "price_usd": close,
            "price_change_1d": None,
            "source": "yahoo",
            "quality": "market_data",
        })
    records[-1]["price_change_1d"] = change
    return records


def fetch_crypto_history(limit: int = 50):
    records = []
    params = urllib.parse.urlencode({
        "vs_currency": "usd",
        "order": "market_cap_desc",
        "per_page": limit,
        "page": 1,
        "sparkline": "false",
    })
    coins = get_json(f"https://api.coingecko.com/api/v3/coins/markets?{params}")
    for coin in coins:
        if coin["symbol"].upper() in STABLECOIN_SYMBOLS:
            continue
        try:
            market_chart = get_json(
                f"https://api.coingecko.com/api/v3/coins/{coin['id']}/market_chart?vs_currency=usd&days=1825"
            )
        except Exception:
            continue
        prices = market_chart.get("prices", [])
        caps = market_chart.get("market_caps", [])
        cap_by_time = {int(round(item[0] / 86400000)): item[1] for item in caps}
        previous = None
        for timestamp_ms, price in prices:
            day = int(round(timestamp_ms / 86400000))
            observed = datetime.fromtimestamp(timestamp_ms / 1000, timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
            change = None
            if previous:
                change = ((price / previous) - 1) * 100
            records.append({
                "observed_at": observed,
                "asset_type": "crypto",
                "market": "global",
                "instrument": coin["symbol"].upper(),
                "sector": "Crypto",
                "market_value_usd": cap_by_time.get(day),
                "net_flow_usd": None,
                "price_usd": price,
                "price_change_1d": change,
                "source": "coingecko",
                "quality": "estimated",
            })
            previous = price
    return records


def fetch_public_markets() -> list[dict]:
    records = list(fetch_coingecko_markets())
    for record in records:
        record["sector"] = "Crypto"

    for instrument, (market, symbol) in EQUITY_MARKETS.items():
        try:
            records.extend(fetch_yahoo_quote(symbol, instrument, "equity", market))
        except Exception as exc:
            print(f"Yahoo quote failed for {instrument}: {exc}")

    for sector, (market, symbol) in SECTOR_ETFS.items():
        try:
            records.extend(fetch_yahoo_quote(symbol, sector, "equity_sector", market, sector))
        except Exception as exc:
            print(f"Yahoo quote failed for {sector}: {exc}")

    for instrument, (symbol, sector) in COMMODITIES.items():
        try:
            records.extend(fetch_yahoo_quote(symbol, instrument, "commodity", "global", sector))
        except Exception as exc:
            print(f"Yahoo quote failed for {instrument}: {exc}")

    for instrument, (symbol, sector) in CURRENCIES.items():
        try:
            records.extend(fetch_yahoo_quote(symbol, instrument, "currency", "fx", sector))
        except Exception as exc:
            print(f"Yahoo quote failed for {instrument}: {exc}")

    for instrument, (symbol, market) in REAL_ESTATE.items():
        try:
            records.extend(fetch_yahoo_quote(symbol, instrument, "real_estate", market, "Real Estate"))
        except Exception as exc:
            print(f"Yahoo quote failed for {instrument}: {exc}")

    try:
        records.extend(fetch_crypto_history())
    except Exception as exc:
        print(f"Crypto history failed: {exc}")
    return records
