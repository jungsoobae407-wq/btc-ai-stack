from src.config.settings import AppSettings
from src.schemas.ai_signal import ObservationReport, StrategyDecision
from src.strategies.registry import get_registered_strategies


class StrategyRouter:
    def __init__(self, settings: AppSettings | None = None) -> None:
        self.settings = settings or AppSettings()
        self.strategies = get_registered_strategies()

    def route(self, observation: ObservationReport) -> StrategyDecision:
        candidates = []

        for strategy in self.strategies:
            if strategy.is_eligible(observation):
                candidates.append(strategy.build_candidate(observation))

        if not candidates:
            return StrategyDecision(
                approved=False,
                selected_strategy="wait",
                candidates=[],
            )

        candidates = sorted(candidates, key=lambda x: x.fitness_score, reverse=True)
        best = candidates[0]

        approved = (
            best.name != "wait"
            and best.fitness_score >= self.settings.strategy_min_approval_score
            and len(best.veto_factors) == 0
        )

        return StrategyDecision(
            approved=approved,
            selected_strategy=best.name,
            candidates=candidates,
        )
