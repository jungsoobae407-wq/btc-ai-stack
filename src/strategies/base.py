from __future__ import annotations

from abc import ABC, abstractmethod

from src.schemas.ai_signal import ObservationReport, StrategyCandidate


class BaseStrategyModel(ABC):
    name: str
    direction: str

    @abstractmethod
    def is_eligible(self, observation: ObservationReport) -> bool:
        raise NotImplementedError

    @abstractmethod
    def score(self, observation: ObservationReport) -> float:
        raise NotImplementedError

    @abstractmethod
    def reason(self, observation: ObservationReport) -> str:
        raise NotImplementedError

    def build_candidate(self, observation: ObservationReport) -> StrategyCandidate:
        return StrategyCandidate(
            name=self.name,
            direction=self.direction,  # type: ignore[arg-type]
            fitness_score=max(0.0, min(1.0, self.score(observation))),
            reason=self.reason(observation),
            veto_factors=list(observation.risk_flags),
        )
