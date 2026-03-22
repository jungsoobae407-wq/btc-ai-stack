from dataclasses import dataclass

from src.nautilus.bar_mtf_adapter import BarMTFContextAdapter


@dataclass
class FakeBar:
    ts_event: int
    open: float
    high: float
    low: float
    close: float
    volume: float


def _append_bars(adapter: BarMTFContextAdapter, count: int, step: float = 0.03) -> None:
    base_ts = 1_700_000_000_000_000_000
    base_price = 100.0

    for i in range(count):
        close = base_price + (i * step)
        bar = FakeBar(
            ts_event=base_ts + (i * 300 * 1_000_000_000),  # 5 minutes in ns
            open=close * 0.999,
            high=close * 1.001,
            low=close * 0.998,
            close=close,
            volume=1000.0 + i,
        )
        adapter.append_bar(bar)


def test_bar_adapter_ready_after_true_mtf_minimum():
    adapter = BarMTFContextAdapter()
    _append_bars(adapter, 800)

    assert adapter.ready() is True

    mtf = adapter.build_context()
    assert mtf.exchange == "binance"
    assert mtf.symbol == "BTCUSDT"
    assert mtf.higher_tf.timeframe == "1h"
    assert mtf.middle_tf.timeframe == "15m"
    assert mtf.execution_tf.timeframe == "5m"
    assert 0.0 <= mtf.alignment_score <= 1.0


def test_bar_adapter_uses_4h_1h_15m_profile_when_enough_bars():
    adapter = BarMTFContextAdapter()
    _append_bars(adapter, 3000)

    mtf = adapter.build_context()
    assert mtf.higher_tf.timeframe == "4h"
    assert mtf.middle_tf.timeframe == "1h"
    assert mtf.execution_tf.timeframe == "15m"