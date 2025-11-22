from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
import os
from pathlib import Path


env_file_path = Path(".env")
if not env_file_path.is_absolute():
    env_file_path = Path(__file__).parent / ".env"

print(f"[CONFIG] Loading settings from: {env_file_path.absolute()}")
print(f"[CONFIG] .env file exists: {env_file_path.exists()}")


class Settings(BaseSettings):
    
    json_storage_path: str = "./data"
    
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    
    instagram_api_key: Optional[str] = None
    instagram_api_secret: Optional[str] = None
    instagram_access_token: Optional[str] = None
    instagram_username: Optional[str] = None
    instagram_password: Optional[str] = None
    session_storage_path: str = "./.instagram_session.json"
    
    max_retries: int = 3
    retry_base_delay: float = 1.0
    retry_max_delay: float = 60.0
    
    request_delay_min: float = 1.0
    request_delay_max: float = 5.0
    rate_limit_requests_per_minute: int = 60
    
    sentiment_model_path: Optional[str] = None
    
    model_config = SettingsConfigDict(
        env_file=str(env_file_path.absolute()),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )


settings = Settings()

print(f"[CONFIG] Settings loaded:")
print(f"[CONFIG]   instagram_username: {'SET' if settings.instagram_username else 'NOT SET'}")
print(f"[CONFIG]   instagram_password: {'SET' if settings.instagram_password else 'NOT SET'}")
print(f"[CONFIG]   instagram_api_key: {'SET' if settings.instagram_api_key else 'NOT SET'}")
print(f"[CONFIG]   instagram_access_token: {'SET' if settings.instagram_access_token else 'NOT SET'}")

if env_file_path.exists():
    print(f"[CONFIG] Reading .env file contents (masked):")
    try:
        with open(env_file_path, 'r') as f:
            lines = f.readlines()
            for line in lines:
                line = line.strip()
                if line and not line.startswith('#'):
                    if 'PASSWORD' in line.upper() or 'SECRET' in line.upper() or 'TOKEN' in line.upper():
                        key = line.split('=')[0] if '=' in line else line
                        print(f"[CONFIG]   {key}=***")
                    elif 'USERNAME' in line.upper():
                        parts = line.split('=', 1)
                        if len(parts) == 2:
                            print(f"[CONFIG]   {parts[0]}={parts[1]}")
                        else:
                            print(f"[CONFIG]   {line}")
                    else:
                        print(f"[CONFIG]   {line}")
    except Exception as e:
        print(f"[CONFIG] Error reading .env file: {e}")
