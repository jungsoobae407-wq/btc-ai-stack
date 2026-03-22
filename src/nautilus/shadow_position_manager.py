from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class ShadowPosition:
    side: str
    entry_price: float
    stop_price: float
    take_profit_price: float
    risk_fraction: float
    strategy_name: str
    opened_at_ts: int
    opened_bar_count: int


@dataclass(slots=True)
class ShadowTradeResult:
    side: str
    strategy_name: str
    entry_price: float
    exit_price: float
    stop_price: float
    take_profit_price: float
    risk_fraction: float
    opened_at_ts: int
    closed_at_ts: int
    opened_bar_count: int
    closed_bar_count: int
    exit_reason: str
    pnl_abs: float
    pnl_pct: float
    holding_bars: int


class ShadowPositionManager:
    """
    Simple single-position dry-run tracker.
    Conservative fill rule:
      - if both stop and take profit are touched in same bar,
        assume stop is hit first.
    """

    def __init__(self) -> None:
        self.position: ShadowPosition | None = None

    def has_open_position(self) -> bool:
        return self.position is not None

    def open_position(
        self,
        *,
        side: str,
        entry_price: float,
        stop_price: float,
        take_profit_price: float,
        risk_fraction: float,
        strategy_name: str,
        opened_at_ts: int,
        opened_bar_count: int,
    ) -> ShadowPosition:
        if self.position is not None:
            raise ValueError("Shadow position already open")

        if side not in {"long", "short"}:
            raise ValueError(f"Invalid side: {side}")

        self.position = ShadowPosition(
            side=side,
            entry_price=entry_price,
            stop_price=stop_price,
            take_profit_price=take_profit_price,
            risk_fraction=risk_fraction,
            strategy_name=strategy_name,
            opened_at_ts=int(opened_at_ts),
            opened_bar_count=int(opened_bar_count),
        )
        return self.position

    def on_bar(
        self,
        *,
        high_price: float,
        low_price: float,
        close_price: float,
        ts_event: int,
        bar_count: int,
    ) -> ShadowTradeResult | None:
        if self.position is None:
            return None

        pos = self.position

        if pos.side == "long":
            stop_hit = low_price <= pos.stop_price
            tp_hit = high_price >= pos.take_profit_price

            if stop_hit:
                exit_price = pos.stop_price
                exit_reason = "stop_loss"
            elif tp_hit:
                exit_price = pos.take_profit_price
                exit_reason = "take_profit"
            else:
                return None

        else:  # short
            stop_hit = high_price >= pos.stop_price
            tp_hit = low_price <= pos.take_profit_price

            if stop_hit:
                exit_price = pos.stop_price
                exit_reason = "stop_loss"
            elif tp_hit:
                exit_price = pos.take_profit_price
                exit_reason = "take_profit"
            else:
                return None

        if pos.side == "long":
            pnl_abs = exit_price - pos.entry_price
            pnl_pct = pnl_abs / pos.entry_price
        else:
            pnl_abs = pos.entry_price - exit_price
            pnl_pct = pnl_abs / pos.entry_price

        result = ShadowTradeResult(
            side=pos.side,
            strategy_name=pos.strategy_name,
            entry_price=pos.entry_price,
            exit_price=exit_price,
            stop_price=pos.stop_price,
            take_profit_price=pos.take_profit_price,
            risk_fraction=pos.risk_fraction,
            opened_at_ts=pos.opened_at_ts,
            closed_at_ts=int(ts_event),
            opened_bar_count=pos.opened_bar_count,
            closed_bar_count=int(bar_count),
            exit_reason=exit_reason,
            pnl_abs=pnl_abs,
            pnl_pct=pnl_pct,
            holding_bars=int(bar_count) - pos.opened_bar_count,
        )

        self.position = None
        return result

    def mark_to_market(self, close_price: float) -> float | None:
        if self.position is None:
            return None

        pos = self.position
        if pos.side == "long":
            return (close_price - pos.entry_price) / pos.entry_price
        return (pos.entry_price - close_price) / pos.entry_price