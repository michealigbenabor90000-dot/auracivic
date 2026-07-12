"""AuraCivic Backend Configuration"""
from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    app_name: str = "AuraCivic API"
    debug: bool = False

    # Supabase
    supabase_url: str = ""
    supabase_key: str = ""
    supabase_service_role_key: str = ""

    # AI
    openai_api_key: str = ""
    whisper_model: str = "base"
    llama_api_url: str = "http://localhost:11434/api/generate"

    # Security
    secret_key: str = "change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # CORS
    cors_origins: str = "http://localhost:3000"

    # Storage
    upload_dir: str = "./uploads"
    max_audio_size: int = 10485760  # 10MB
    max_image_size: int = 10485760  # 10MB

    class Config:
        env_file = ".env"

@lru_cache()
def get_settings() -> Settings:
    return Settings()
