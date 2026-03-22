from src.agents.observation_agent import ObservationAgent
from src.agents.strategy_router import StrategyRouter
from src.config.settings import AppSettings
from src.core.context_engine import build_fallback_multi_timeframe_context, build_multi_timeframe_context
from src.data.binance_spot import BinanceSpotKlinesFetcher
from src.nautilus.risk_overlay import RiskOverlay
from src.utils.logger import get_logger


def main() -> None:
    settings = AppSettings()
    logger = get_logger("main")

    try:
        fetcher = BinanceSpotKlinesFetcher(base_url=settings.binance_base_url)

        df_1d = fetcher.fetch_klines(
            symbol=settings.symbol,
            interval="1d",
            limit=settings.kline_limit_1d,
        )
        df_4h = fetcher.fetch_klines(
            symbol=settings.symbol,
            interval="4h",
            limit=settings.kline_limit_4h,
        )
        df_15m = fetcher.fetch_klines(
            symbol=settings.symbol,
            interval=settings.timeframe,
            limit=settings.kline_limit_15m,
        )

        mtf_context = build_multi_timeframe_context(settings, df_1d, df_4h, df_15m)

        logger.info(
            "market_data "
            f"1d_rows={len(df_1d)} "
            f"4h_rows={len(df_4h)} "
            f"15m_rows={len(df_15m)} "
            f"last_15m_close={df_15m['close'].iloc[-1]:.2f} "
            f"last_15m_open_time={df_15m['open_time'].iloc[-1]}"
        )
    except Exception as exc:
        logger.warning(f"market_fetch_failed error={exc}")
        mtf_context = build_fallback_multi_timeframe_context(settings)

    observation = ObservationAgent().run(mtf_context)
    decision = StrategyRouter(settings).route(observation)
    execution_plan = RiskOverlay(settings).evaluate(mtf_context, observation, decision)

    logger.info("bootstrap_start")
    logger.info(
        f"app={settings.app_name} mode={settings.mode} "
        f"exchange={settings.exchange} symbol={settings.symbol} timeframe={settings.timeframe}"
    )
    logger.info(f"mtf_context={mtf_context.model_dump_json()}")
    logger.info(f"observation={observation.model_dump_json()}")
    logger.info(f"decision={decision.model_dump_json()}")
    logger.info(f"execution_plan={execution_plan.model_dump_json()}")
    logger.info("bootstrap_ok")


if __name__ == "__main__":
    main()
