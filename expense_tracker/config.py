"""Application configuration. All secrets come from environment variables."""
import os
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def build_database_uri() -> str:
    """Build the SQLAlchemy URI from DATABASE_URL or the individual DB_* variables."""
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        # Hosting providers usually hand out plain mysql:// URLs; SQLAlchemy needs a driver.
        if url.startswith("mysql://"):
            url = "mysql+pymysql://" + url[len("mysql://"):]
        return url

    user = os.environ.get("DB_USER")
    name = os.environ.get("DB_NAME")
    if not user or not name:
        raise RuntimeError(
            "Database is not configured. Set DATABASE_URL, or DB_USER, DB_PASSWORD, "
            "DB_HOST, DB_PORT and DB_NAME (see .env.example)."
        )
    password = quote_plus(os.environ.get("DB_PASSWORD", ""))
    host = os.environ.get("DB_HOST", "127.0.0.1")
    port = os.environ.get("DB_PORT", "3306")
    return f"mysql+pymysql://{quote_plus(user)}:{password}@{host}:{port}/{name}?charset=utf8mb4"


def engine_options(uri: str) -> dict:
    options = {"pool_pre_ping": True, "pool_recycle": 280}
    ssl_ca = os.environ.get("DB_SSL_CA", "").strip()
    if ssl_ca and uri.startswith("mysql"):
        options["connect_args"] = {"ssl": {"ca": ssl_ca}}
    return options


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    WTF_CSRF_TIME_LIMIT = 7200
    PER_PAGE = 15
    MAX_CONTENT_LENGTH = 1024 * 1024


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True


class TestingConfig(Config):
    TESTING = True
    SECRET_KEY = "testing-only"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    WTF_CSRF_ENABLED = False


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
