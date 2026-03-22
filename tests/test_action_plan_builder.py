from __future__ import annotations

from dataclasses import dataclass

from src.config.settings import AppSettings
from src.nautilus.decision_service import DecisionSnapshot


@dataclass(slots=True)
class ActionPlan:
    approved: bool
    side: str
    entry_price: float
    stop_price: float
    take_profit_price: float
    reward_to_risk: float
    risk_fraction: float
    reason: str


class ActionPlanBuilder:
    LONG_STRATEGIES = {"trend_follow_long", "pullback_long"}
    SHORT_STRATEGIES = {"trend_follow_short", "bounce_short"}
    MEAN_REVERSION_STRATEGIES = {"range_reversion", "liquidity_sweep_reversal"}

    def __init__(self, settings: AppSettings | None = None) -> None:
        self.settings = settings or AppSettings()

    def _safe_close(self, value: float | None, fallback: float) -> float:
        if value is None or value <= 0:
            return fallback
        return float(value)

    def _infer_mean_reversion_side(
        self,
        snapshot: DecisionSnapshot,
        entry_price: float,
    ) -> tuple[str, str]:
        higher = snapshot.mtf_context.higher_tf
        middle = snapshot.mtf_context.middle_tf
        execution = snapshot.mtf_context.execution_tf

        execution_close = self._safe_close(execution.last_close, entry_price)
        middle_close = self._safe_close(middle.last_close, execution_close)
        higher_close = self._safe_close(higher.last_close, middle_close)

        anchor = (higher_close + middle_close + execution_close) / 3.0

        atr_pct = execution.atr_pct if execution.atr_pct and execution.atr_pct > 0 else 0.003
        atr_pct = max(atr_pct, 0.0025)

        outer_band_pct = max(atr_pct * 1.25, 0.0035)
        inner_band_pct = max(atr_pct * 0.35, 0.0015)

        lower_outer = anchor * (1.0 - outer_band_pct)
        upper_outer = anchor * (1.0 + outer_band_pct)
        lower_inner = anchor * (1.0 - inner_band_pct)
        upper_inner = anchor * (1.0 + inner_band_pct)

        # 1) 극단 위치면 바로 결정
        if entry_price <= lower_outer:
            return "long", "mean_reversion_lower_outer_band"
        if entry_price >= upper_outer:
            return "short", "mean_reversion_upper_outer_band"

        # 2) execution / middle bias 사용
        if execution.bias == "long":
            return "long", "mean_reversion_execution_bias_long"
        if execution.bias == "short":
            return "short", "mean_reversion_execution_bias_short"

        if middle.bias == "long":
            return "long", "mean_reversion_middle_bias_long"
        if middle.bias == "short":
            return "short", "mean_reversion_middle_bias_short"

        # 3) anchor 대비 위치
        if entry_price <= lower_inner:
            return "long", "mean_reversion_below_anchor"
        if entry_price >= upper_inner:
            return "short", "mean_reversion_above_anchor"

        # 4) bull / bear vote 기반 fallback
        bullish_votes = 0
        bearish_votes = 0
        for ctx in (higher, middle, execution):
            if ctx.bias == "long" or ctx.regime == "bull":
                bullish_votes += 1
            if ctx.bias == "short" or ctx.regime == "bear":
                bearish_votes += 1

        if bullish_votes > bearish_votes:
            return "long", "mean_reversion_bullish_vote_fallback"
        if bearish_votes > bullish_votes:
            return "short", "mean_reversion_bearish_vote_fallback"

        # 5) 마지막 강제 fallback
        if entry_price < anchor:
            return "long", "mean_reversion_force_anchor_long"
        if entry_price > anchor:
            return "short", "mean_reversion_force_anchor_short"

        if entry_price <= middle_close:
            return "long", "mean_reversion_force_middle_long"
        return "short", "mean_reversion_force_middle_short"

    def _infer_side(self, snapshot: DecisionSnapshot, entry_price: float) -> tuple[str, str]:
        strategy = snapshot.execution_plan.final_strategy

        if strategy in self.LONG_STRATEGIES:
            return "long", "trend_strategy_long"

        if strategy in self.SHORT_STRATEGIES:
            return "short", "trend_strategy_short"

        if strategy in self.MEAN_REVERSION_STRATEGIES:
            return self._infer_mean_reversion_side(snapshot, entry_price)

        return "none", "unknown_strategy"

    def build(self, snapshot: DecisionSnapshot, entry_price: float) -> ActionPlan:
        if not snapshot.execution_plan.approved:
            return ActionPlan(
                approved=False,
                side="none",
                entry_price=entry_price,
                stop_price=0.0,
                take_profit_price=0.0,
                reward_to_risk=0.0,
                risk_fraction=0.0,
                reason="execution_plan_not_approved",
            )

        side, side_reason = self._infer_side(snapshot, entry_price)
        if side == "none":
            return ActionPlan(
                approved=False,
                side="none",
                entry_price=entry_price,
                stop_price=0.0,
                take_profit_price=0.0,
                reward_to_risk=0.0,
                risk_fraction=0.0,
                reason="unable_to_infer_trade_side",
            )

        strategy = snapshot.execution_plan.final_strategy
        execution_ctx = snapshot.mtf_context.execution_tf

        atr_pct = execution_ctx.atr_pct or 0.003
        atr_pct = max(atr_pct, 0.0025)

        if strategy in self.MEAN_REVERSION_STRATEGIES:
            stop_distance_pct = atr_pct * 0.90
            reward_to_risk = 1.5
        else:
            stop_distance_pct = atr_pct * 1.20
            reward_to_risk = 2.0

        stop_distance_pct = max(stop_distance_pct, 0.0025)

        if side == "long":
            stop_price = entry_price * (1.0 - stop_distance_pct)
            take_profit_price = entry_price + (entry_price - stop_price) * reward_to_risk
        else:
            stop_price = entry_price * (1.0 + stop_distance_pct)
            take_profit_price = entry_price - (stop_price - entry_price) * reward_to_risk

        return ActionPlan(
            approved=True,
            side=side,
            entry_price=entry_price,
            stop_price=stop_price,
            take_profit_price=take_profit_price,
            reward_to_risk=reward_to_risk,
            risk_fraction=snapshot.execution_plan.risk_fraction,
            reason=f"actionable_trade_plan_ready::{side_reason}",
        )