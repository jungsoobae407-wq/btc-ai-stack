from __future__ import annotations

from decimal import Decimal

from nautilus_trader.model import BarType
from nautilus_trader.model import InstrumentId
from nautilus_trader.model.data import Bar
from nautilus_trader.trading.strategy import Strategy
from nautilus_trader.trading.strategy import StrategyConfig

from src.config.settings import AppSettings
from src.nautilus.action_plan_builder import ActionPlanBuilder
from src.nautilus.bar_mtf_adapter import BarMTFContextAdapter
from src.nautilus.decision_journal import DecisionJournal
from src.nautilus.decision_service import DecisionService, DecisionSnapshot
from src.nautilus.shadow_position_manager import ShadowPositionManager
from src.nautilus.shadow_trade_journal import ShadowTradeJournal


class BaseAIStrategyConfig(StrategyConfig, kw_only=True):
    instrument_id: InstrumentId
    bar_type: BarType
    order_id_tag: str = "001"
    trade_size: Decimal = Decimal("0.001")
    dry_run_only: bool = True
    log_every_n_bars: int = 1
    decision_every_n_bars: int = 100
    warmup_bars: int = 320
    enable_decision_pipeline: bool = True
    journal_output_dir: str = "logs"


class BaseAIStrategy(Strategy):
    def __init__(self, config: BaseAIStrategyConfig) -> None:
        super().__init__(config=config)
        self.settings = AppSettings()
        self._bar_count = 0
        self._last_bar: Bar | None = None
        self.instrument = None

        self.decision_service = DecisionService(self.settings)
        self.action_plan_builder = ActionPlanBuilder(self.settings)
        self.bar_adapter = BarMTFContextAdapter(self.settings, max_bars=25000)
        self.journal = DecisionJournal(output_dir=self.config.journal_output_dir)
        self.shadow_manager = ShadowPositionManager()
        self.shadow_trade_journal = ShadowTradeJournal(output_dir=self.config.journal_output_dir)
        self._last_snapshot: DecisionSnapshot | None = None

    def on_start(self) -> None:
        self.instrument = self.cache.instrument(self.config.instrument_id)

        if self.instrument is None:
            self.log.error(f"Instrument not found in cache: {self.config.instrument_id}")
            self.stop()
            return

        self.subscribe_bars(self.config.bar_type)
        self.log.info(
            f"BaseAIStrategy started | instrument_id={self.config.instrument_id} "
            f"bar_type={self.config.bar_type} dry_run_only={self.config.dry_run_only} "
            f"enable_decision_pipeline={self.config.enable_decision_pipeline}"
        )

    def _handle_shadow_exit(self, bar: Bar) -> None:
        trade = self.shadow_manager.on_bar(
            high_price=float(bar.high),
            low_price=float(bar.low),
            close_price=float(bar.close),
            ts_event=int(bar.ts_event),
            bar_count=self._bar_count,
        )
        if trade is None:
            return

        self.shadow_trade_journal.write_trade(trade)
        self.log.info(
            "shadow_trade_closed | "
            f"side={trade.side} strategy={trade.strategy_name} "
            f"entry={trade.entry_price:.5f} exit={trade.exit_price:.5f} "
            f"reason={trade.exit_reason} pnl_pct={trade.pnl_pct:.5f} "
            f"holding_bars={trade.holding_bars}"
        )

    def on_bar(self, bar: Bar) -> None:
        self._bar_count += 1
        self._last_bar = bar
        self.bar_adapter.append_bar(bar)

        # First manage any already-open shadow trade
        self._handle_shadow_exit(bar)

        if self._bar_count % self.config.log_every_n_bars == 0:
            mtm = self.shadow_manager.mark_to_market(float(bar.close))
            if mtm is None:
                self.log.info(
                    f"bar_received | count={self._bar_count} "
                    f"ts_event={bar.ts_event} close={bar.close}"
                )
            else:
                self.log.info(
                    f"bar_received | count={self._bar_count} "
                    f"ts_event={bar.ts_event} close={bar.close} "
                    f"shadow_mtm_pct={mtm:.5f}"
                )

        self.handle_strategy_bar(bar)

    def handle_strategy_bar(self, bar: Bar) -> None:
        if not self.config.enable_decision_pipeline:
            if self.config.dry_run_only:
                self.log.info("dry_run_bridge_ready | decision pipeline disabled")
            return

        required_bars = max(self.config.warmup_bars, self.bar_adapter.required_base_bars())
        if len(self.bar_adapter) < required_bars:
            if self._bar_count % self.config.decision_every_n_bars == 0:
                self.log.info(
                    f"decision_pipeline_warmup | bars={len(self.bar_adapter)} "
                    f"required={required_bars}"
                )
            return

        if self._bar_count % self.config.decision_every_n_bars != 0:
            return

        try:
            mtf_context = self.bar_adapter.build_context()
            snapshot = self.decision_service.evaluate(mtf_context)
            self._last_snapshot = snapshot

            action_plan = self.action_plan_builder.build(
                snapshot=snapshot,
                entry_price=float(bar.close),
            )

            self.journal.write(
                snapshot=snapshot,
                bar_count=self._bar_count,
                ts_event=bar.ts_event,
                action_plan=action_plan,
            )

            self.log.info(
                "decision_snapshot | "
                f"stack={snapshot.mtf_context.higher_tf.timeframe}/"
                f"{snapshot.mtf_context.middle_tf.timeframe}/"
                f"{snapshot.mtf_context.execution_tf.timeframe} "
                f"regime={snapshot.mtf_context.composite_regime} "
                f"bias={snapshot.mtf_context.composite_bias} "
                f"alignment={snapshot.mtf_context.alignment_score:.2f} "
                f"selected={snapshot.decision.selected_strategy} "
                f"decision_approved={snapshot.decision.approved} "
                f"execution_approved={snapshot.execution_plan.approved} "
                f"final_strategy={snapshot.execution_plan.final_strategy} "
                f"risk_fraction={snapshot.execution_plan.risk_fraction:.4f}"
            )

            if snapshot.execution_plan.block_reasons:
                self.log.info(
                    "decision_blocks | "
                    + ",".join(snapshot.execution_plan.block_reasons)
                )

            self.log.info(
                "action_plan | "
                f"approved={action_plan.approved} "
                f"side={action_plan.side} "
                f"entry={action_plan.entry_price:.5f} "
                f"stop={action_plan.stop_price:.5f} "
                f"tp={action_plan.take_profit_price:.5f} "
                f"rr={action_plan.reward_to_risk:.2f} "
                f"reason={action_plan.reason}"
            )

            if action_plan.approved and not self.shadow_manager.has_open_position():
                self.shadow_manager.open_position(
                    side=action_plan.side,
                    entry_price=action_plan.entry_price,
                    stop_price=action_plan.stop_price,
                    take_profit_price=action_plan.take_profit_price,
                    risk_fraction=action_plan.risk_fraction,
                    strategy_name=snapshot.execution_plan.final_strategy,
                    opened_at_ts=int(bar.ts_event),
                    opened_bar_count=self._bar_count,
                )
                self.log.info(
                    "shadow_trade_opened | "
                    f"side={action_plan.side} "
                    f"strategy={snapshot.execution_plan.final_strategy} "
                    f"entry={action_plan.entry_price:.5f} "
                    f"stop={action_plan.stop_price:.5f} "
                    f"tp={action_plan.take_profit_price:.5f}"
                )
            elif action_plan.approved and self.shadow_manager.has_open_position():
                self.log.info("shadow_trade_skipped | reason=position_already_open")

            if self.config.dry_run_only:
                self.log.info(
                    "dry_run_execution_plan | "
                    f"strategy={snapshot.execution_plan.final_strategy} "
                    f"approved={snapshot.execution_plan.approved} "
                    f"risk_fraction={snapshot.execution_plan.risk_fraction:.4f}"
                )
                return

            self.log.warning("live_order_path_not_enabled_yet")

        except Exception as exc:
            self.log.error(f"decision_pipeline_failed | error={exc}")

    def on_stop(self) -> None:
        self.log.info(f"BaseAIStrategy stopped | processed_bars={self._bar_count}")