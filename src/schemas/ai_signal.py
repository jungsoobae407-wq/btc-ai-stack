from typing import Literal, List
from pydantic import BaseModel, Field


class MarketContext(BaseModel):
    exchange: str
    symbol: str
    timeframe: str
    regime: Literal["bull", "bear", "sideways", "unknown"] = "unknown"
    bias: Literal["long", "short", "neutral"] = "neutral"
    volatility_state: Literal["low", "normal", "high", "extreme"] = "normal"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    veto_factors: List[str] = Field(default_factory=list)
    last_close: float | None = None
    atr_pct: float | None = None


class MultiTimeframeContext(BaseModel):
    exchange: str
    symbol: str
    higher_tf: MarketContext
    middle_tf: MarketContext
    execution_tf: MarketContext
    composite_regime: Literal["bull", "bear", "sideways", "mixed", "unknown"] = "unknown"
    composite_bias: Literal["long", "short", "neutral"] = "neutral"
    alignment_score: float = Field(default=0.0, ge=0.0, le=1.0)
    veto_factors: List[str] = Field(default_factory=list)


class ObservationReport(BaseModel):
    summary: str
    regime: Literal["bull", "bear", "sideways", "mixed", "unknown"]
    bias: Literal["long", "short", "neutral"]
    confidence: float = Field(ge=0.0, le=1.0)
    risk_flags: List[str] = Field(default_factory=list)
    preferred_setups: List[str] = Field(default_factory=list)
    alignment_score: float = Field(default=0.0, ge=0.0, le=1.0)
    regime_stack: List[str] = Field(default_factory=list)


class StrategyCandidate(BaseModel):
    name: str
    direction: Literal["long", "short", "flat"]
    fitness_score: float = Field(ge=0.0, le=1.0)
    reason: str
    veto_factors: List[str] = Field(default_factory=list)


class StrategyDecision(BaseModel):
    approved: bool
    selected_strategy: str
    candidates: List[StrategyCandidate] = Field(default_factory=list)


class ExecutionPlan(BaseModel):
    approved: bool
    final_strategy: str
    risk_fraction: float = Field(default=0.0, ge=0.0, le=1.0)
    block_reasons: List[str] = Field(default_factory=list)
    notes: str = ""
