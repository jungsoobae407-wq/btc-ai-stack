from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


class ShadowTradeJournal:
    def __init__(self, output_dir: str = "logs") -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.csv_path = self.output_dir / "shadow_trade_journal.csv"
        self.jsonl_path = self.output_dir / "shadow_trade_journal.jsonl"

        self._csv_initialized = self.csv_path.exists() and self.csv_path.stat().st_size > 0

    def _row_from_trade(self, trade: Any) -> dict[str, Any]:
        return {
            "side": trade.side,
            "strategy_name": trade.strategy_name,
            "entry_price": trade.entry_price,
            "exit_price": trade.exit_price,
            "stop_price": trade.stop_price,
            "take_profit_price": trade.take_profit_price,
            "risk_fraction": trade.risk_fraction,
            "opened_at_ts": trade.opened_at_ts,
            "closed_at_ts": trade.closed_at_ts,
            "opened_bar_count": trade.opened_bar_count,
            "closed_bar_count": trade.closed_bar_count,
            "exit_reason": trade.exit_reason,
            "pnl_abs": trade.pnl_abs,
            "pnl_pct": trade.pnl_pct,
            "holding_bars": trade.holding_bars,
        }

    def write_trade(self, trade: Any) -> None:
        row = self._row_from_trade(trade)

        with self.jsonl_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

        with self.csv_path.open("a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(row.keys()))
            if not self._csv_initialized:
                writer.writeheader()
                self._csv_initialized = True
            writer.writerow(row)