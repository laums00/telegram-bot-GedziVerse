import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Основные настройки
    API_TOKEN = os.getenv("API_TOKEN", "")
    
    # ID администраторов
    ADMIN_IDS = [int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()]
    
    # Настройки RCON
    RCON_HOST = os.getenv("RCON_HOST", "localhost")
    RCON_PORT = int(os.getenv("RCON_PORT", 25575))
    RCON_PASSWORD = os.getenv("RCON_PASSWORD", "")
    
    # Настройки базы данных
    DB_NAME = os.getenv("DB_NAME", "bot_database.db")
    
    # Настройки Telegram канала
    TELEGRAM_CHANNEL = "@empiregodzill"
    TELEGRAM_CHANNEL_ID = int(os.getenv("TELEGRAM_CHANNEL_ID", -1002611756063))
    TELEGRAM_CHANNEL_LINK = "https://t.me/empiregodzill"
    
    # Максимальное количество попыток получения вайтлиста
    MAX_WHITELIST_ATTEMPTS = int(os.getenv("MAX_WHITELIST_ATTEMPTS", 3))
    
    # Минимальный возраст (оставим для совместимости)
    MIN_AGE = 12
    
    @classmethod
    def validate(cls):
        """Проверка конфигурации"""
        errors = []
        
        if not cls.API_TOKEN:
            errors.append("API_TOKEN не установлен в .env файле")
        
        if not cls.ADMIN_IDS:
            errors.append("ADMIN_IDS не установлены в .env файле")
        
        if not cls.TELEGRAM_CHANNEL_ID:
            errors.append("TELEGRAM_CHANNEL_ID не установлен в .env файле")
        
        if errors:
            raise ValueError("Ошибки конфигурации:\n" + "\n".join(errors))
        
        return True
    
    @classmethod
    def is_admin(cls, user_id: int) -> bool:
        """Проверка, является ли пользователь администратором"""
        return user_id in cls.ADMIN_IDS