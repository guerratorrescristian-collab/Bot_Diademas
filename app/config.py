from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    TELEGRAM_BOT_TOKEN: str = Field(default="")

    BOT_TIENDA_SHEET_ID: str = Field(default="")
    GOOGLE_CREDENTIALS_JSON: str = Field(default="./credentials.json")

    BOT_TIENDA_SHEET_TAB: str = Field(default="catalogo_productos")
    CATALOG_REFRESH_SECONDS: int = Field(default=120)

    SHEET_LOG_TAB: str = Field(default="conversaciones_log")
    SHEET_ORDERS_TAB: str = Field(default="pedidos")
    SHEET_CLAIMS_TAB: str = Field(default="reclamos")
    SHEET_CLIENTS_TAB: str = Field(default="clientes")
    SHEET_FAQ_TAB: str = Field(default="faq")
    SHEET_EVENTS_TAB: str = Field(default="eventos")

    DATABASE_URL: str = Field(default="sqlite:///./bot.db")

    DEBUG_MODE: bool = Field(default=True)
    ENVIRONMENT: str = Field(default="production")

    STORE_NAME: str = Field(default="Diademas Boutique")
    STORE_URL: str = Field(default="https://diademas.cl/")

    MAX_RESULTS: int = Field(default=12)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
