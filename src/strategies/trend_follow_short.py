from src.schemas.ai_signal import ObservationReport
from src.strategies.base import BaseStrategyModel


class TrendFollowShortStrategy(BaseStrategyModel):
    name = "trend_follow_short"
    direction = "short"

    def is_eligible(self, observation: ObservationReport) -> bool:
        return observation.regime == "bear" and observation.bias == "short"

    def score(self, observation: ObservationReport) -> float:
        risk_penalty = 0.08 * len(observation.risk_flags)
        setup_bonus = 0.05 if "trend_follow_short" in observation.preferred_setups else 0.0
        return 0.40 + (observation.confidence * 0.50) + setup_bonus - risk_penalty

    def reason(self, observation: ObservationReport) -> str:
        return (
            "Bear regime with short bias. "
            f"confidence={observation.confidence:.2f}, "
            f"risk_flags={len(observation.risk_flags)}"
        )
