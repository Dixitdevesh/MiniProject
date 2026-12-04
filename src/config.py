import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


def _get_setting(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if value:
        return value
    try:
        import streamlit as st

        if name in st.secrets:
            secret_val = st.secrets[name]
            if secret_val is not None:
                return str(secret_val)
    except Exception:
        pass
    return default


APP_NAME = "Personalized Clothing Recommendation System"
APP_VERSION = "1.0.0"
PAGE_ICON = "👕"

DATABASE_PATH = _get_setting("DATABASE_PATH", str(BASE_DIR / "data" / "app.db"))
API_KEY = _get_setting("OPENWEATHER_API_KEY", "")
SECRET_KEY = _get_setting("SECRET_KEY", "development-secret-key")
APP_ENV = _get_setting("APP_ENV", "development")
TURSO_DATABASE_URL = _get_setting("TURSO_DATABASE_URL", "")
TURSO_AUTH_TOKEN = _get_setting("TURSO_AUTH_TOKEN", "")

__all__ = [
    "BASE_DIR",
    "APP_NAME",
    "APP_VERSION",
    "PAGE_ICON",
    "DATABASE_PATH",
    "API_KEY",
    "SECRET_KEY",
    "APP_ENV",
    "TURSO_DATABASE_URL",
    "TURSO_AUTH_TOKEN",
]
