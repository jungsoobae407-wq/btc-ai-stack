from src.strategies.base import BaseStrategyModel
from src.strategies.bounce_short import BounceShortStrategy
from src.strategies.pullback_long import PullbackLongStrategy
from src.strategies.range_reversion import RangeReversionStrategy
from src.strategies.trend_follow_long import TrendFollowLongStrategy
from src.strategies.trend_follow_short import TrendFollowShortStrategy
from src.strategies.wait_strategy import WaitStrategy


def get_registered_strategies() -> list[BaseStrategyModel]:
    return [
        TrendFollowLongStrategy(),
        PullbackLongStrategy(),
        TrendFollowShortStrategy(),
        BounceShortStrategy(),
        RangeReversionStrategy(),
        WaitStrategy(),
    ]
