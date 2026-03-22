from src.schemas.ai_signal import MultiTimeframeContext, ObservationReport


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


class ObservationAgent:
    def run(self, context: MultiTimeframeContext) -> ObservationReport:
        higher = context.higher_tf
        middle = context.middle_tf
        execution = context.execution_tf

        regime_stack = [
            f"{higher.timeframe}:{higher.regime}/{higher.bias}",
            f"{middle.timeframe}:{middle.regime}/{middle.bias}",
            f"{execution.timeframe}:{execution.regime}/{execution.bias}",
        ]

        risk_flags = list(context.veto_factors)

        confidence = _clamp(
            ((higher.confidence + middle.confidence + execution.confidence) / 3.0) * 0.55
            + (context.alignment_score * 0.45),
            0.05,
            0.95,
        )

        if context.alignment_score < 0.45 and "top_down_conflict" not in risk_flags:
            risk_flags.append("top_down_conflict")

        if context.composite_regime == "bull" and context.composite_bias == "long":
            if execution.bias == "short":
                risk_flags.append("execution_tf_countertrend")
                preferred = ["wait", "small_probe"]
                summary = "Higher timeframes are bullish, but execution timeframe is countertrend."
                bias = "neutral"
                regime = "mixed"
                confidence = min(confidence, 0.45)
            else:
                preferred = ["trend_follow_long", "pullback_long"]
                summary = "Top-down bullish alignment detected. Long-biased setups preferred."
                bias = "long"
                regime = "bull"

        elif context.composite_regime == "bear" and context.composite_bias == "short":
            if execution.bias == "long":
                risk_flags.append("execution_tf_countertrend")
                preferred = ["wait", "small_probe"]
                summary = "Higher timeframes are bearish, but execution timeframe is countertrend."
                bias = "neutral"
                regime = "mixed"
                confidence = min(confidence, 0.45)
            else:
                preferred = ["trend_follow_short", "bounce_short"]
                summary = "Top-down bearish alignment detected. Short-biased setups preferred."
                bias = "short"
                regime = "bear"

        elif context.composite_regime == "sideways":
            preferred = ["range_reversion", "liquidity_sweep_reversal"]
            summary = "Top-down sideways regime detected. Mean reversion setups preferred."
            bias = "neutral"
            regime = "sideways"

        else:
            preferred = ["wait", "small_probe"]
            summary = "Timeframes are mixed or unclear. Defensive posture preferred."
            bias = "neutral"
            regime = "mixed" if context.composite_regime == "mixed" else "unknown"
            confidence = min(confidence, 0.50)

        return ObservationReport(
            summary=summary,
            regime=regime,
            bias=bias,
            confidence=confidence,
            risk_flags=list(dict.fromkeys(risk_flags)),
            preferred_setups=preferred,
            alignment_score=context.alignment_score,
            regime_stack=regime_stack,
        )