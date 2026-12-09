"""All settings come from environment variables or the .env file."""

from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    enable_api_docs: bool = False

    postgres_user: str = "smartdesk"
    postgres_password: SecretStr = SecretStr("")
    postgres_db: str = "smartdesk"
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5433
    # Connections per server process. pool + overflow should cover the 40 request
    # threads of one process, or requests queue for a connection (seen in the load
    # test). Total = WEB_WORKERS x (pool + overflow) must stay below max_connections.
    db_pool_size: int = 20
    db_max_overflow: int = 20
    db_pool_timeout: int = 10  # seconds to wait for a free connection, then 503

    session_hours: int = 8
    session_idle_minutes: int = 60
    # Set to true once the server uses HTTPS.
    cookie_secure: bool = False
    login_max_failures: int = 5
    login_window_minutes: int = 15
    # Password given to the fake demo users by scripts/seed.py
    seed_password: SecretStr = SecretStr("")

    # Uploaded files. A relative path is counted from the project folder,
    # which keeps files outside the source code.
    upload_dir: Path = Path("uploads")
    max_upload_mb: int = 20
    max_files_per_complaint: int = 5
    # Virus check of uploads: "defender" (Windows Defender) or "off".
    malware_scan: Literal["off", "defender"] = "off"
    defender_path: Path = Path(r"C:\Program Files\Windows Defender\MpCmdRun.exe")
    scan_timeout_seconds: int = 60

    # Start and end dates in searches and reports are days in this time zone.
    timezone: str = "Asia/Kolkata"
    # Reports cover complaints raised by users of this department (decided 7 Dec 2026).
    report_department: str = "SPIC"
    report_max_days: int = 366

    # How often each server process looks for new live events to push (seconds).
    notify_poll_seconds: float = 1.0

    # AI (Day 8). Everything that talks to Ollama is in app/ai/ai_client.py.
    ai_enabled: bool = True
    ollama_url: str = "http://127.0.0.1:11434"
    llm_model: str = "llama3.1:8b"
    embed_model: str = "bge-m3"
    ai_timeout_seconds: int = 240  # one reply on a CPU-only PC can take a minute or more
    ai_keep_alive: str = "30m"  # keep the models in memory between requests
    ai_max_parallel: int = 1  # replies written at the same time by one server process
    # Day 9: searches waiting for a meaning vector at the same time, and how long one waits
    # for a turn before answering with keywords only.
    ai_max_parallel_embed: int = 4
    ai_embed_wait_seconds: float = 3.0
    # How close (0 to 1) a solution must be before the AI may answer from it.
    # Measured 8 Dec 2026: right matches 0.63-0.70, unrelated questions 0.50 or less.
    ai_min_similarity: float = 0.58
    ai_search_min_similarity: float = 0.55  # lower bar for the search list
    ai_worker: bool = True  # run the background worker in this process (tests drive it by hand)
    ai_worker_seconds: float = 2.0  # how often the background worker looks for work
    # Optional features (rule 13).
    feature_suggestions: bool = True  # approved solutions shown while an employee types
    feature_image_ocr: bool = True  # read text in complaint photos for the AI
    tesseract_cmd: str = "tesseract"
    ocr_languages: str = "eng+hin"
    # Day 9: a PDF, Word or PowerPoint file is read in a child process stopped after this.
    extract_timeout_seconds: float = 60
    # Day 9: complaints one person may raise per hour (each one queues AI work). 0 = no limit.
    complaints_per_hour: int = 20
    # Day 10: the built website (frontend/dist) served by this backend on the office PC.
    # Empty = off (in development the Vite server shows the website). Relative = from the
    # project folder.
    web_dist: Path | None = None

    @field_validator("web_dist", mode="before")
    @classmethod
    def empty_is_off(cls, value):
        return None if isinstance(value, str) and not value.strip() else value

    @property
    def web_dist_path(self) -> Path:
        return (PROJECT_ROOT / self.web_dist).resolve() if self.web_dist else PROJECT_ROOT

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

    @property
    def upload_path(self) -> Path:
        return (PROJECT_ROOT / self.upload_dir).resolve()

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


settings = Settings()
