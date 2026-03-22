from __future__ import annotations

import math

import pandas as pd

from src.config.settings import AppSettings
from src.schemas.ai_signal import MarketContext, MultiTimeframeContext


def _true_range(df: pd.DataFrame) -> pd.Series:
    prev_close = df["close"].shift(1)
    ranges = pd.concat(
        [
            (df["high"] - df["low"]).abs(),
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    )
    return ranges.max(axis=1)


def _atr(df: pd.DataFrame, window: int) -> pd.Series:
    return _true_range(df).rolling(window=window, min_periods=window).mean()


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def build_context(settings: AppSettings) -> MarketContext:
    return MarketContext(
        exchange=settings.exchange,
        symbol=settings.symbol,
        timeframe=settings.timeframe,
        regime="unknown",
        bias="neutral",
        volatility_state="normal",
        confidence=0.25,
        veto_factors=[],
    )


def build_context_from_ohlcv(
    settings: AppSettings,
    df: pd.DataFrame,
    timeframe: str,
) -> MarketContext:
    required = {"open", "high", "low", "close", "volume"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing OHLCV columns: {sorted(missing)}")

    if len(df) < max(settings.slow_ma_window, settings.atr_window) + 5:
        return MarketContext(
            exchange=settings.exchange,
            symbol=settings.symbol,
            timeframe=timeframe,
            regime="unknown",
            bias="neutral",
            volatility_state="normal",
            confidence=0.25,
            veto_factors=["insufficient_ohlcv_history"],
        )

    work = df.copy()
    for col in ["open", "high", "low", "close", "volume"]:
        work[col] = pd.to_numeric(work[col], errors="coerce")
    work = work.dropna().reset_index(drop=True)

    close = work["close"]
    fast_ma = close.rolling(settings.fast_ma_window, min_periods=settings.fast_ma_window).mean()
    slow_ma = close.rolling(settings.slow_ma_window, min_periods=settings.slow_ma_window).mean()
    atr = _atr(work, settings.atr_window)
    ret = close.pct_change()

    last_close = float(close.iloc[-1])
    last_fast = float(fast_ma.iloc[-1])
    last_slow = float(slow_ma.iloc[-1])
    last_atr = float(atr.iloc[-1])
    vol20 = float(ret.rolling(20, min_periods=20).std().iloc[-1])

    if any(math.isnan(x) for x in [last_fast, last_slow, last_atr, vol20]) or last_close <= 0 or last_slow <= 0:
        return MarketContext(
            exchange=settings.exchange,
            symbol=settings.symbol,
            timeframe=timeframe,
            regime="unknown",
            bias="neutral",
            volatility_state="normal",
            confidence=0.25,
            veto_factors=["indicator_nan_state"],
            last_close=last_close if last_close > 0 else None,
        )

    trend_gap = (last_fast - last_slow) / last_slow
    slow_slope = (float(slow_ma.iloc[-1]) - float(slow_ma.iloc[-5])) / float(slow_ma.iloc[-5])
    atr_pct = last_atr / last_close

    if atr_pct < 0.006:
        volatility_state = "low"
    elif atr_pct < 0.015:
        volatility_state = "normal"
    elif atr_pct < 0.030:
        volatility_state = "high"
    else:
        volatility_state = "extreme"

    if trend_gap > 0.003 and slow_slope > 0 and last_close > last_slow:
        regime = "bull"
        bias = "long"
    elif trend_gap < -0.003 and slow_slope < 0 and last_close < last_slow:
        regime = "bear"
        bias = "short"
    else:
        regime = "sideways"
        bias = "neutral"

    trend_component = min(abs(trend_gap) * 80.0, 0.40)
    slope_component = min(abs(slow_slope) * 40.0, 0.25)
    vol_penalty = 0.00
    if volatility_state == "high":
        vol_penalty = 0.08
    elif volatility_state == "extreme":
        vol_penalty = 0.18

    confidence = _clamp(0.30 + trend_component + slope_component - vol_penalty, 0.05, 0.95)

    veto_factors: list[str] = []
    if volatility_state == "extreme":
        veto_factors.append("extreme_volatility")
    if vol20 > 0.035:
        veto_factors.append("realized_volatility_spike")

    return MarketContext(
        exchange=settings.exchange,
        symbol=settings.symbol,
        timeframe=timeframe,
        regime=regime,
        bias=bias,
        volatility_state=volatility_state,
        confidence=confidence,
        veto_factors=veto_factors,
        last_close=last_close,
        atr_pct=atr_pct,
    )


def build_fallback_multi_timeframe_context(settings: AppSettings) -> MultiTimeframeContext:
    higher = MarketContext(
        exchange=settings.exchange,
        symbol=settings.symbol,
        timeframe="1d",
        regime="unknown",
        bias="neutral",
        volatility_state="normal",
        confidence=0.25,
        veto_factors=[],
    )
    middle = MarketContext(
        exchange=settings.exchange,
        symbol=settings.symbol,
        timeframe="4h",
        regime="unknown",
        bias="neutral",
        volatility_state="normal",
        confidence=0.25,
        veto_factors=[],
    )
    execution = MarketContext(
        exchange=settings.exchange,
        symbol=settings.symbol,
        timeframe=settings.timeframe,
        regime="unknown",
        bias="neutral",
        volatility_state="normal",
        confidence=0.25,
        veto_factors=[],
    )
    return MultiTimeframeContext(
        exchange=settings.exchange,
        symbol=settings.symbol,
        higher_tf=higher,
        middle_tf=middle,
        execution_tf=execution,
        composite_regime="unknown",
        composite_bias="neutral",
        alignment_score=0.20,
        veto_factors=["mtf_context_fallback"],
    )


def _compose_multi_timeframe_context(
    settings: AppSettings,
    higher: MarketContext,
    middle: MarketContext,
    execution: MarketContext,
) -> MultiTimeframeContext:
    veto_factors: list[str] = []

    for tf_name, ctx in [("1d", higher), ("4h", middle), ("15m", execution)]:
        for flag in ctx.veto_factors:
            veto_factors.append(f"{tf_name}:{flag}")

    if higher.bias == "long" and middle.bias == "long":
        composite_regime = "bull"
        composite_bias = "long"
        alignment_score = 0.82
    elif higher.bias == "short" and middle.bias == "short":
        composite_regime = "bear"
        composite_bias = "short"
        alignment_score = 0.82
    elif higher.bias == "long" and middle.bias == "neutral":
        composite_regime = "bull"
        composite_bias = "long"
        alignment_score = 0.64
    elif higher.bias == "short" and middle.bias == "neutral":
        composite_regime = "bear"
        composite_bias = "short"
        alignment_score = 0.64
    elif higher.bias == "neutral" and middle.bias == "neutral":
        if higher.regime == "sideways" and middle.regime == "sideways":
            composite_regime = "sideways"
            composite_bias = "neutral"
            alignment_score = 0.68
        else:
            composite_regime = "mixed"
            composite_bias = "neutral"
            alignment_score = 0.42
    else:
        composite_regime = "mixed"
        composite_bias = "neutral"
        alignment_score = 0.30
        veto_factors.append("top_down_conflict")

    if composite_bias == "long":
        if execution.bias == "long":
            alignment_score += 0.12
        elif execution.bias == "short":
            alignment_score -= 0.20
            veto_factors.append("execution_countertrend")
    elif composite_bias == "short":
        if execution.bias == "short":
            alignment_score += 0.12
        elif execution.bias == "long":
            alignment_score -= 0.20
            veto_factors.append("execution_countertrend")
    elif composite_regime == "sideways":
        if execution.regime == "sideways":
            alignment_score += 0.10
        elif execution.bias != "neutral":
            alignment_score -= 0.10

    if (
        higher.volatility_state == "extreme"
        or middle.volatility_state == "extreme"
        or execution.volatility_state == "extreme"
    ):
        veto_factors.append("mtf_extreme_volatility")

    alignment_score = _clamp(alignment_score, 0.05, 0.98)
    deduped_veto_factors = list(dict.fromkeys(veto_factors))

    return MultiTimeframeContext(
        exchange=settings.exchange,
        symbol=settings.symbol,
        higher_tf=higher,
        middle_tf=middle,
        execution_tf=execution,
        composite_regime=composite_regime,
        composite_bias=composite_bias,
        alignment_score=alignment_score,
        veto_factors=deduped_veto_factors,
    )


def build_multi_timeframe_context(
    settings: AppSettings,
    df_1d: pd.DataFrame,
    df_4h: pd.DataFrame,
    df_15m: pd.DataFrame,
) -> MultiTimeframeContext:
    higher = build_context_from_ohlcv(settings, df_1d, "1d")
    middle = build_context_from_ohlcv(settings, df_4h, "4h")
    execution = build_context_from_ohlcv(settings, df_15m, settings.timeframe)
    return _compose_multi_timeframe_context(settings, higher, middle, execution)
