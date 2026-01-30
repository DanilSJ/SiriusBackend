import os
from pydantic_settings import BaseSettings
import pathlib
import secrets
from urllib.parse import quote_plus
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = pathlib.Path(__file__).resolve().parent.parent


class AuthSettings(BaseSettings):
    ALGORITHM: str = "RS256"
    PRIVATE_KEY: pathlib.Path = BASE_DIR / "certs" / "private.pem"
    PUBLIC_KEY: pathlib.Path = BASE_DIR / "certs" / "public.pem"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30


class Settings(BaseSettings):
    # Конфигурация Redis
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", 6379))
    REDIS_PASSWORD: str = os.getenv("REDIS_PASSWORD", None)
    REDIS_DB: int = int(os.getenv("REDIS_DB", 0))

    # PostgreSQL connection variables
    POSTGRES_HOST: str = os.getenv("POSTGRES_HOST", "")
    POSTGRES_PORT: str = os.getenv("POSTGRES_PORT", "5432")
    POSTGRES_DB: str = os.getenv("POSTGRES_DB", "")
    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "")

    # Определяем, есть ли данные для подключения к PostgreSQL
    @property
    def has_postgres_config(self) -> bool:
        """Проверяет наличие всех необходимых данных для подключения к PostgreSQL"""
        required_vars = [
            self.POSTGRES_HOST,
            self.POSTGRES_DB,
            self.POSTGRES_USER,
            self.POSTGRES_PASSWORD
        ]
        return all(required_vars)

    @property
    def db_url(self) -> str:
        """Генерирует URL для подключения к базе данных"""
        if self.has_postgres_config:
            # Экранируем специальные символы в пароле
            encoded_password = quote_plus(self.POSTGRES_PASSWORD)
            return f"postgresql+asyncpg://{self.POSTGRES_USER}:{encoded_password}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        else:
            # Используем SQLite по умолчанию
            return f"sqlite+aiosqlite:///{BASE_DIR}/db.sqlite3"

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


settings = Settings()
auth_settings = AuthSettings()