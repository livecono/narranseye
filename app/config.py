from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_env: str = "development"
    log_level: str = "INFO"

    # Database
    database_url: str = "mysql+aiomysql://user:password@localhost:3306/narranseye"

    # PR Proxy API
    pr_api_base_url: str = "http://localhost:9000/api"
    pr_api_token: str = ""

    # LLM API Keys
    llm_fast_api_key: str = ""
    llm_powerful_api_key: str = ""
    llm_ssd_api_key: str = ""

    # Paths
    config_dir: Path = Path("config")
    pipeline_config_path: Path = Path("config/pipeline.yaml")
    llm_endpoints_path: Path = Path("config/llm_endpoints.yaml")
    prompts_dir: Path = Path("config/prompts")

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"


settings = Settings()
