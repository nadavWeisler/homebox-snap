from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    homebox_url: str = "http://localhost:7745"
    homebox_api_key: str = ""
    homebox_default_parent_id: str | None = None

    # Any Ollama model works for text; use a vision model for photo capture.
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "gemma4:12b"

    @property
    def homebox_api_base(self) -> str:
        return f"{self.homebox_url.rstrip('/')}/api"


settings = Settings()
