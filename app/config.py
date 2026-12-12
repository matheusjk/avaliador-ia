from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    GEMINI_API_KEY: str
    GEMINI_MODEL: str = "gemini-2.5-flash"
    SECRET_KEY: str = "chave-dev-insegura-troque-no-env"
    DATABASE_URL: str = "postgresql+asyncpg://avaliador:avaliador123@db:5432/avaliador_db"
    UPLOAD_DIR: Path = Path("/code/uploads")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
