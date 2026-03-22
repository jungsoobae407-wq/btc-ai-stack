from src.nautilus.shadow_position_manager import ShadowPositionManager


def test_shadow_position_long_take_profit():
    manager = ShadowPositionManager()
    manager.open_position(
        side="long",
        entry_price=100.0,
        stop_price=98.0,
        take_profit_price=103.0,
        risk_fraction=0.01,
        strategy_name="trend_follow_long",
        opened_at_ts=1,
        opened_bar_count=10,
    )

    trade = manager.on_bar(
        high_price=103.5,
        low_price=99.5,
        close_price=103.2,
        ts_event=2,
        bar_count=11,
    )

    assert trade is not None
    assert trade.exit_reason == "take_profit"
    assert trade.pnl_pct > 0
    assert manager.has_open_position() is False


def test_shadow_position_short_stop_loss():
    manager = ShadowPositionManager()
    manager.open_position(
        side="short",
        entry_price=100.0,
        stop_price=102.0,
        take_profit_price=97.0,
        risk_fraction=0.01,
        strategy_name="trend_follow_short",
        opened_at_ts=1,
        opened_bar_count=10,
    )

    trade = manager.on_bar(
        high_price=102.5,
        low_price=99.0,
        close_price=102.2,
        ts_event=2,
        bar_count=11,
    )

    assert trade is not None
    assert trade.exit_reason == "stop_loss"
    assert trade.pnl_pct < 0
    assert manager.has_open_position() is False