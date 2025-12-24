import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from database import db

logger = logging.getLogger(__name__)

class UserManager:
    def __init__(self):
        self.max_whitelist_attempts = 1  # Максимум 3 попытки получения вайтлиста
    
    def check_user_ban_status(self, telegram_id: int) -> tuple[bool, Optional[str]]:
        """Проверяет, заблокирован ли пользователь"""
        try:
            # Используем метод из базы данных
            if db.is_user_banned(telegram_id):
                user_info = db.get_user_info(telegram_id)
                if user_info:
                    ban_reason = user_info.get('ban_reason', 'Не указана')
                    banned_until = user_info.get('banned_until')
                    
                    # Проверяем срок бана, если он установлен
                    if banned_until:
                        try:
                            banned_until_dt = datetime.strptime(banned_until, '%Y-%m-%d %H:%M:%S')
                            if datetime.now() > banned_until_dt:
                                # Срок бана истек, разбаниваем
                                self.unban_user(telegram_id)
                                return False, None
                        except:
                            pass  # Если не удалось распарсить дату, считаем бан бессрочным
                    
                    return True, ban_reason
            
            return False, None
            
        except Exception as e:
            logger.error(f"Ошибка при проверке статуса бана пользователя {telegram_id}: {e}")
            return False, None
    
    def check_whitelist_limit(self, telegram_id: int) -> tuple[bool, int, int]:
        """Проверяет лимит попыток получения вайтлиста"""
        try:
            # Получаем статистику пользователя
            stats = db.get_user_whitelist_stats(telegram_id)
            
            total_attempts = stats.get('total_whitelist_requests', 0)
            can_submit = total_attempts < self.max_whitelist_attempts
            remaining = max(0, self.max_whitelist_attempts - total_attempts)
            
            return can_submit, total_attempts, remaining
            
        except Exception as e:
            logger.error(f"Ошибка при проверке лимита вайтлиста для {telegram_id}: {e}")
            return False, 0, 0
    
    def ban_user(self, telegram_id: int, reason: str = "", duration_days: int = 0) -> bool:
        """Блокирует пользователя"""
        try:
            # Определяем дату окончания бана
            until = None
            if duration_days > 0:
                until = (datetime.now() + timedelta(days=duration_days)).strftime('%Y-%m-%d %H:%M:%S')
            
            # Баним через базу данных
            db.ban_user(telegram_id, reason, until)
            
            # Логируем действие
            db.log_admin_action(None, "user_ban", 
                              f"Пользователь {telegram_id} заблокирован. Причина: {reason}")
            
            logger.info(f"Пользователь {telegram_id} заблокирован. Причина: {reason}")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при блокировке пользователя {telegram_id}: {e}")
            return False
    
    def unban_user(self, telegram_id: int) -> bool:
        """Разблокирует пользователя"""
        try:
            # Разбаниваем через базу данных
            db.unban_user(telegram_id)
            
            # Логируем действие
            db.log_admin_action(None, "user_unban", 
                              f"Пользователь {telegram_id} разблокирован")
            
            logger.info(f"Пользователь {telegram_id} разблокирован")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при разблокировке пользователя {telegram_id}: {e}")
            return False
    
    def _get_ban_until(self, duration_days: int) -> Optional[str]:
        """Возвращает дату окончания бана"""
        if duration_days <= 0:
            return None  # Перманентный бан
        
        ban_until = datetime.now() + timedelta(days=duration_days)
        return ban_until.strftime('%Y-%m-%d %H:%M:%S')
    
    def get_banned_users(self) -> List[Dict[str, Any]]:
        """Получает список заблокированных пользователей"""
        try:
            return db.get_banned_users()
        except Exception as e:
            logger.error(f"Ошибка при получении списка заблокированных пользователей: {e}")
            return []
    
    def get_user_info(self, telegram_id: int) -> Optional[Dict[str, Any]]:
        """Получает информацию о пользователе"""
        try:
            return db.get_user_info(telegram_id)
        except Exception as e:
            logger.error(f"Ошибка при получении информации о пользователе {telegram_id}: {e}")
            return None

# Глобальный экземпляр
user_manager = UserManager()