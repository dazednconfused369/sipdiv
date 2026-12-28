from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db_name: str = "portfolio_platform"

    postgres_uri: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/portfolio_platform"

    rapidapi_key: str = ""
    rapidapi_host: str = "indian-mutual-fund-portfolio-holding.p.rapidapi.com"

    jwt_secret_key: str = "dev_secret_change_me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    frontend_origin: str = "http://localhost:5173"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
