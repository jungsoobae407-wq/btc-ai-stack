from __future__ import annotations

from decimal import Decimal

from nautilus_trader.backtest.config import BacktestEngineConfig
from nautilus_trader.backtest.engine import BacktestEngine
from nautilus_trader.backtest.models import FillModel
from nautilus_trader.config import LoggingConfig
from nautilus_trader.config import RiskEngineConfig
from nautilus_trader.model import BarType
from nautilus_trader.model import Money
from nautilus_trader.model import Venue
from nautilus_trader.model.currencies import JPY
from nautilus_trader.model.currencies import USD
from nautilus_trader.model.enums import AccountType
from nautilus_trader.model.enums import OmsType
from nautilus_trader.persistence.wranglers import QuoteTickDataWrangler
from nautilus_trader.test_kit.providers import TestDataProvider
from nautilus_trader.test_kit.providers import TestInstrumentProvider

from src.nautilus.base_ai_strategy import BaseAIStrategy
from src.nautilus.base_ai_strategy import BaseAIStrategyConfig


def build_backtest_engine() -> BacktestEngine:
    config = BacktestEngineConfig(
        trader_id="BACKTESTER-001",
        logging=LoggingConfig(log_level="INFO"),
        risk_engine=RiskEngineConfig(
            bypass=True,
        ),
    )
    return BacktestEngine(config=config)


def run_backtest_smoke() -> None:
    engine = build_backtest_engine()

    sim = Venue("SIM")
    fill_model = FillModel(
        prob_fill_on_limit=0.2,
        prob_slippage=0.5,
        random_seed=42,
    )

    engine.add_venue(
        venue=sim,
        oms_type=OmsType.HEDGING,
        account_type=AccountType.MARGIN,
        base_currency=None,
        starting_balances=[
            Money(1_000_000, USD),
            Money(10_000_000, JPY),
        ],
        fill_model=fill_model,
    )

    provider = TestDataProvider()
    instrument = TestInstrumentProvider.default_fx_ccy("USD/JPY", sim)
    engine.add_instrument(instrument)

    wrangler = QuoteTickDataWrangler(instrument=instrument)
    ticks = wrangler.process_bar_data(
        bid_data=provider.read_csv_bars("fxcm/usdjpy-m1-bid-2013.csv"),
        ask_data=provider.read_csv_bars("fxcm/usdjpy-m1-ask-2013.csv"),
    )
    engine.add_data(ticks)

    bar_type = BarType.from_str("USD/JPY.SIM-5-MINUTE-BID-INTERNAL")

    strategy_config = BaseAIStrategyConfig(
        instrument_id=instrument.id,
        bar_type=bar_type,
        order_id_tag="SMOKE",
        trade_size=Decimal("100000"),
        dry_run_only=True,
        log_every_n_bars=500,
        decision_every_n_bars=500,
        warmup_bars=320,
        enable_decision_pipeline=True,
        journal_output_dir="logs",
    )
    strategy = BaseAIStrategy(config=strategy_config)
    engine.add_strategy(strategy)

    print("backtest_smoke_start")
    engine.run()
    print("backtest_smoke_done")

    try:
        account_report = engine.trader.generate_account_report(sim)
        print("account_report_generated", type(account_report).__name__)
    except Exception as exc:
        print(f"account_report_failed: {exc}")

    try:
        fills_report = engine.trader.generate_order_fills_report()
        print("fills_report_generated", type(fills_report).__name__)
    except Exception as exc:
        print(f"fills_report_failed: {exc}")

    try:
        positions_report = engine.trader.generate_positions_report()
        print("positions_report_generated", type(positions_report).__name__)
    except Exception as exc:
        print(f"positions_report_failed: {exc}")

    try:
        engine.dispose()
    except Exception:
        pass


if __name__ == "__main__":
    run_backtest_smoke()