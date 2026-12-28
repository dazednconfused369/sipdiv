"""
Market data service.

Uses yfinance to fetch live/historical prices for NSE-listed stocks.
NSE tickers on Yahoo Finance need a ".NS" suffix (e.g. RELIANCE.NS, TCS.NS).

For mutual funds, Yahoo Finance coverage of Indian MF NAVs is inconsistent,
so this module is structured to make it easy to swap in a dedicated source
(e.g. AMFI NAV API) later without touching calling code.
"""
import asyncio
from functools import lru_cache
from typing import Dict, List

import yfinance as yf

_PRICE_CACHE: Dict[str, float] = {}


def _to_nse_symbol(ticker: str) -> str:
    ticker = ticker.strip().upper()
    if ticker.endswith(".NS") or ticker.endswith(".BO"):
        return ticker
    return f"{ticker}.NS"


def _fetch_price_sync(ticker: str) -> float:
    symbol = _to_nse_symbol(ticker)
    try:
        t = yf.Ticker(symbol)
        # fast_info is quicker than full .info
        price = t.fast_info.get("lastPrice") or t.fast_info.get("last_price")
        if not price:
            hist = t.history(period="1d")
            if not hist.empty:
                price = float(hist["Close"].iloc[-1])
        if price:
            _PRICE_CACHE[ticker.upper()] = float(price)
            return float(price)
    except Exception:
        pass
    # Fall back to last known cached price, else 0
    return _PRICE_CACHE.get(ticker.upper(), 0.0)


async def get_current_price(ticker: str) -> float:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _fetch_price_sync, ticker)


async def get_current_prices(tickers: List[str]) -> Dict[str, float]:
    results = await asyncio.gather(*[get_current_price(t) for t in tickers])
    return dict(zip(tickers, results))


async def get_historical_returns(tickers: List[str], period: str = "1y") -> "pd.DataFrame":
    """
    Returns a DataFrame of daily returns for the given tickers, with columns
    named by the ORIGINAL ticker (uppercase, no .NS/.BO suffix) rather than
    the Yahoo Finance symbol — keeps downstream consumers (correlation,
    clustering, optimization) decoupled from yfinance's naming quirks.
    """
    import pandas as pd

    symbol_to_ticker = {_to_nse_symbol(t): t.strip().upper() for t in tickers}

    def _fetch_hist():
        symbols = list(symbol_to_ticker.keys())
        data = yf.download(symbols, period=period, progress=False)["Close"]
        if isinstance(data, pd.Series):
            data = data.to_frame(name=symbols[0])
        data = data.rename(columns=symbol_to_ticker)
        return data.pct_change().dropna(how="all")

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _fetch_hist)
