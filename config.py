import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # GreenAPI credentials
    GREEN_API_INSTANCE_ID = os.getenv('GREEN_API_INSTANCE_ID', '')
    GREEN_API_TOKEN = os.getenv('GREEN_API_TOKEN', '')

    # Bot configuration
    BOT_NUMBER = os.getenv('BOT_NUMBER', '')

    # Admin configuration
    ADMIN_NUMBER = os.getenv('ADMIN_NUMBER', '')

    # Redis configuration
    REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379')

    # Deal confirmation settings
    AUTO_CONFIRM_DEALS = os.getenv('AUTO_CONFIRM_DEALS', 'false').lower() == 'true'


# Создаем экземпляр конфигурации
config = Config()