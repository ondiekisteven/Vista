import json
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


APP_NAME = "Vista"

DATA_DIR = Path(os.getenv("LOCALAPPDATA", Path.home())) / APP_NAME
DATA_DIR.mkdir(parents=True, exist_ok=True)

SETTINGS_FILE = DATA_DIR / "settings.json"
REMOTE_PAIRING_GRACE = timedelta(hours=3)
DEVELOPMENT_PAIRING_CODE = "000000000000"

DEFAULT_SETTINGS = {
    "output_width": 1500,
    "output_height": 250,
    "min_font_size": 12,
    "max_font_size": 120,
    "transparent_output": True,
    "background_color": "#000000",
    "announcement_marquee": False,
    "remote_control_enabled": False,
    "remote_pairing_code": "",
    "remote_inactive_since": None,
    "check_for_updates_on_startup": True,
    "dark_theme": True,
    "single_line_output": False,
}


def load_settings():
    from .logging_setup import get_logger
    logger = get_logger("settings")
    settings = DEFAULT_SETTINGS.copy()

    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, "r", encoding="utf8") as f:
                loaded = json.load(f)

            if isinstance(loaded, dict):
                settings.update(loaded)
            else:
                logger.warning("Settings file did not contain a JSON object; using defaults")
        except (OSError, json.JSONDecodeError):
            logger.exception("Could not load settings from %s; using defaults", SETTINGS_FILE)

    return normalize_settings(settings)


def save_settings(settings):
    from .logging_setup import get_logger
    logger = get_logger("settings")
    normalized = normalize_settings(settings)

    try:
        with open(SETTINGS_FILE, "w", encoding="utf8") as f:
            json.dump(normalized, f, indent=2)
    except OSError:
        logger.exception("Could not save settings to %s", SETTINGS_FILE)
        raise
    logger.info("Settings saved")

    return normalized


def update_remote_pairing_state(settings, now=None):
    """Keep the pairing code stable until remote listening has been off for 3 hours."""
    normalized = normalize_settings(settings)
    if not getattr(sys, "frozen", False):
        normalized["remote_pairing_code"] = DEVELOPMENT_PAIRING_CODE
        normalized["remote_inactive_since"] = None
        return save_settings(normalized)

    now = now or datetime.now(timezone.utc)
    code = str(normalized["remote_pairing_code"]).upper()
    if len(code) != 12 or any(character not in "0123456789ABCDEF" for character in code):
        code = secrets.token_hex(6).upper()

    inactive_since = parse_utc_timestamp(normalized["remote_inactive_since"])
    if normalized["remote_control_enabled"]:
        if inactive_since and now - inactive_since >= REMOTE_PAIRING_GRACE:
            code = secrets.token_hex(6).upper()
        inactive_since = None
    elif inactive_since is None:
        inactive_since = now
    elif now - inactive_since >= REMOTE_PAIRING_GRACE:
        code = secrets.token_hex(6).upper()
        inactive_since = now

    normalized["remote_pairing_code"] = code
    normalized["remote_inactive_since"] = (
        inactive_since.astimezone(timezone.utc).isoformat(timespec="seconds")
        if inactive_since else None
    )
    return save_settings(normalized)


def parse_utc_timestamp(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        from .logging_setup import get_logger
        get_logger("settings").warning("Invalid remote inactive timestamp in settings")
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def normalize_settings(settings):
    normalized = DEFAULT_SETTINGS.copy()
    normalized.update(settings)

    normalized["output_width"] = clamp_int(normalized["output_width"], 200, 10000)
    normalized["output_height"] = clamp_int(normalized["output_height"], 100, 10000)
    normalized["min_font_size"] = clamp_int(normalized["min_font_size"], 6, 300)
    normalized["max_font_size"] = clamp_int(normalized["max_font_size"], 6, 300)

    if normalized["min_font_size"] > normalized["max_font_size"]:
        normalized["max_font_size"] = normalized["min_font_size"]

    normalized["transparent_output"] = bool(normalized["transparent_output"])
    normalized["announcement_marquee"] = bool(normalized["announcement_marquee"])
    normalized["remote_control_enabled"] = bool(normalized["remote_control_enabled"])
    normalized["dark_theme"] = bool(normalized["dark_theme"])
    normalized["single_line_output"] = bool(normalized["single_line_output"])
    normalized["remote_pairing_code"] = str(normalized["remote_pairing_code"])
    inactive_since = normalized["remote_inactive_since"]
    normalized["remote_inactive_since"] = inactive_since if isinstance(inactive_since, str) else None

    color = str(normalized["background_color"])
    if not color.startswith("#") or len(color) not in (4, 7, 9):
        color = DEFAULT_SETTINGS["background_color"]
    normalized["background_color"] = color

    return normalized


def clamp_int(value, minimum, maximum):
    try:
        value = int(value)
    except (TypeError, ValueError):
        value = minimum

    return max(minimum, min(maximum, value))
