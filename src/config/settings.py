from pydantic import BaseModel, Field


class AppSettings(BaseModel):
    app_name: str = "btc_ai_stack"
    mode: str = "dry_run"
    exchange: str = "binance"
    symbol: str = "BTCUSDT"
    timeframe: str = "15m"

    strategy_min_approval_score: float = Field(default=0.70, ge=0.0, le=1.0)

    base_risk_fraction: float = Field(default=0.005, ge=0.0, le=1.0)
    max_risk_fraction: float = Field(default=0.02, ge=0.0, le=1.0)

    block_unknown_regime: bool = True
    block_extreme_volatility: bool = True
    min_top_down_alignment: float = Field(default=0.45, ge=0.0, le=1.0)

    high_volatility_risk_multiplier: float = Field(default=0.50, ge=0.0, le=1.0)
    sideways_risk_multiplier: float = Field(default=0.70, ge=0.0, le=1.0)

    binance_base_url: str = "https://data-api.binance.vision"
    kline_limit_1d: int = Field(default=220, ge=60, le=1000)
    kline_limit_4h: int = Field(default=260, ge=60, le=1000)
    kline_limit_15m: int = Field(default=320, ge=60, le=1000)

    fast_ma_window: int = Field(default=20, ge=5, le=200)
    slow_ma_window: int = Field(default=50, ge=10, le=400)
    atr_window: int = Field(default=14, ge=2, le=100)
