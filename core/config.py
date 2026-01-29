import os

from pydantic_settings import BaseSettings
import pathlib
import secrets

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent


class AuthSettings(BaseSettings):
    ALGORITHM: str = "RS256"

    PRIVATE_KEY: pathlib.Path = BASE_DIR / "certs" / "private.pem"
    PUBLIC_KEY: pathlib.Path = BASE_DIR / "certs" / "public.pem"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30


class Settings(BaseSettings):
    db_url: str = f"sqlite+aiosqlite:///{BASE_DIR}/db.sqlite3"
    db_echo: bool = False

    YANDEX_USERNAME: str = os.getenv("YANDEX_USERNAME", "dw")
    YANDEX_PASSWORD: str = os.getenv("YANDEX_PASSWORD", "dwwd")
    YANDEX_SECRET_KEY: str = os.getenv("TICKET_SECRET_KEY", secrets.token_hex(32))

    PAYMENT_ENABLED: bool = os.getenv("PAYMENT_ENABLED", "False").lower() == "true"
    YOOKASSA_SHOP_ID: str = os.getenv("YOOKASSA_SHOP_ID", "test_shop_id")
    YOOKASSA_SECRET_KEY: str = os.getenv("YOOKASSA_SECRET_KEY", "test_secret_key")
    YOOKASSA_RETURN_URL: str = os.getenv("YOOKASSA_RETURN_URL", "https://your-site.com/payment/success")

    # Режим работы (True - тестовый, False - боевой)
    YOOKASSA_TEST_MODE: bool = os.getenv("YOOKASSA_TEST_MODE", "True").lower() == "true"

    AuthSettings()


settings = Settings()
auth_settings = AuthSettings()