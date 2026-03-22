from __future__ import annotations

from collections import deque
from typing import Any

import pandas as pd

from src.config.settings import AppSettings
from src.core.context_engine import (
    _compose_multi_timeframe_context,
    build_context_from_ohlcv,
)
from src.schemas.ai_signal import MultiTimeframeContext


class BarMTFContextAdapter:
    """
    Base input bars are assumed to be 5-minute bars from Nautilus.
    We build true resampled MTF frames from that base stream.

    Profile priority:
      1) 1d / 4h / 15m   (preferred, requires a lot of base bars)
      2) 4h / 1h / 15m
      3) 1h / 15m / 5m   (minimum real MTF fallback)
    """

    BASE_TIMEFRAME = "5m"
    BASE_RULE = "5min"

    # profile_name, higher_tf, higher_rule, middle_tf, middle_rule, execution_tf, execution_rule
    PROFILES = [
        ("1d_4h_15m", "1d", "1D", "4h", "4H", "15m", "15min"),
        ("4h_1h_15m", "4h", "4H", "1h", "1H", "15m", "15min"),
        ("1h_15m_5m", "1h", "1H", "15m", "15min", "5m", "5min"),
    ]

    RULE_TO_BASE_MULTIPLIER = {
        "1D": 288,     # 24h * 60 / 5
        "4H": 48,      # 4h * 60 / 5
        "1H": 12,      # 1h * 60 / 5
        "15min": 3,    # 15m / 5m
        "5min": 1,
    }

    def __init__(self, settings: AppSettings | None = None, max_bars: int = 25000) -> None:
        self.settings = settings or AppSettings()
        self._rows: deque[dict[str, Any]] = deque(maxlen=max_bars)

    @staticmethod
    def _to_float(value: Any) -> float:
        try:
            return float(value)
        except Exception:
            return float(str(value))

    @staticmethod
    def _ts_to_utc(ts_event: Any) -> pd.Timestamp:
        return pd.to_datetime(int(ts_event), unit="ns", utc=True)

    def append_bar(self, bar: Any) -> None:
        ts = self._ts_to_utc(bar.ts_event)
        self._rows.append(
            {
                "open_time": ts,
                "open": self._to_float(bar.open),
                "high": self._to_float(bar.high),
                "low": self._to_float(bar.low),
                "close": self._to_float(bar.close),
                "volume": self._to_float(getattr(bar, "volume", 0.0)),
                "close_time": ts,
            }
        )

    def __len__(self) -> int:
        return len(self._rows)

    def _min_rows_needed(self) -> int:
        return max(self.settings.slow_ma_window, self.settings.atr_window) + 5

    def _required_base_bars_for_rule(self, rule: str) -> int:
        return self.RULE_TO_BASE_MULTIPLIER[rule] * self._min_rows_needed()

    def required_base_bars(self) -> int:
        """
        Minimum bars needed for the smallest real MTF profile:
        1h / 15m / 5m
        """
        _, higher_tf, higher_rule, *_ = self.PROFILES[-1]
        _ = higher_tf
        return self._required_base_bars_for_rule(higher_rule)

    def ready(self) -> bool:
        return len(self._rows) >= self.required_base_bars()

    def _rows_to_df(self) -> pd.DataFrame:
        df = pd.DataFrame(list(self._rows))
        if df.empty:
            raise ValueError("No bars in adapter buffer")

        df = (
            df.sort_values("close_time")
            .drop_duplicates(subset=["close_time"], keep="last")
            .reset_index(drop=True)
        )
        return df

    def _resample_ohlcv(self, df: pd.DataFrame, rule: str) -> pd.DataFrame:
        if rule == self.BASE_RULE:
            out = df.copy()
            out = out.sort_values("close_time").reset_index(drop=True)
            return out

        work = df.copy()
        work = work.set_index("close_time")

        resampled = work.resample(rule, label="right", closed="right").agg(
            {
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
                "volume": "sum",
            }
        )

        resampled = resampled.dropna(subset=["open", "high", "low", "close"]).reset_index()
        resampled["open_time"] = resampled["close_time"]

        return resampled[
            ["open_time", "open", "high", "low", "close", "volume", "close_time"]
        ].reset_index(drop=True)

    def _select_profile(self) -> tuple[str, str, str, str, str, str, str]:
        base_bars = len(self._rows)

        for profile in self.PROFILES:
            _, higher_tf, higher_rule, middle_tf, middle_rule, execution_tf, execution_rule = profile
            _ = (middle_tf, middle_rule, execution_tf, execution_rule)
            required = self._required_base_bars_for_rule(higher_rule)
            if base_bars >= required:
                return profile

        raise ValueError(
            f"Not enough bars for true MTF context. "
            f"bars={base_bars}, required_min={self.required_base_bars()}"
        )

    def build_context(self) -> MultiTimeframeContext:
        if not self.ready():
            raise ValueError(
                f"Not enough bars in buffer to build MTF context. "
                f"bars={len(self._rows)}, required_min={self.required_base_bars()}"
            )

        df = self._rows_to_df()

        _, higher_tf, higher_rule, middle_tf, middle_rule, execution_tf, execution_rule = self._select_profile()

        higher_df = self._resample_ohlcv(df, higher_rule)
        middle_df = self._resample_ohlcv(df, middle_rule)
        execution_df = self._resample_ohlcv(df, execution_rule)

        higher_ctx = build_context_from_ohlcv(self.settings, higher_df, higher_tf)
        middle_ctx = build_context_from_ohlcv(self.settings, middle_df, middle_tf)
        execution_ctx = build_context_from_ohlcv(self.settings, execution_df, execution_tf)

        return _compose_multi_timeframe_context(
            self.settings,
            higher_ctx,
            middle_ctx,
            execution_ctx,
        )