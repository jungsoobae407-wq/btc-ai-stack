from __future__ import annotations

from typing import Final

import httpx
import pandas as pd


class BinanceSpotKlinesFetcher:
    DEFAULT_BASE_URL: Final[str] = "https://data-api.binance.vision"

    def __init__(self, base_url: str | None = None, timeout_seconds: float = 10.0) -> None:
        self.base_url = (base_url or self.DEFAULT_BASE_URL).rstrip("/")
        self.timeout_seconds = timeout_seconds

    def fetch_klines(self, symbol: str, interval: str, limit: int = 300) -> pd.DataFrame:
        url = f"{self.base_url}/api/v3/klines"
        params = {
            "symbol": symbol.upper(),
            "interval": interval,
            "limit": int(limit),
        }

        with httpx.Client(timeout=self.timeout_seconds) as client:
            response = client.get(url, params=params)
            response.raise_for_status()
            raw = response.json()

        if not isinstance(raw, list) or not raw:
            raise ValueError("Empty or invalid kline response")

        columns = [
            "open_time",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "close_time",
            "quote_asset_volume",
            "number_of_trades",
            "taker_buy_base_volume",
            "taker_buy_quote_volume",
            "ignore",
        ]
        df = pd.DataFrame(raw, columns=columns)

        numeric_cols = ["open", "high", "low", "close", "volume"]
        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
        df["close_time"] = pd.to_datetime(df["close_time"], unit="ms", utc=True)

        df = df[["open_time", "open", "high", "low", "close", "volume", "close_time"]].dropna()

        if df.empty:
            raise ValueError("No usable OHLCV rows after parsing")

        return df.reset_index(drop=True)
