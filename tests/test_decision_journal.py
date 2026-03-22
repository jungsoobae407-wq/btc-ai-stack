from pathlib import Path

from src.nautilus.decision_journal import DecisionJournal
from src.nautilus.decision_service import DecisionService
from src.schemas.ai_signal import MarketContext, MultiTimeframeContext


def _make_mtf() -> MultiTimeframeContext:
    return MultiTimeframeContext(
        exchange="binance",
        symbol="BTCUSDT",
        higher_tf=MarketContext(
            exchange="binance",
            symbol="BTCUSDT",
            timeframe="1d",
            regime="bull",
            bias="long",
            volatility_state="normal",
            confidence=0.82,
            veto_factors=[],
        ),
        middle_tf=MarketContext(
            exchange="binance",
            symbol="BTCUSDT",
            timeframe="4h",
            regime="bull",
            bias="long",
            volatility_state="normal",
            confidence=0.78,
            veto_factors=[],
        ),
        execution_tf=MarketContext(
            exchange="binance",
            symbol="BTCUSDT",
            timeframe="15m",
            regime="bull",
            bias="long",
            volatility_state="normal",
            confidence=0.74,
            veto_factors=[],
        ),
        composite_regime="bull",
        composite_bias="long",
        alignment_score=0.90,
        veto_factors=[],
    )


def test_decision_journal_writes_files(tmp_path: Path):
    service = DecisionService()
    snapshot = service.evaluate(_make_mtf())

    journal = DecisionJournal(output_dir=str(tmp_path))
    journal.write(snapshot=snapshot, bar_count=123, ts_event=999999999)

    csv_path = tmp_path / "decision_journal.csv"
    jsonl_path = tmp_path / "decision_journal.jsonl"

    assert csv_path.exists()
    assert jsonl_path.exists()
    assert csv_path.read_text(encoding="utf-8").strip() != ""
    assert jsonl_path.read_text(encoding="utf-8").strip() != ""