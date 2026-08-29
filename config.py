import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    PROJECT_NAME: str = "Spawn - AI Workforce OS"
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./spawn.db")


settings = Settings()
