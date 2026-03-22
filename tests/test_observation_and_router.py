from src.agents.observation_agent import ObservationAgent
from src.agents.strategy_router import StrategyRouter
from src.schemas.ai_signal import MarketContext, MultiTimeframeContext


def _mtf(
    higher_regime: str,
    higher_bias: str,
    higher_conf: float,
    middle_regime: str,
    middle_bias: str,
    middle_conf: float,
    execution_regime: str,
    execution_bias: str,
    execution_conf: float,
    composite_regime: str,
    composite_bias: str,
    alignment_score: float,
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
            confidence=higher_conf,
            veto_factors=[],
        ),
        middle_tf=MarketContext(
            exchange="binance",
            symbol="BTCUSDT",
            timeframe="4h",
            regime=middle_regime,
            bias=middle_bias,
            volatility_state="normal",
            confidence=middle_conf,
            veto_factors=[],
        ),
        execution_tf=MarketContext(
            exchange="binance",
            symbol="BTCUSDT",
            timeframe="15m",
            regime=execution_regime,
            bias=execution_bias,
            volatility_state="normal",
            confidence=execution_conf,
            veto_factors=[],
        ),
        composite_regime=composite_regime,
        composite_bias=composite_bias,
        alignment_score=alignment_score,
        veto_factors=veto_factors,
    )


def test_observation_agent_mixed_conflict_prefers_wait():
    context = _mtf(
        higher_regime="bull",
        higher_bias="long",
        higher_conf=0.75,
        middle_regime="bear",
        middle_bias="short",
        middle_conf=0.74,
        execution_regime="sideways",
        execution_bias="neutral",
        execution_conf=0.42,
        composite_regime="mixed",
        composite_bias="neutral",
        alignment_score=0.30,
        veto_factors=["top_down_conflict"],
    )
    obs = ObservationAgent().run(context)

    assert obs.bias == "neutral"
    assert "wait" in obs.preferred_setups
    assert "top_down_conflict" in obs.risk_flags


def test_strategy_router_wait_mode_when_mixed():
    context = _mtf(
        higher_regime="bull",
        higher_bias="long",
        higher_conf=0.75,
        middle_regime="bear",
        middle_bias="short",
        middle_conf=0.74,
        execution_regime="sideways",
        execution_bias="neutral",
        execution_conf=0.42,
        composite_regime="mixed",
        composite_bias="neutral",
        alignment_score=0.30,
        veto_factors=["top_down_conflict"],
    )
    obs = ObservationAgent().run(context)
    decision = StrategyRouter().route(obs)

    assert decision.selected_strategy == "wait"
    assert decision.approved is False


def test_strategy_router_bull_long():
    context = _mtf(
        higher_regime="bull",
        higher_bias="long",
        higher_conf=0.85,
        middle_regime="bull",
        middle_bias="long",
        middle_conf=0.82,
        execution_regime="bull",
        execution_bias="long",
        execution_conf=0.78,
        composite_regime="bull",
        composite_bias="long",
        alignment_score=0.92,
    )
    obs = ObservationAgent().run(context)
    decision = StrategyRouter().route(obs)

    assert decision.selected_strategy == "trend_follow_long"
    assert decision.approved is True
    assert len(decision.candidates) >= 2


def test_strategy_router_bull_long_with_risk_flags_blocks_approval():
    context = _mtf(
        higher_regime="bull",
        higher_bias="long",
        higher_conf=0.85,
        middle_regime="bull",
        middle_bias="long",
        middle_conf=0.82,
        execution_regime="bull",
        execution_bias="long",
        execution_conf=0.78,
        composite_regime="bull",
        composite_bias="long",
        alignment_score=0.92,
        veto_factors=["mtf_extreme_volatility"],
    )
    obs = ObservationAgent().run(context)
    decision = StrategyRouter().route(obs)

    assert decision.selected_strategy in {"trend_follow_long", "pullback_long", "wait"}
    assert decision.approved is False


def test_strategy_router_sideways_prefers_range_reversion():
    context = _mtf(
        higher_regime="sideways",
        higher_bias="neutral",
        higher_conf=0.64,
        middle_regime="sideways",
        middle_bias="neutral",
        middle_conf=0.68,
        execution_regime="sideways",
        execution_bias="neutral",
        execution_conf=0.72,
        composite_regime="sideways",
        composite_bias="neutral",
        alignment_score=0.76,
    )
    obs = ObservationAgent().run(context)
    decision = StrategyRouter().route(obs)

    assert decision.selected_strategy == "range_reversion"
