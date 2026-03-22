from src.nautilus.action_plan_builder import ActionPlanBuilder
from src.nautilus.decision_service import DecisionService
from src.schemas.ai_signal import MarketContext, MultiTimeframeContext


def _make_flat_sideways_mtf() -> MultiTimeframeContext:
    return MultiTimeframeContext(
        exchange="binance",
        symbol="BTCUSDT",
        higher_tf=MarketContext(
            exchange="binance",
            symbol="BTCUSDT",
            timeframe="4h",
            regime="sideways",
            bias="neutral",
            volatility_state="normal",
            confidence=0.70,
            veto_factors=[],
            last_close=93.0,
            atr_pct=0.003,
        ),
        middle_tf=MarketContext(
            exchange="binance",
            symbol="BTCUSDT",
            timeframe="1h",
            regime="sideways",
            bias="neutral",
            volatility_state="normal",
            confidence=0.68,
            veto_factors=[],
            last_close=93.0,
            atr_pct=0.003,
        ),
        execution_tf=MarketContext(
            exchange="binance",
            symbol="BTCUSDT",
            timeframe="15m",
            regime="sideways",
            bias="neutral",
            volatility_state="normal",
            confidence=0.72,
            veto_factors=[],
            last_close=93.0,
            atr_pct=0.003,
        ),
        composite_regime="sideways",
        composite_bias="neutral",
        alignment_score=0.78,
        veto_factors=[],
    )


def test_mean_reversion_never_returns_none_when_execution_approved():
    service = DecisionService()
    snapshot = service.evaluate(_make_flat_sideways_mtf())

    assert snapshot.execution_plan.approved is True

    builder = ActionPlanBuilder()
    plan = builder.build(snapshot=snapshot, entry_price=92.837)

    assert plan.approved is True
    assert plan.side in {"long", "short"}
    assert plan.reason.startswith("actionable_trade_plan_ready::")