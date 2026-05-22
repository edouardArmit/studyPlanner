from pathlib import Path

from pydantic_settings import BaseSettings

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB = ROOT / "data" / "studyplanner.db"
DEFAULT_TEMPLATE = ROOT / "templates" / "study_plan_template.pdf"
SEED_FILE = ROOT / "data" / "seed" / "bp162.json"


class Settings(BaseSettings):
    database_url: str = f"sqlite:///{DEFAULT_DB}"
    template_path: Path = DEFAULT_TEMPLATE
    api_host: str = "127.0.0.1"
    api_port: int = 8787
    admin_password: str = "admin"
    max_plans: int = 8
    default_max_credits: int = 48

    class Config:
        env_prefix = "STUDYPLAN_"


settings = Settings()
