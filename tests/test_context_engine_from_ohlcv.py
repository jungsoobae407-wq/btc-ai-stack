import pandas as pd

from src.config.settings import AppSettings
from src.core.context_engine import build_context_from_ohlcv, build_multi_timeframe_context


def _make_df(start: float, step: float, rows: int = 140, wiggle: float = 0.0015) -> pd.DataFrame:
    closes = [start + i * step for i in range(rows)]
    data = []
    for i, c in enumerate(closes):
        noise = 1.0 + (((i % 3) - 1) * wiggle)
        data.append(
            {
                "open": c * 0.9990 * noise,
                "high": c * 1.0020 * noise,
                "low": c * 0.9980 * noise,
                "close": c * noise,
                "volume": 1000.0 + i,
            }
        )
    return pd.DataFrame(data)


def test_context_engine_detects_bull():
    settings = AppSettings()
    df = _make_df(start=100.0, step=0.8)
    context = build_context_from_ohlcv(settings, df, "15m")

    assert context.regime == "bull"
    assert context.bias == "long"
    assert 0.0 <= context.confidence <= 1.0


def test_context_engine_detects_bear():
    settings = AppSettings()
    df = _make_df(start=200.0, step=-0.8)
    context = build_context_from_ohlcv(settings, df, "15m")

    assert context.regime == "bear"
    assert context.bias == "short"
    assert 0.0 <= context.confidence <= 1.0


def test_context_engine_detects_sideways():
    settings = AppSettings()
    closes = [100.0 + ((i % 4) - 1.5) * 0.08 for i in range(140)]
    rows = []
    for i, c in enumerate(closes):
        rows.append(
            {
                "open": c * 0.9995,
                "high": c * 1.0010,
                "low": c * 0.9990,
                "close": c,
                "volume": 1000.0 + i,
            }
        )
    df = pd.DataFrame(rows)
    context = build_context_from_ohlcv(settings, df, "15m")

    assert context.regime == "sideways"
    assert context.bias == "neutral"


def test_build_multi_timeframe_context_bull_stack():
    settings = AppSettings()
    df_1d = _make_df(start=100.0, step=1.6, rows=160)
    df_4h = _make_df(start=200.0, step=0.9, rows=180)
    df_15m = _make_df(start=300.0, step=0.25, rows=220)

    mtf = build_multi_timeframe_context(settings, df_1d, df_4h, df_15m)

    assert mtf.composite_regime == "bull"
    assert mtf.composite_bias == "long"
    assert mtf.alignment_score >= 0.70


def test_build_multi_timeframe_context_mixed_conflict():
    settings = AppSettings()
    df_1d = _make_df(start=100.0, step=1.3, rows=160)
    df_4h = _make_df(start=300.0, step=-1.1, rows=180)
    df_15m = _make_df(start=200.0, step=0.15, rows=220)

    mtf = build_multi_timeframe_context(settings, df_1d, df_4h, df_15m)

    assert mtf.composite_regime == "mixed"
    assert mtf.composite_bias == "neutral"
    assert mtf.alignment_score < 0.50
