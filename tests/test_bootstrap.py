from src.config.settings import AppSettings


def test_settings_defaults():
    s = AppSettings()
    assert s.app_name == "btc_ai_stack"
    assert s.mode == "dry_run"
