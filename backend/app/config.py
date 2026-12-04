"""All settings come from environment variables or the .env file."""

from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    enable_api_docs: bool = False

    postgres_user: str = "smartdesk"
    postgres_password: SecretStr = SecretStr("")
    postgres_db: str = "smartdesk"
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5433

    ollama_url: str = "http://127.0.0.1:11434"
    llm_model: str = "llama3.1:8b"
    embed_model: str = "bge-m3"
    tesseract_cmd: str = "tesseract"

    @property
    def database_url(self) -> URL:
        # URL.create handles special characters in the password safely.
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


settings = Settings()
