from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / '.env', env_prefix='APP_', extra='ignore')
    app_name: str = 'PMusic'
    host: str = '127.0.0.1'
    port: int = 8765
    concurrency: int = 2
    audio_format: str = 'mp3'
    audio_quality: str = '320'
    max_upload_mb: int = 10
    database_path: Path = ROOT / 'data' / 'music.db'
    downloads_path: Path = ROOT / 'Downloads'
    static_path: Path = ROOT / 'app' / 'static'

settings = Settings()
for path in (settings.database_path.parent, settings.downloads_path):
    path.mkdir(parents=True, exist_ok=True)
