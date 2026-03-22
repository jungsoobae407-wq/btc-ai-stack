from __future__ import annotations

from dataclasses import dataclass

from src.agents.observation_agent import ObservationAgent
from src.agents.strategy_router import StrategyRouter
from src.config.settings import AppSettings
from src.nautilus.risk_overlay import RiskOverlay
from src.schemas.ai_signal import ExecutionPlan, MultiTimeframeContext, ObservationReport, StrategyDecision


@dataclass(slots=True)
class DecisionSnapshot:
    mtf_context: MultiTimeframeContext
    observation: ObservationReport
    decision: StrategyDecision
    execution_plan: ExecutionPlan


class DecisionService:
    def __init__(self, settings: AppSettings | None = None) -> None:
        self.settings = settings or AppSettings()
        self.observation_agent = ObservationAgent()
        self.strategy_router = StrategyRouter(self.settings)
        self.risk_overlay = RiskOverlay(self.settings)

    def evaluate(self, mtf_context: MultiTimeframeContext) -> DecisionSnapshot:
        observation = self.observation_agent.run(mtf_context)
        decision = self.strategy_router.route(observation)
        execution_plan = self.risk_overlay.evaluate(mtf_context, observation, decision)

        return DecisionSnapshot(
            mtf_context=mtf_context,
            observation=observation,
            decision=decision,
            execution_plan=execution_plan,
        )