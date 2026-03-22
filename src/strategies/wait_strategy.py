from src.schemas.ai_signal import ObservationReport
from src.strategies.base import BaseStrategyModel


class WaitStrategy(BaseStrategyModel):
    name = "wait"
    direction = "flat"

    def is_eligible(self, observation: ObservationReport) -> bool:
        return True

    def score(self, observation: ObservationReport) -> float:
        base = 0.55
        if observation.regime == "unknown":
            base += 0.25
        if observation.risk_flags:
            base += min(0.15, 0.05 * len(observation.risk_flags))
        if observation.confidence < 0.35:
            base += 0.10
        return min(1.0, base)

    def reason(self, observation: ObservationReport) -> str:
        return (
            "Defensive fallback. Used when no strong eligible setup exists "
            "or when uncertainty/risk is elevated."
        )
