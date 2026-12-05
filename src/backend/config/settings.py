from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "TrustGuard AI"
    database_url: str = "sqlite:///./trustguard.db"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
