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


def test_decision_service_bull_long_snapshot():
    service = DecisionService()
    snapshot = service.evaluate(_make_mtf())

    assert snapshot.mtf_context.composite_regime == "bull"
    assert snapshot.decision.selected_strategy == "trend_follow_long"
    assert snapshot.execution_plan.approved is True
    assert snapshot.execution_plan.risk_fraction > 0.0