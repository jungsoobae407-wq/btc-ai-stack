from __future__ import annotations

import csv
import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any


class DecisionJournal:
    def __init__(self, output_dir: str = "logs") -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.csv_path = self.output_dir / "decision_journal.csv"
        self.jsonl_path = self.output_dir / "decision_journal.jsonl"

        self._csv_initialized = self.csv_path.exists() and self.csv_path.stat().st_size > 0

    def _normalize_value(self, value: Any) -> Any:
        if is_dataclass(value):
            return asdict(value)
        if hasattr(value, "model_dump"):
            return value.model_dump()
        if isinstance(value, (list, dict, str, int, float, bool)) or value is None:
            return value
        return str(value)

    def _flatten_snapshot(
        self,
        snapshot: Any,
        bar_count: int,
        ts_event: Any,
        action_plan: Any | None = None,
    ) -> dict[str, Any]:
        mtf_context = getattr(snapshot, "mtf_context")
        observation = getattr(snapshot, "observation")
        decision = getattr(snapshot, "decision")
        execution_plan = getattr(snapshot, "execution_plan")

        row = {
            "bar_count": bar_count,
            "ts_event": int(ts_event),
            "composite_regime": mtf_context.composite_regime,
            "composite_bias": mtf_context.composite_bias,
            "alignment_score": mtf_context.alignment_score,
            "higher_timeframe": mtf_context.higher_tf.timeframe,
            "higher_regime": mtf_context.higher_tf.regime,
            "higher_bias": mtf_context.higher_tf.bias,
            "middle_timeframe": mtf_context.middle_tf.timeframe,
            "middle_regime": mtf_context.middle_tf.regime,
            "middle_bias": mtf_context.middle_tf.bias,
            "execution_timeframe": mtf_context.execution_tf.timeframe,
            "execution_regime": mtf_context.execution_tf.regime,
            "execution_bias": mtf_context.execution_tf.bias,
            "observation_confidence": observation.confidence,
            "selected_strategy": decision.selected_strategy,
            "decision_approved": decision.approved,
            "execution_approved": execution_plan.approved,
            "final_strategy": execution_plan.final_strategy,
            "risk_fraction": execution_plan.risk_fraction,
            "risk_flags": json.dumps(observation.risk_flags, ensure_ascii=False),
            "preferred_setups": json.dumps(observation.preferred_setups, ensure_ascii=False),
            "block_reasons": json.dumps(execution_plan.block_reasons, ensure_ascii=False),
        }

        if action_plan is not None:
            row.update(
                {
                    "action_approved": action_plan.approved,
                    "action_side": action_plan.side,
                    "entry_price": action_plan.entry_price,
                    "stop_price": action_plan.stop_price,
                    "take_profit_price": action_plan.take_profit_price,
                    "reward_to_risk": action_plan.reward_to_risk,
                    "action_reason": action_plan.reason,
                }
            )
        else:
            row.update(
                {
                    "action_approved": False,
                    "action_side": "none",
                    "entry_price": 0.0,
                    "stop_price": 0.0,
                    "take_profit_price": 0.0,
                    "reward_to_risk": 0.0,
                    "action_reason": "no_action_plan",
                }
            )

        return row

    def write(
        self,
        snapshot: Any,
        bar_count: int,
        ts_event: Any,
        action_plan: Any | None = None,
    ) -> None:
        row = self._flatten_snapshot(
            snapshot=snapshot,
            bar_count=bar_count,
            ts_event=ts_event,
            action_plan=action_plan,
        )

        with self.jsonl_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

        with self.csv_path.open("a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(row.keys()))
            if not self._csv_initialized:
                writer.writeheader()
                self._csv_initialized = True
            writer.writerow(row)