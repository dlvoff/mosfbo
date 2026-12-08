from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    BOT_TOKEN: str
    ADMIN_TG_ID: int
    ALLOWED_DEBUG_IDS: str = ""
    
    DB_USER: str = "postgres"
    DB_PASSWORD: str = "postgres"
    DB_NAME: str = "mosfbo"
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    
    OLLAMA_URL: str = "http://localhost:11434"
    UPLOAD_DIR: str = "uploads"
    BOT_PROXY: str = ""  # <-- Добавьте эту строку
    

    @property
    def database_url(self) -> str:
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    class Config:
        env_file = ".env"

settings = Settings()