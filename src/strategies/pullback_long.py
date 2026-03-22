from src.schemas.ai_signal import ObservationReport
from src.strategies.base import BaseStrategyModel


class PullbackLongStrategy(BaseStrategyModel):
    name = "pullback_long"
    direction = "long"

    def is_eligible(self, observation: ObservationReport) -> bool:
        return observation.regime == "bull" and observation.bias == "long"

    def score(self, observation: ObservationReport) -> float:
        risk_penalty = 0.06 * len(observation.risk_flags)
        setup_bonus = 0.04 if "pullback_long" in observation.preferred_setups else 0.0
        return 0.34 + (observation.confidence * 0.42) + setup_bonus - risk_penalty

    def reason(self, observation: ObservationReport) -> str:
        return (
            "Bull regime continuation candidate via pullback. "
            f"confidence={observation.confidence:.2f}"
        )
