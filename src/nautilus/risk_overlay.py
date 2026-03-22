from src.config.settings import AppSettings
from src.schemas.ai_signal import ExecutionPlan, MultiTimeframeContext, ObservationReport, StrategyDecision


class RiskOverlay:
    def __init__(self, settings: AppSettings | None = None) -> None:
        self.settings = settings or AppSettings()

    @staticmethod
    def _selected_direction(decision: StrategyDecision) -> str:
        for candidate in decision.candidates:
            if candidate.name == decision.selected_strategy:
                return candidate.direction
        return "flat"

    def evaluate(
        self,
        context: MultiTimeframeContext,
        observation: ObservationReport,
        decision: StrategyDecision,
    ) -> ExecutionPlan:
        block_reasons: list[str] = []
        selected_direction = self._selected_direction(decision)

        if not decision.approved:
            block_reasons.append("strategy_not_approved")

        if self.settings.block_unknown_regime and context.execution_tf.regime == "unknown":
            block_reasons.append("unknown_execution_regime")

        if self.settings.block_extreme_volatility and (
            context.execution_tf.volatility_state == "extreme"
            or context.middle_tf.volatility_state == "extreme"
        ):
            block_reasons.append("extreme_volatility")

        if context.alignment_score < self.settings.min_top_down_alignment and selected_direction != "flat":
            block_reasons.append("low_top_down_alignment")

        if observation.risk_flags:
            block_reasons.append("risk_flags_present")

        if context.composite_bias == "long" and selected_direction == "short":
            block_reasons.append("top_down_direction_mismatch")

        if context.composite_bias == "short" and selected_direction == "long":
            block_reasons.append("top_down_direction_mismatch")

        if block_reasons:
            return ExecutionPlan(
                approved=False,
                final_strategy="wait",
                risk_fraction=0.0,
                block_reasons=list(dict.fromkeys(block_reasons)),
                notes="Execution blocked by risk overlay.",
            )

        risk_fraction = self.settings.base_risk_fraction * (0.5 + observation.confidence)
        risk_fraction *= max(0.35, context.alignment_score)

        if context.execution_tf.volatility_state == "high":
            risk_fraction *= self.settings.high_volatility_risk_multiplier

        if context.composite_regime == "sideways":
            risk_fraction *= self.settings.sideways_risk_multiplier

        risk_fraction = max(0.0, min(self.settings.max_risk_fraction, risk_fraction))

        return ExecutionPlan(
            approved=True,
            final_strategy=decision.selected_strategy,
            risk_fraction=risk_fraction,
            block_reasons=[],
            notes="Execution allowed by risk overlay.",
        )
