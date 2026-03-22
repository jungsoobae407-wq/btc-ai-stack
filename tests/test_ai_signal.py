from src.config.settings import AppSettings
from src.core.context_engine import build_context
from src.schemas.ai_signal import StrategyCandidate, StrategyDecision


def test_build_context_defaults():
    settings = AppSettings()
    context = build_context(settings)

    assert context.exchange == "binance"
    assert context.symbol == "BTCUSDT"
    assert context.timeframe == "15m"
    assert 0.0 <= context.confidence <= 1.0


def test_strategy_decision_schema():
    candidate = StrategyCandidate(
        name="trend_follow_long",
        direction="long",
        fitness_score=0.72,
        reason="mock candidate",
    )
    decision = StrategyDecision(
        approved=True,
        selected_strategy="trend_follow_long",
        candidates=[candidate],
    )

    assert decision.approved is True
    assert decision.candidates[0].name == "trend_follow_long"
