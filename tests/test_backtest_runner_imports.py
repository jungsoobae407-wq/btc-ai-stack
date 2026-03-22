from src.nautilus.backtest_runner import build_backtest_engine
from src.nautilus.backtest_runner import run_backtest_smoke


def test_backtest_runner_imports():
    assert build_backtest_engine is not None
    assert run_backtest_smoke is not None