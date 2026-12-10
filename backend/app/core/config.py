from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="NOVA_",
        env_file=".env",
        extra="ignore",
    )

    env: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000
    db_path: str = "./nova.db"
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_enabled: bool = False
    simulator_mode: bool = True
    admin_bootstrap_token: str = "nova-dev-bootstrap-token"
    rate_limit_per_minute: int = 120
    gemini_api_key: str = ""


settings = Settings()

