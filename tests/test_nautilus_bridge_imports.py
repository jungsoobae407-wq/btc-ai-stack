from src.nautilus.base_ai_strategy import BaseAIStrategy
from src.nautilus.base_ai_strategy import BaseAIStrategyConfig
from src.nautilus.decision_service import DecisionService


def test_nautilus_bridge_imports():
    assert BaseAIStrategy is not None
    assert BaseAIStrategyConfig is not None
    assert DecisionService is not None