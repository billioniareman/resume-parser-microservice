from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Resume Parser Microservice"
    database_url: str = Field("postgresql+asyncpg://postgres:postgres@localhost:5432/resume_db", alias="DATABASE_URL")
    jwt_secret: str = Field("change-me", alias="JWT_SECRET")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    api_key_header: str = Field("X-API-Key", alias="API_KEY_HEADER")
    redis_url: str = Field("redis://localhost:6379/0", alias="REDIS_URL")
    groq_api_key: str | None = Field(None, alias="GROQ_API_KEY")
    groq_model: str = "llama-3.1-8b-instant"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dimensions: int = 384


settings = Settings()
