"""Configuration errors must be visible without crashing module import."""
import runpy
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SETTINGS = {
    "MIN_IMAGE_SIZE": ("MIN_IMAGE_SIZE", 300, 10000),
    "CANVAS_SIZE": ("CANVAS_SIZE", 1000, 10000),
    "MINI_SIZE": ("MINI_SIZE", 300, 10000),
    "JPEG_QUALITY": ("IMAGE_QUALITY", 92, 100),
}


@pytest.fixture
def isolated_config(monkeypatch):
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    for setting in SETTINGS:
        monkeypatch.delenv(setting, raising=False)
    return lambda: runpy.run_path(str(ROOT / "config.py"))


@pytest.mark.parametrize("setting", SETTINGS)
@pytest.mark.parametrize("value", ["", "   "])
def test_empty_numeric_config_uses_default(isolated_config, monkeypatch, setting, value):
    monkeypatch.setenv(setting, value)
    config = isolated_config()
    attribute, default, _ = SETTINGS[setting]
    assert config[attribute] == default
    assert config["CONFIG_ERRORS"] == []


@pytest.mark.parametrize("setting", SETTINGS)
@pytest.mark.parametrize("value", ["0", "-1", "invalid", "1.5", "10001"])
def test_invalid_numeric_config_reports_error_and_safe_default(
    isolated_config, monkeypatch, setting, value
):
    monkeypatch.setenv(setting, value)
    config = isolated_config()
    attribute, default, _ = SETTINGS[setting]
    assert config[attribute] == default
    assert len(config["CONFIG_ERRORS"]) == 1
    assert setting in config["CONFIG_ERRORS"][0]


@pytest.mark.parametrize("setting", SETTINGS)
def test_numeric_config_accepts_documented_boundaries(isolated_config, monkeypatch, setting):
    attribute, _, maximum = SETTINGS[setting]
    for value in (1, maximum):
        monkeypatch.setenv(setting, str(value))
        config = isolated_config()
        assert config[attribute] == value
        assert config["CONFIG_ERRORS"] == []


def test_all_config_errors_are_reported_together(isolated_config, monkeypatch):
    monkeypatch.setenv("CANVAS_SIZE", "0")
    monkeypatch.setenv("JPEG_QUALITY", "900")
    config = isolated_config()
    assert len(config["CONFIG_ERRORS"]) == 2
    assert config["CANVAS_SIZE"] == 1000
    assert config["IMAGE_QUALITY"] == 92
