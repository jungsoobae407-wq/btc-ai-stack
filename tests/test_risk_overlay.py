from src.agents.observation_agent import ObservationAgent
from src.agents.strategy_router import StrategyRouter
from src.nautilus.risk_overlay import RiskOverlay
from src.schemas.ai_signal import MarketContext, MultiTimeframeContext


def _mtf(
    higher_regime: str,
    higher_bias: str,
    middle_regime: str,
    middle_bias: str,
    execution_regime: str,
    execution_bias: str,
    composite_regime: str,
    composite_bias: str,
    alignment_score: float,
    execution_volatility: str = "normal",
    veto_factors: list[str] | None = None,
) -> MultiTimeframeContext:
    veto_factors = veto_factors or []
    return MultiTimeframeContext(
        exchange="binance",
        symbol="BTCUSDT",
        higher_tf=MarketContext(
            exchange="binance",
            symbol="BTCUSDT",
            timeframe="1d",
            regime=higher_regime,
            bias=higher_bias,
            volatility_state="normal",
            confidence=0.80,
            veto_factors=[],
        ),
        middle_tf=MarketContext(
            exchange="binance",
            symbol="BTCUSDT",
            timeframe="4h",
            regime=middle_regime,
            bias=middle_bias,
            volatility_state="normal",
            confidence=0.78,
            veto_factors=[],
        ),
        execution_tf=MarketContext(
            exchange="binance",
            symbol="BTCUSDT",
            timeframe="15m",
            regime=execution_regime,
            bias=execution_bias,
            volatility_state=execution_volatility,
            confidence=0.76,
            veto_factors=[],
        ),
        composite_regime=composite_regime,
        composite_bias=composite_bias,
        alignment_score=alignment_score,
        veto_factors=veto_factors,
    )


def test_overlay_blocks_low_alignment():
    context = _mtf(
        higher_regime="bull",
        higher_bias="long",
        middle_regime="sideways",
        middle_bias="neutral",
        execution_regime="bull",
        execution_bias="long",
        composite_regime="bull",
        composite_bias="long",
        alignment_score=0.40,
    )
    observation = ObservationAgent().run(context)
    decision = StrategyRouter().route(observation)
    plan = RiskOverlay().evaluate(context, observation, decision)

    assert plan.approved is False
    assert "low_top_down_alignment" in plan.block_reasons


def test_overlay_allows_bull_long():
    context = _mtf(
        higher_regime="bull",
        higher_bias="long",
        middle_regime="bull",
        middle_bias="long",
        execution_regime="bull",
        execution_bias="long",
        composite_regime="bull",
        composite_bias="long",
        alignment_score=0.92,
    )
    observation = ObservationAgent().run(context)
    decision = StrategyRouter().route(observation)
    plan = RiskOverlay().evaluate(context, observation, decision)

    assert decision.approved is True
    assert plan.approved is True
    assert plan.final_strategy == "trend_follow_long"
    assert 0.0 < plan.risk_fraction <= 0.02


def test_overlay_blocks_extreme_volatility():
    context = _mtf(
        higher_regime="bull",
        higher_bias="long",
        middle_regime="bull",
        middle_bias="long",
        execution_regime="bull",
        execution_bias="long",
        composite_regime="bull",
        composite_bias="long",
        alignment_score=0.92,
        execution_volatility="extreme",
    )
    observation = ObservationAgent().run(context)
    decision = StrategyRouter().route(observation)
    plan = RiskOverlay().evaluate(context, observation, decision)

    assert decision.approved is True
    assert plan.approved is False
    assert "extreme_volatility" in plan.block_reasons


def test_overlay_reduces_risk_in_high_volatility():
    normal_context = _mtf(
        higher_regime="bull",
        higher_bias="long",
        middle_regime="bull",
        middle_bias="long",
        execution_regime="bull",
        execution_bias="long",
        composite_regime="bull",
        composite_bias="long",
        alignment_score=0.92,
        execution_volatility="normal",
    )
    high_context = _mtf(
        higher_regime="bull",
        higher_bias="long",
        middle_regime="bull",
        middle_bias="long",
        execution_regime="bull",
        execution_bias="long",
        composite_regime="bull",
        composite_bias="long",
        alignment_score=0.92,
        execution_volatility="high",
    )

    observation_normal = ObservationAgent().run(normal_context)
    decision_normal = StrategyRouter().route(observation_normal)
    plan_normal = RiskOverlay().evaluate(normal_context, observation_normal, decision_normal)

    observation_high = ObservationAgent().run(high_context)
    decision_high = StrategyRouter().route(observation_high)
    plan_high = RiskOverlay().evaluate(high_context, observation_high, decision_high)

    assert plan_normal.approved is True
    assert plan_high.approved is True
    assert plan_high.risk_fraction < plan_normal.risk_fraction
