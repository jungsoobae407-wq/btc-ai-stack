from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd


LOG_DIR = Path("logs")
CSV_PATH = LOG_DIR / "shadow_trade_journal.csv"
SUMMARY_JSON_PATH = LOG_DIR / "shadow_trade_summary.json"
STRATEGY_SUMMARY_CSV_PATH = LOG_DIR / "shadow_trade_strategy_summary.csv"
WIN_TRADES_CSV_PATH = LOG_DIR / "shadow_trade_wins.csv"
LOSS_TRADES_CSV_PATH = LOG_DIR / "shadow_trade_losses.csv"


def load_shadow_trades(csv_path: Path = CSV_PATH) -> pd.DataFrame:
    if not csv_path.exists():
        raise FileNotFoundError(f"Shadow trade journal not found: {csv_path}")

    df = pd.read_csv(csv_path)

    if df.empty:
        return df

    numeric_cols = [
        "entry_price",
        "exit_price",
        "stop_price",
        "take_profit_price",
        "risk_fraction",
        "opened_at_ts",
        "closed_at_ts",
        "opened_bar_count",
        "closed_bar_count",
        "pnl_abs",
        "pnl_pct",
        "holding_bars",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


def build_summary(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {
            "total_trades": 0,
            "message": "No shadow trades found.",
        }

    wins = df[df["pnl_pct"] > 0].copy()
    losses = df[df["pnl_pct"] < 0].copy()
    flat = df[df["pnl_pct"] == 0].copy()

    tp_hits = df[df["exit_reason"] == "take_profit"].copy()
    sl_hits = df[df["exit_reason"] == "stop_loss"].copy()

    strategy_group = (
        df.groupby("strategy_name", dropna=False)
        .agg(
            trades=("strategy_name", "count"),
            win_rate=("pnl_pct", lambda s: float((s > 0).mean()) if len(s) else 0.0),
            avg_pnl_pct=("pnl_pct", "mean"),
            median_pnl_pct=("pnl_pct", "median"),
            total_pnl_pct=("pnl_pct", "sum"),
            avg_holding_bars=("holding_bars", "mean"),
        )
        .reset_index()
        .sort_values(["total_pnl_pct", "trades"], ascending=[False, False])
    )

    strategy_summary_records = strategy_group.fillna(0.0).to_dict(orient="records")

    summary = {
        "total_trades": int(len(df)),
        "wins": int(len(wins)),
        "losses": int(len(losses)),
        "flat": int(len(flat)),
        "win_rate": float((df["pnl_pct"] > 0).mean()),
        "loss_rate": float((df["pnl_pct"] < 0).mean()),
        "take_profit_rate": float((df["exit_reason"] == "take_profit").mean()),
        "stop_loss_rate": float((df["exit_reason"] == "stop_loss").mean()),
        "pnl_pct": {
            "mean": float(df["pnl_pct"].mean()),
            "median": float(df["pnl_pct"].median()),
            "sum": float(df["pnl_pct"].sum()),
            "min": float(df["pnl_pct"].min()),
            "max": float(df["pnl_pct"].max()),
        },
        "pnl_abs": {
            "mean": float(df["pnl_abs"].mean()),
            "median": float(df["pnl_abs"].median()),
            "sum": float(df["pnl_abs"].sum()),
            "min": float(df["pnl_abs"].min()),
            "max": float(df["pnl_abs"].max()),
        },
        "holding_bars": {
            "mean": float(df["holding_bars"].mean()),
            "median": float(df["holding_bars"].median()),
            "min": float(df["holding_bars"].min()),
            "max": float(df["holding_bars"].max()),
        },
        "side_counts": {
            str(k): int(v)
            for k, v in df["side"].value_counts(dropna=False).to_dict().items()
        },
        "strategy_counts": {
            str(k): int(v)
            for k, v in df["strategy_name"].value_counts(dropna=False).to_dict().items()
        },
        "exit_reason_counts": {
            str(k): int(v)
            for k, v in df["exit_reason"].value_counts(dropna=False).to_dict().items()
        },
        "strategy_summary": strategy_summary_records,
        "best_trade": (
            df.sort_values("pnl_pct", ascending=False).iloc[0].to_dict()
            if len(df) > 0
            else None
        ),
        "worst_trade": (
            df.sort_values("pnl_pct", ascending=True).iloc[0].to_dict()
            if len(df) > 0
            else None
        ),
    }

    return summary


def print_summary(summary: dict[str, Any]) -> None:
    print("\n" + "=" * 72)
    print("SHADOW TRADE SUMMARY")
    print("=" * 72)

    if summary.get("total_trades", 0) == 0:
        print(summary.get("message", "No data."))
        print("=" * 72 + "\n")
        return

    print(f"total_trades         : {summary['total_trades']}")
    print(f"wins                 : {summary['wins']}")
    print(f"losses               : {summary['losses']}")
    print(f"flat                 : {summary['flat']}")
    print(f"win_rate             : {summary['win_rate']:.2%}")
    print(f"loss_rate            : {summary['loss_rate']:.2%}")
    print(f"take_profit_rate     : {summary['take_profit_rate']:.2%}")
    print(f"stop_loss_rate       : {summary['stop_loss_rate']:.2%}")

    pnl_pct = summary["pnl_pct"]
    print(
        "pnl_pct              : "
        f"mean={pnl_pct['mean']:.5f} "
        f"median={pnl_pct['median']:.5f} "
        f"sum={pnl_pct['sum']:.5f} "
        f"min={pnl_pct['min']:.5f} "
        f"max={pnl_pct['max']:.5f}"
    )

    pnl_abs = summary["pnl_abs"]
    print(
        "pnl_abs              : "
        f"mean={pnl_abs['mean']:.5f} "
        f"median={pnl_abs['median']:.5f} "
        f"sum={pnl_abs['sum']:.5f} "
        f"min={pnl_abs['min']:.5f} "
        f"max={pnl_abs['max']:.5f}"
    )

    holding = summary["holding_bars"]
    print(
        "holding_bars         : "
        f"mean={holding['mean']:.2f} "
        f"median={holding['median']:.2f} "
        f"min={holding['min']:.0f} "
        f"max={holding['max']:.0f}"
    )

    print("\nside_counts")
    for k, v in summary["side_counts"].items():
        print(f"  - {k}: {v}")

    print("\nstrategy_counts")
    for k, v in summary["strategy_counts"].items():
        print(f"  - {k}: {v}")

    print("\nexit_reason_counts")
    for k, v in summary["exit_reason_counts"].items():
        print(f"  - {k}: {v}")

    print("\nstrategy_summary")
    for row in summary["strategy_summary"]:
        print(
            f"  - {row['strategy_name']}: "
            f"trades={int(row['trades'])} "
            f"win_rate={row['win_rate']:.2%} "
            f"avg_pnl_pct={row['avg_pnl_pct']:.5f} "
            f"total_pnl_pct={row['total_pnl_pct']:.5f} "
            f"avg_holding_bars={row['avg_holding_bars']:.2f}"
        )

    best_trade = summary.get("best_trade")
    worst_trade = summary.get("worst_trade")

    if best_trade:
        print(
            "\nbest_trade           : "
            f"strategy={best_trade['strategy_name']} "
            f"side={best_trade['side']} "
            f"exit_reason={best_trade['exit_reason']} "
            f"pnl_pct={best_trade['pnl_pct']:.5f}"
        )

    if worst_trade:
        print(
            "worst_trade          : "
            f"strategy={worst_trade['strategy_name']} "
            f"side={worst_trade['side']} "
            f"exit_reason={worst_trade['exit_reason']} "
            f"pnl_pct={worst_trade['pnl_pct']:.5f}"
        )

    print("=" * 72 + "\n")


def save_outputs(df: pd.DataFrame, summary: dict[str, Any]) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    strategy_group = (
        df.groupby("strategy_name", dropna=False)
        .agg(
            trades=("strategy_name", "count"),
            win_rate=("pnl_pct", lambda s: float((s > 0).mean()) if len(s) else 0.0),
            avg_pnl_pct=("pnl_pct", "mean"),
            median_pnl_pct=("pnl_pct", "median"),
            total_pnl_pct=("pnl_pct", "sum"),
            avg_holding_bars=("holding_bars", "mean"),
        )
        .reset_index()
        .sort_values(["total_pnl_pct", "trades"], ascending=[False, False])
    )

    wins = df[df["pnl_pct"] > 0].copy()
    losses = df[df["pnl_pct"] < 0].copy()

    strategy_group.to_csv(STRATEGY_SUMMARY_CSV_PATH, index=False)
    wins.to_csv(WIN_TRADES_CSV_PATH, index=False)
    losses.to_csv(LOSS_TRADES_CSV_PATH, index=False)

    with SUMMARY_JSON_PATH.open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(f"saved_summary_json    : {SUMMARY_JSON_PATH}")
    print(f"saved_strategy_csv    : {STRATEGY_SUMMARY_CSV_PATH}")
    print(f"saved_wins_csv        : {WIN_TRADES_CSV_PATH}")
    print(f"saved_losses_csv      : {LOSS_TRADES_CSV_PATH}")


def main() -> None:
    df = load_shadow_trades()
    summary = build_summary(df)
    print_summary(summary)

    if not df.empty:
        save_outputs(df, summary)


if __name__ == "__main__":
    main()