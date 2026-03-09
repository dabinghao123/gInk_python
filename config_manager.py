"""
gInk PyQt5 - Config Manager
Handles reading/writing settings to config.ini (mirrors gInk's INI approach).
"""
import os
import configparser
from models import AppSettings


CONFIG_FILENAME = "config.ini"


def get_config_path() -> str:
    """Returns the path to config.ini, next to the executable."""
    base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, CONFIG_FILENAME)


def load_settings() -> AppSettings:
    """Load AppSettings from config.ini. Returns defaults if file missing."""
    path = get_config_path()
    if not os.path.exists(path):
        return AppSettings()

    parser = configparser.ConfigParser()
    parser.read(path, encoding="utf-8")

    flat: dict = {}
    for section in parser.sections():
        for key, val in parser.items(section):
            flat[key] = val

    return AppSettings.from_dict(flat)


def save_settings(settings: AppSettings):
    """Save AppSettings to config.ini."""
    path = get_config_path()
    d = settings.to_dict()

    parser = configparser.ConfigParser()
    parser["General"] = {
        k: str(v) for k, v in d.items()
        if not k.startswith("pen")
    }

    for i in range(1, 6):
        section = f"Pen{i}"
        prefix = f"pen{i}_"
        parser[section] = {
            k[len(prefix):]: str(v)
            for k, v in d.items()
            if k.startswith(prefix)
        }

    with open(path, "w", encoding="utf-8") as f:
        parser.write(f)
