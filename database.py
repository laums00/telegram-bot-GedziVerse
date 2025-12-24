import sqlite3
import logging
from datetime import datetime
from typing import Optional, Dict, List, Any
import os

logger = logging.getLogger(__name__)

class Database:
    def __init__(self, db_name: str = "bot_database.db"):
        self.db_name = db_name
        self.init_database()
    
    def get_connection(self):
        """Создает подключение к базе данных"""
        conn = sqlite3.connect(self.db_name, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn
    
    def init_database(self):
        """Инициализация базы данных и создание таблиц"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                # Таблица пользователей
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        telegram_id INTEGER UNIQUE NOT NULL,
                        username TEXT,
                        first_name TEXT,
                        last_name TEXT,
                        is_banned BOOLEAN DEFAULT 0,
                        ban_reason TEXT,
                        banned_at TIMESTAMP,
                        banned_until TIMESTAMP,
                        unbanned_at TIMESTAMP,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
                
                # Таблица запросов вайтлиста
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS whitelist_requests (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL,
                        nickname TEXT NOT NULL,
                        status TEXT NOT NULL,
                        message TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
                    )
                ''')
                
                # Таблица логов действий
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS activity_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER,
                        action TEXT,
                        details TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
                    )
                ''')
                
                # Таблица логов администраторов
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS admin_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        admin_id INTEGER NOT NULL,
                        action_type TEXT NOT NULL,
                        description TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
                
                # Индексы для улучшения производительности
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_users_telegram_id ON users(telegram_id)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_users_is_banned ON users(is_banned)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_whitelist_user_id ON whitelist_requests(user_id)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_whitelist_status ON whitelist_requests(status)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_whitelist_nickname ON whitelist_requests(nickname)')
                
                conn.commit()
                logger.info("База данных инициализирована")
                
        except Exception as e:
            logger.error(f"Ошибка при инициализации базы данных: {e}")
            raise
    
    def add_or_update_user(self, telegram_id: int, username: str = None, 
                          first_name: str = None, last_name: str = None) -> int:
        """Добавляет или обновляет пользователя в базе данных"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                # Проверяем, существует ли пользователь
                cursor.execute('SELECT id FROM users WHERE telegram_id = ?', (telegram_id,))
                user = cursor.fetchone()
                
                if user:
                    # Обновляем существующего пользователя
                    cursor.execute('''
                        UPDATE users 
                        SET username = ?, first_name = ?, last_name = ?, last_activity = CURRENT_TIMESTAMP
                        WHERE telegram_id = ?
                    ''', (username, first_name, last_name, telegram_id))
                    user_id = user[0]
                else:
                    # Добавляем нового пользователя
                    cursor.execute('''
                        INSERT INTO users (telegram_id, username, first_name, last_name)
                        VALUES (?, ?, ?, ?)
                    ''', (telegram_id, username, first_name, last_name))
                    user_id = cursor.lastrowid
                
                conn.commit()
                return user_id
                
        except Exception as e:
            logger.error(f"Ошибка при добавлении/обновлении пользователя {telegram_id}: {e}")
            return None
    
    def save_whitelist_request(self, user_id: int, nickname: str, status: str, message: str = "") -> Optional[int]:
        """Сохраняет запрос на добавление в вайтлист"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                # Сохраняем запрос
                cursor.execute('''
                    INSERT INTO whitelist_requests (user_id, nickname, status, message)
                    VALUES (?, ?, ?, ?)
                ''', (user_id, nickname, status, message))
                
                request_id = cursor.lastrowid
                conn.commit()
                
                logger.info(f"Запрос вайтлиста {request_id} сохранен для пользователя {user_id}")
                return request_id
                
        except Exception as e:
            logger.error(f"Ошибка при сохранении запроса вайтлиста: {e}")
            return None
    
    def get_user_whitelist_stats(self, telegram_id: int) -> Dict[str, Any]:
        """Получает статистику вайтлиста пользователя"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                # Находим user_id пользователя
                cursor.execute('SELECT id FROM users WHERE telegram_id = ?', (telegram_id,))
                user = cursor.fetchone()
                
                if not user:
                    return {}
                
                user_id = user[0]
                
                # Получаем статистику
                cursor.execute('''
                    SELECT 
                        COUNT(*) as total_whitelist_requests,
                        SUM(CASE WHEN status = 'added' OR status = 'success' THEN 1 ELSE 0 END) as successful,
                        SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed,
                        SUM(CASE WHEN status = 'already_in_whitelist' THEN 1 ELSE 0 END) as already_in_whitelist
                    FROM whitelist_requests 
                    WHERE user_id = ?
                ''', (user_id,))
                
                row = cursor.fetchone()
                result = {
                    'total_whitelist_requests': row[0] if row and row[0] else 0,
                    'successful': row[1] if row and row[1] else 0,
                    'failed': row[2] if row and row[2] else 0,
                    'already_in_whitelist': row[3] if row and row[3] else 0
                }
                
                return result
                
        except Exception as e:
            logger.error(f"Ошибка при получении статистики вайтлиста: {e}")
            return {}
    
    def get_user_stats(self, telegram_id: int) -> Dict[str, Any]:
        """Получает статистику пользователя (совместимость со старой версией)"""
        # Перенаправляем на новую функцию
        return self.get_user_whitelist_stats(telegram_id)
    
    def get_user_whitelist_requests(self, telegram_id: int) -> List[Dict[str, Any]]:
        """Получает все запросы вайтлиста пользователя"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                # Находим user_id пользователя
                cursor.execute('SELECT id FROM users WHERE telegram_id = ?', (telegram_id,))
                user = cursor.fetchone()
                
                if not user:
                    return []
                
                user_id = user[0]
                
                # Получаем запросы
                cursor.execute('''
                    SELECT * FROM whitelist_requests 
                    WHERE user_id = ?
                    ORDER BY created_at DESC
                ''', (user_id,))
                
                return [dict(row) for row in cursor.fetchall()]
                
        except Exception as e:
            logger.error(f"Ошибка при получении запросов вайтлиста: {e}")
            return []
    
    def get_whitelist_requests_by_status(self, status: str = None) -> List[Dict[str, Any]]:
        """Получает все запросы вайтлиста (для администратора)"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                if status:
                    cursor.execute('''
                        SELECT w.*, u.telegram_id, u.username, u.first_name
                        FROM whitelist_requests w
                        JOIN users u ON w.user_id = u.id
                        WHERE w.status = ?
                        ORDER BY w.created_at DESC
                    ''', (status,))
                else:
                    cursor.execute('''
                        SELECT w.*, u.telegram_id, u.username, u.first_name
                        FROM whitelist_requests w
                        JOIN users u ON w.user_id = u.id
                        ORDER BY w.created_at DESC
                    ''')
                
                return [dict(row) for row in cursor.fetchall()]
                
        except Exception as e:
            logger.error(f"Ошибка при получении запросов вайтлиста: {e}")
            return []
    
    def update_whitelist_request_status(self, request_id: int, status: str, message: str = ""):
        """Обновляет статус запроса вайтлиста"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE whitelist_requests 
                    SET status = ?, message = ?
                    WHERE id = ?
                ''', (status, message, request_id))
                conn.commit()
                logger.info(f"Статус запроса вайтлиста {request_id} изменен на {status}")
                
        except Exception as e:
            logger.error(f"Ошибка при обновлении статуса запроса вайтлиста: {e}")
    
    def ban_user(self, telegram_id: int, reason: str, until: str = None):
        """Блокирует пользователя"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                if until:
                    cursor.execute('''
                        UPDATE users 
                        SET is_banned = 1, ban_reason = ?, banned_at = CURRENT_TIMESTAMP,
                            banned_until = ?
                        WHERE telegram_id = ?
                    ''', (reason, until, telegram_id))
                else:
                    cursor.execute('''
                        UPDATE users 
                        SET is_banned = 1, ban_reason = ?, banned_at = CURRENT_TIMESTAMP,
                            banned_until = NULL
                        WHERE telegram_id = ?
                    ''', (reason, telegram_id))
                
                conn.commit()
                logger.info(f"Пользователь {telegram_id} заблокирован. Причина: {reason}")
                
        except Exception as e:
            logger.error(f"Ошибка при блокировке пользователя {telegram_id}: {e}")
    
    def unban_user(self, telegram_id: int):
        """Разблокирует пользователя"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE users 
                    SET is_banned = 0, unbanned_at = CURRENT_TIMESTAMP,
                        banned_until = NULL, ban_reason = NULL
                    WHERE telegram_id = ?
                ''', (telegram_id,))
                conn.commit()
                logger.info(f"Пользователь {telegram_id} разблокирован")
                
        except Exception as e:
            logger.error(f"Ошибка при разблокировке пользователя {telegram_id}: {e}")
    
    def get_banned_users(self) -> List[Dict[str, Any]]:
        """Получает список заблокированных пользователей"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT telegram_id, username, first_name, last_name,
                           ban_reason, banned_at, banned_until
                    FROM users 
                    WHERE is_banned = 1
                    ORDER BY banned_at DESC
                ''')
                
                return [dict(row) for row in cursor.fetchall()]
                
        except Exception as e:
            logger.error(f"Ошибка при получении списка заблокированных пользователей: {e}")
            return []
    
    def is_user_banned(self, telegram_id: int) -> bool:
        """Проверяет, заблокирован ли пользователь"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT is_banned FROM users 
                    WHERE telegram_id = ?
                ''', (telegram_id,))
                
                row = cursor.fetchone()
                return bool(row and row['is_banned'])
                
        except Exception as e:
            logger.error(f"Ошибка при проверке бана пользователя {telegram_id}: {e}")
            return False
    
    def get_user_info(self, telegram_id: int) -> Optional[Dict[str, Any]]:
        """Получает информацию о пользователе"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM users 
                    WHERE telegram_id = ?
                ''', (telegram_id,))
                
                row = cursor.fetchone()
                if row:
                    return dict(row)
                return None
                
        except Exception as e:
            logger.error(f"Ошибка при получении информации о пользователе {telegram_id}: {e}")
            return None
    
    def log_activity(self, user_id: Optional[int], action: str, details: str = ''):
        """Логирует действия пользователя"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO activity_logs (user_id, action, details)
                    VALUES (?, ?, ?)
                ''', (user_id, action, details))
                conn.commit()
                
        except Exception as e:
            logger.error(f"Ошибка при логировании действия: {e}")
    
    def log_admin_action(self, admin_id: int, action_type: str, description: str):
        """Логирует действия администратора"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO admin_logs (admin_id, action_type, description)
                    VALUES (?, ?, ?)
                ''', (admin_id, action_type, description))
                conn.commit()
                
        except Exception as e:
            logger.error(f"Ошибка при логировании действия администратора: {e}")
    
    def backup_database(self, backup_path: str = None):
        """Создает резервную копию базы данных"""
        try:
            import shutil
            import os
            
            if backup_path is None:
                backup_dir = "backups"
                os.makedirs(backup_dir, exist_ok=True)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                backup_path = f"{backup_dir}/bot_db_backup_{timestamp}.db"
            
            shutil.copy2(self.db_name, backup_path)
            logger.info(f"Создана резервная копия базы данных: {backup_path}")
            return backup_path
            
        except Exception as e:
            logger.error(f"Ошибка при создании резервной копии: {e}")
            return None

# Глобальный экземпляр базы данных
db = Database()