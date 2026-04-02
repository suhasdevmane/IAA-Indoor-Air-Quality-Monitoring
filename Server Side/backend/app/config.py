"""Application configuration — reads from environment / .env file."""

from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # MySQL
    DATABASE_URL: Optional[str] = None
    MYSQLHOST: Optional[str] = None
    MYSQLPORT: Optional[int] = None
    MYSQLUSER: Optional[str] = None
    MYSQLPASSWORD: Optional[str] = None
    MYSQLDATABASE: Optional[str] = None

    # MQTT
    MQTT_BROKER_HOST: str = "mosquitto"
    MQTT_BROKER_PORT: int = 1883
    MQTT_TOPIC_PREFIX: str = "sensors/homes"

    # Auth
    SECRET_KEY: str = "changeme-secret-key-for-jwt-2026"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 1 day

    # Mould risk thresholds (UK standards)
    MOULD_RISK_RH_WARNING: float = 65.0
    MOULD_RISK_RH_HIGH: float = 75.0
    MOULD_RISK_RH_CRITICAL: float = 85.0
    CO2_WARNING: float = 1000.0
    CO2_HIGH: float = 1500.0
    CO2_CRITICAL: float = 2000.0
    TEMP_LOW_WARNING: float = 16.0
    TEMP_LOW_CRITICAL: float = 12.0

    def model_post_init(self, __context: object) -> None:
        if self.DATABASE_URL:
            return

        host = self.MYSQLHOST or "mysql"
        port = self.MYSQLPORT or 3306
        user = self.MYSQLUSER or "iaa_app"
        password = self.MYSQLPASSWORD or "changeme_app_2026"
        database = self.MYSQLDATABASE or "iaa_sensor_db"
        self.DATABASE_URL = f"mysql+aiomysql://{user}:{password}@{host}:{port}/{database}"

    class Config:
        env_file = ".env"
        extra = "ignore"  # Allow extra env vars (MYSQL_ROOT_PASSWORD, API_HOST, etc.)


settings = Settings()
