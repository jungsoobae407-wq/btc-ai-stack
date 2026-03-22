from src.schemas.ai_signal import ObservationReport
from src.strategies.base import BaseStrategyModel


class RangeReversionStrategy(BaseStrategyModel):
    name = "range_reversion"
    direction = "flat"

    def is_eligible(self, observation: ObservationReport) -> bool:
        return observation.regime == "sideways"

    def score(self, observation: ObservationReport) -> float:
        risk_penalty = 0.07 * len(observation.risk_flags)
        setup_bonus = 0.05 if "range_reversion" in observation.preferred_setups else 0.0
        return 0.38 + (observation.confidence * 0.45) + setup_bonus - risk_penalty

    def reason(self, observation: ObservationReport) -> str:
        return (
            "Sideways regime favors mean reversion. "
            f"confidence={observation.confidence:.2f}"
        )
