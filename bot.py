import telebot
import logging
from datetime import datetime
import os
import re
from typing import Optional, Dict, List, Any

# Импорт наших модулей
from config import Config
from database import db
from user_manager import user_manager
from simple_checker import init_checker
from texts import (
    WELCOME_TEXT,
    PROFILE_TEXT,
    RULES_TEXT,
    ABOUT_TEXT,
    SETI_TEXT,
    DISCORD,
    INST_TEXT,
    ZAPRET,
    ZAPOLNIL_TEXT,
    ERROR_MESSAGES,
    SUCCESS_MESSAGES
)

# --- НАСТРОЙКА ЛОГГИРОВАНИЯ ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f"bot_log_{datetime.now().strftime('%Y%m%d')}.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Валидация конфигурации
try:
    Config.validate()
except ValueError as e:
    logger.error(str(e))
    exit(1)

# --- ИНИЦИАЛИЗАЦИЯ БОТА И ПРОВЕРЩИКА RCON ---
bot = telebot.TeleBot(Config.API_TOKEN)

# Инициализация проверщика RCON
try:
    checker = init_checker(Config.RCON_HOST, Config.RCON_PORT, Config.RCON_PASSWORD)
    if checker and checker.rcon_enabled:
        logger.info(f"RCON подключен: {Config.RCON_HOST}:{Config.RCON_PORT}")
    else:
        logger.warning("RCON не настроен или отключен")
except Exception as e:
    logger.error(f"Ошибка при инициализации проверщика RCON: {e}")
    checker = None

# --- СОСТОЯНИЯ ПОЛЬЗОВАТЕЛЕЙ ---
user_states = {}  # Для хранения состояний (ввод никнейма)
admin_states = {}  # Для хранения состояний администраторов

# --- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ---
def check_subscription(user_id):
    """Проверяет подписку на канал"""
    try:
        logger.info(f"Проверка подписки пользователя {user_id} на канал @empiregodzill")
        
        member = bot.get_chat_member(Config.TELEGRAM_CHANNEL_ID, user_id)
        
        # Статусы, которые означают подписку
        valid_statuses = ['member', 'administrator', 'creator']
        is_subscribed = member.status in valid_statuses
        
        logger.info(f"Статус пользователя {user_id}: {member.status}, подписан: {is_subscribed}")
        
        return is_subscribed
        
    except telebot.apihelper.ApiTelegramException as e:
        error_message = str(e)
        
        if "user not found" in error_message or "user is not a member" in error_message:
            logger.info(f"Пользователь {user_id} не является участником канала")
            return False
        elif "chat not found" in error_message:
            logger.error(f"Канал не найден! ID: {Config.TELEGRAM_CHANNEL_ID}")
            logger.error("Убедитесь, что бот добавлен в канал как администратор")
            return False
        else:
            logger.error(f"Ошибка API при проверке подписки: {e}")
            return False
    except Exception as e:
        logger.error(f"Общая ошибка при проверке подписки пользователя {user_id}: {e}")
        return False

def check_bot_in_channel():
    """Проверяет, добавлен ли бот в канал"""
    try:
        me = bot.get_me()
        logger.info(f"Проверка бота @{me.username} (ID: {me.id}) в канале...")
        
        member = bot.get_chat_member(Config.TELEGRAM_CHANNEL_ID, me.id)
        
        logger.info(f"Бот в канале. Статус: {member.status}")
        
        if member.status in ['member', 'administrator', 'creator']:
            return True, f"Бот в канале, статус: {member.status}"
        else:
            return False, f"У бота недостаточно прав. Статус: {member.status}"
            
    except telebot.apihelper.ApiTelegramException as e:
        error_message = str(e)
        
        if "user not found" in error_message or "user is not a member" in error_message:
            return False, "Бот не добавлен в канал"
        elif "chat not found" in error_message:
            return False, "Канал не найден. Проверьте TELEGRAM_CHANNEL_ID"
        else:
            return False, f"Ошибка: {error_message}"
    except Exception as e:
        return False, f"Неизвестная ошибка: {e}"

def add_to_whitelist(chat_id, nickname):
    """Добавляет игрока в вайтлист через RCON"""
    if not checker or not checker.rcon_enabled:
        return False, "RCON не настроен или недоступен"
    
    try:
        return checker._add_to_whitelist(nickname)
    except AttributeError:
        # Пробуем альтернативный метод
        try:
            return checker.add_to_whitelist(nickname)
        except:
            return False, "Функция добавления в вайтлист не найдена"

def remove_from_whitelist(chat_id, nickname):
    """Удаляет игрока из вайтлиста через RCON"""
    if not checker or not checker.rcon_enabled:
        return False, "RCON не настроен или недоступен"
    
    try:
        return checker._remove_from_whitelist(nickname)
    except AttributeError:
        try:
            return checker.remove_from_whitelist(nickname)
        except:
            return False, "Функция удаления из вайтлиста не найдена"

def check_whitelist_status(chat_id, nickname):
    """Проверяет статус игрока в вайтлисте"""
    if not checker or not checker.rcon_enabled:
        return False, "RCON не настроен или недоступен"
    
    try:
        return checker._check_whitelist(nickname)
    except AttributeError:
        try:
            return checker.check_whitelist(nickname)
        except:
            return False, "Функция проверки вайтлиста не найдена"

def get_whitelist(chat_id):
    """Получает весь список вайтлиста"""
    if not checker or not checker.rcon_enabled:
        return False, "RCON не настроен или недоступен"
    
    try:
        return checker._get_whitelist()
    except AttributeError:
        try:
            return checker.get_whitelist()
        except:
            return False, "Функция получения вайтлиста не найдена"

# --- КЛАВИАТУРЫ ---
def get_main_keyboard():
    """Основная клавиатура"""
    keyboard = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(telebot.types.KeyboardButton("🎮 Получить вайтлист"))
    keyboard.add(telebot.types.KeyboardButton("📃 Правила"))
    keyboard.add(telebot.types.KeyboardButton("🌌 О сервере"))
    keyboard.add(telebot.types.KeyboardButton("🛒 Магазин"))
    keyboard.add(telebot.types.KeyboardButton("🛜 Соцсети"))
    keyboard.add(telebot.types.KeyboardButton("🪩 Дискорд"))
    return keyboard

def get_profile_keyboard():
    """Клавиатура профиля"""
    keyboard = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(telebot.types.KeyboardButton("📊 Моя статистика"))
    keyboard.add(telebot.types.KeyboardButton("🏠 Главное меню"))
    return keyboard

def get_subscription_keyboard():
    """Клавиатура для проверки подписки"""
    keyboard = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(telebot.types.KeyboardButton("✅ Я подписался"))
    keyboard.add(telebot.types.KeyboardButton("🏠 Главное меню"))
    return keyboard

def get_admin_keyboard():
    """Клавиатура администратора"""
    keyboard = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(telebot.types.KeyboardButton("🔧 Управление вайтлистом"))
    keyboard.add(telebot.types.KeyboardButton("📋 Показать вайтлист"))
    keyboard.add(telebot.types.KeyboardButton("👤 Поиск пользователя"))
    keyboard.add(telebot.types.KeyboardButton("📊 Статистика"))
    keyboard.add(telebot.types.KeyboardButton("🚫 Управление банами"))
    keyboard.add(telebot.types.KeyboardButton("🏠 Главное меню"))
    return keyboard

def get_whitelist_management_keyboard():
    """Клавиатура управления вайтлистом"""
    keyboard = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(telebot.types.KeyboardButton("➕ Добавить в вайтлист"))
    keyboard.add(telebot.types.KeyboardButton("➖ Удалить из вайтлиста"))
    keyboard.add(telebot.types.KeyboardButton("📋 Показать весь вайтлист"))
    keyboard.add(telebot.types.KeyboardButton("🔍 Проверить игрока"))
    keyboard.add(telebot.types.KeyboardButton("🔙 Назад в админку"))
    return keyboard

def get_ban_management_keyboard():
    """Клавиатура управления банами"""
    keyboard = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(telebot.types.KeyboardButton("🚫 Забанить пользователя"))
    keyboard.add(telebot.types.KeyboardButton("🔓 Разбанить пользователя"))
    keyboard.add(telebot.types.KeyboardButton("📋 Список банов"))
    keyboard.add(telebot.types.KeyboardButton("🔙 Назад в админку"))
    return keyboard

def get_back_to_admin_keyboard():
    """Кнопка возврата в админку"""
    keyboard = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(telebot.types.KeyboardButton("🔙 Назад в админку"))
    return keyboard

# --- ОБРАБОТЧИКИ КОМАНД ---
@bot.message_handler(commands=['start', 'help'])
def welcome(message):
    """Команда /start"""
    chat_id = message.chat.id
    user = message.from_user
    
    # Проверка бана
    is_banned, ban_reason = user_manager.check_user_ban_status(user.id)
    if is_banned:
        bot.send_message(
            chat_id,
            f"🚫 Вы заблокированы в боте!\n\nПричина: {ban_reason}"
        )
        return
    
    # Сохранение пользователя
    db.add_or_update_user(
        telegram_id=user.id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name
    )
    
    logger.info(f"Пользователь {user.first_name} (ID: {user.id}) запустил бота")
    bot.send_message(chat_id, WELCOME_TEXT, reply_markup=get_main_keyboard())

@bot.message_handler(commands=['profile'])
def profile_command(message):
    """Команда /profile"""
    chat_id = message.chat.id
    user = message.from_user
    
    is_banned, ban_reason = user_manager.check_user_ban_status(user.id)
    if is_banned:
        bot.send_message(
            chat_id,
            f"🚫 Вы заблокированы в боте!\n\nПричина: {ban_reason}"
        )
        return
    
    db.add_or_update_user(
        telegram_id=user.id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name
    )
    
    bot.send_message(chat_id, PROFILE_TEXT, reply_markup=get_profile_keyboard())

@bot.message_handler(commands=['admin'])
def admin_command(message):
    """Команда /admin"""
    chat_id = message.chat.id
    user = message.from_user
    
    if not Config.is_admin(user.id):
        bot.send_message(chat_id, ERROR_MESSAGES.get("no_permission", "Нет прав"))
        return
    
    bot.send_message(
        chat_id,
        "🔧 Панель администратора\n\nВыберите действие:",
        reply_markup=get_admin_keyboard()
    )

@bot.message_handler(commands=['stats'])
def stats_command(message):
    """Команда /stats"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if not Config.is_admin(user_id):
        bot.send_message(chat_id, ERROR_MESSAGES.get("no_permission", "Нет прав"))
        return
    
    try:
        with db.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('SELECT COUNT(*) FROM users')
            total_users = cursor.fetchone()[0]
            
            cursor.execute('SELECT COUNT(*) FROM users WHERE is_banned = 1')
            banned_users = cursor.fetchone()[0]
            
            cursor.execute('SELECT COUNT(*) FROM whitelist_requests')
            total_requests = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM whitelist_requests WHERE status = 'added'")
            successful_requests = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM whitelist_requests WHERE status = 'failed'")
            failed_requests = cursor.fetchone()[0]
            
            response = "📊 Статистика бота:\n\n"
            response += f"👥 Всего пользователей: {total_users}\n"
            response += f"🚫 Заблокировано: {banned_users}\n"
            response += f"📋 Запросов вайтлиста: {total_requests}\n"
            response += f"✅ Успешно: {successful_requests}\n"
            response += f"❌ Ошибок: {failed_requests}\n"
            
            bot.send_message(chat_id, response)
            
    except Exception as e:
        logger.error(f"Ошибка при получении статистики: {e}")
        bot.send_message(chat_id, "❌ Ошибка при получении статистики")

# --- ФУНКЦИЯ ДЛЯ ОБРАБОТКИ НИКНЕЙМА ---
def process_nickname(chat_id, user_id, nickname):
    """Обрабатывает введенный никнейм"""
    nickname = nickname.strip()
    
    if not nickname:
        bot.send_message(chat_id, "❌ Никнейм не может быть пустым. Введите ваш Minecraft никнейм:")
        return
    
    if len(nickname) < 3 or len(nickname) > 16:
        bot.send_message(chat_id, "❌ Никнейм должен быть от 3 до 16 символов. Введите другой никнейм:")
        return
    
    if not re.match(r'^[a-zA-Z0-9_]+$', nickname):
        bot.send_message(
            chat_id,
            "❌ Никнейм может содержать только буквы (a-z, A-Z), цифры (0-9) и символ подчеркивания (_).\nВведите другой никнейм:"
        )
        return
    
    # Сохраняем никнейм в состоянии
    if user_id in user_states:
        user_states[user_id]["nickname"] = nickname
    
    # Проверяем вайтлист
    success, message = check_whitelist_status(chat_id, nickname)
    
    if success and "уже в вайтлисте" in message.lower():
        # Игрок уже в вайтлисте
        bot.send_message(
            chat_id,
            f"✅ Игрок {nickname} уже есть в вайтлисте!\n\n{INST_TEXT}",
            reply_markup=get_main_keyboard()
        )
        
        # Сохраняем в базу данных
        try:
            db_user_id = user_states[user_id].get("db_user_id")
            if db_user_id:
                db.save_whitelist_request(db_user_id, nickname, "already_in_whitelist", "Уже в вайтлисте")
        except Exception as e:
            logger.error(f"Ошибка при сохранении запроса: {e}")
        
        # Очищаем состояние
        if user_id in user_states:
            del user_states[user_id]
        return
    
    # Пытаемся добавить в вайтлист
    success, message = add_to_whitelist(chat_id, nickname)
    
    if success:
        # Успешно добавлено
        bot.send_message(
            chat_id,
            f"🎉 Поздравляем!\n\nИгрок {nickname} успешно добавлен в вайтлист!\n\n{INST_TEXT}",
            reply_markup=get_main_keyboard()
        )
        
        # Сохраняем в базу данных
        try:
            db_user_id = user_states[user_id].get("db_user_id")
            if db_user_id:
                db.save_whitelist_request(db_user_id, nickname, "added", "Успешно добавлен")
        except Exception as e:
            logger.error(f"Ошибка при сохранении запроса: {e}")
    else:
        # Ошибка добавления
        bot.send_message(
            chat_id,
            f"😔 Не удалось добавить в вайтлист\n\nОшибка: {message}\n\nПожалуйста, попробуйте позже или обратитесь к администратору.",
            reply_markup=get_main_keyboard()
        )
        
        # Сохраняем в базу данных
        try:
            db_user_id = user_states[user_id].get("db_user_id")
            if db_user_id:
                db.save_whitelist_request(db_user_id, nickname, "failed", message)
        except Exception as e:
            logger.error(f"Ошибка при сохранении запроса: {e}")
    
    # Очищаем состояние
    if user_id in user_states:
        del user_states[user_id]

# --- ОСНОВНОЙ ОБРАБОТЧИК СООБЩЕНИЙ ---
@bot.message_handler(func=lambda message: True)
def echo_message(message):
    """Обработчик всех сообщений"""
    chat_id = message.chat.id
    text = message.text
    user = message.from_user
    user_id = user.id
    
    # Проверка бана
    is_banned, ban_reason = user_manager.check_user_ban_status(user_id)
    if is_banned and text not in ["🏠 Главное меню", "🔙 Назад в админку", "🔙 В главное меню"]:
        bot.send_message(
            chat_id,
            f"🚫 Вы заблокированы в боте!\n\nПричина: {ban_reason}"
        )
        return
    
    logger.info(f"Сообщение от {user.first_name} (ID: {user_id}): {text}")
    
    # Проверка состояния пользователя
    if user_id in user_states:
        state = user_states[user_id]
        
        if state["state"] == "checking_subscription" and text == "✅ Я подписался":
            if check_subscription(user_id):
                bot.send_message(
                    chat_id,
                    "✅ Вы подписаны на наш канал!\n\nТеперь введите ваш Minecraft никнейм:",
                    reply_markup=telebot.types.ReplyKeyboardRemove()
                )
                user_states[user_id]["state"] = "awaiting_nickname"
            else:
                bot.send_message(
                    chat_id,
                    f"❌ Вы еще не подписаны на канал!\n\nПожалуйста, подпишитесь: {Config.TELEGRAM_CHANNEL_LINK}\nЗатем нажмите '✅ Я подписался'",
                    reply_markup=get_subscription_keyboard()
                )
            return
        
        elif state["state"] == "awaiting_nickname":
            # Обрабатываем никнейм
            process_nickname(chat_id, user_id, text)
            return
    
    # Обработка основных команд
    if text == "🎮 Получить вайтлист":
        # Проверяем лимит
        can_submit, total_attempts, remaining = user_manager.check_whitelist_limit(user_id)
        
        if not can_submit:
            bot.send_message(
                chat_id,
                f"⚠️ Лимит попыток исчерпан!\n\nВы уже использовали {total_attempts} попыток.\nМаксимум: {Config.MAX_WHITELIST_ATTEMPTS} на пользователя.",
                reply_markup=get_main_keyboard()
            )
            return
        
        # Сохраняем пользователя
        db_user_id = db.add_or_update_user(
            telegram_id=user_id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name
        )
        
        # Проверяем подписку
        if check_subscription(user_id):
            bot.send_message(
                chat_id,
                f"✅ Вы подписаны на наш канал!\n\nОсталось попыток: {remaining}\nТеперь введите ваш Minecraft никнейм:",
                reply_markup=telebot.types.ReplyKeyboardRemove()
            )
            user_states[user_id] = {
                "state": "awaiting_nickname", 
                "db_user_id": db_user_id,
                "chat_id": chat_id
            }
        else:
            bot.send_message(
                chat_id,
                f"📢 Для получения вайтлиста необходимо подписаться на наш канал!\n\nКанал: {Config.TELEGRAM_CHANNEL}\nСсылка: {Config.TELEGRAM_CHANNEL_LINK}\n\nОсталось попыток: {remaining}\nПосле подписки нажмите кнопку '✅ Я подписался':",
                reply_markup=get_subscription_keyboard()
            )
            user_states[user_id] = {
                "state": "checking_subscription", 
                "db_user_id": db_user_id,
                "chat_id": chat_id
            }
    
    elif text == "👤 Мой профиль":
        bot.send_message(chat_id, PROFILE_TEXT, reply_markup=get_profile_keyboard())
    
    elif text == "📊 Моя статистика":
        stats = db.get_user_stats(user_id)
        
        if not stats:
            message_text = "📊 Ваша статистика\n\nУ вас пока нет запросов вайтлиста."
        else:
            message_text = "📊 Ваша статистика\n\n"
            message_text += f"📋 Всего запросов: {stats.get('total_whitelist_requests', 0)}\n"
            message_text += f"✅ Успешно: {stats.get('successful', 0)}\n"
            message_text += f"❌ Неудачно: {stats.get('failed', 0)}\n"
            
            if 'whitelist_attempts' in stats:
                attempts = stats['whitelist_attempts']
                remaining = max(0, Config.MAX_WHITELIST_ATTEMPTS - attempts)
                message_text += f"\n🔄 Использовано попыток: {attempts}/{Config.MAX_WHITELIST_ATTEMPTS}\n"
                message_text += f"📅 Осталось попыток: {remaining}"
        
        bot.send_message(chat_id, message_text, reply_markup=get_profile_keyboard())
    
    elif text == "🏠 Главное меню":
        bot.send_message(chat_id, "Главное меню:", reply_markup=get_main_keyboard())
    
    elif text == "🪩 Дискорд":
        bot.send_message(chat_id, DISCORD, reply_markup=get_main_keyboard())
    
    elif text == "📃 Правила":
        bot.send_message(chat_id, RULES_TEXT)
    
    elif text == "🌌 О сервере":
        bot.send_message(chat_id, ABOUT_TEXT)
    
    elif text == "🛒 Магазин":
        bot.send_message(chat_id, "🛒 Наш магазин: https://gedziverse.easydonate.ru/")
    
    elif text == "🛜 Соцсети":
        bot.send_message(chat_id, SETI_TEXT)
    
    elif text == "Заполнил!":
        keyboard = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
        keyboard.add(telebot.types.KeyboardButton("Меня приняли/на рассмотрении"))
        keyboard.add(telebot.types.KeyboardButton("Меня не приняли"))
        keyboard.add(telebot.types.KeyboardButton("Не работает дискорд"))
        bot.send_message(chat_id, ZAPOLNIL_TEXT, reply_markup=keyboard)
    
    elif text == "Меня приняли/на рассмотрении":
        bot.send_message(chat_id, INST_TEXT, reply_markup=get_main_keyboard())
    
    elif text == "Меня не приняли":
        bot.send_message(chat_id, 'Тогда ты можешь купить проходку в нашем магазинчике!\nhttps://gedziverse.easydonate.ru/Gedziverse', reply_markup=get_main_keyboard())
    
    elif text == "Не работает дискорд":
        bot.send_message(chat_id, ZAPRET, reply_markup=get_main_keyboard())
    
    # Админские команды
    elif text == "🔧 Управление вайтлистом":
        if not Config.is_admin(user_id):
            bot.send_message(chat_id, ERROR_MESSAGES.get("no_permission", "Нет прав"))
            return
        
        bot.send_message(
            chat_id,
            "🔧 Управление вайтлистом\n\nВыберите действие:",
            reply_markup=get_whitelist_management_keyboard()
        )
    
    elif text == "📋 Показать вайтлист":
        if not Config.is_admin(user_id):
            bot.send_message(chat_id, ERROR_MESSAGES.get("no_permission", "Нет прав"))
            return
        
        # Получаем весь вайтлист
        success, result = get_whitelist(chat_id)
        
        if success:
            # Разбиваем результат на список игроков
            if result and isinstance(result, str):
                if "There are" in result and ":" in result:
                    players_str = result.split(":", 1)[1].strip()
                    players = [p.strip() for p in players_str.split(",") if p.strip()]
                else:
                    players = [result.strip()]
                
                if players and players[0]:
                    message_text = "📋 Весь вайтлист сервера:\n\n"
                    for i, player in enumerate(players[:20], 1):  # Показываем первые 20
                        message_text += f"{i}. {player}\n"
                    
                    if len(players) > 20:
                        message_text += f"\n... и еще {len(players) - 20} игроков"
                else:
                    message_text = "📋 Вайтлист пуст"
            else:
                message_text = f"📋 Результат: {result}"
        else:
            message_text = f"❌ Не удалось получить вайтлист: {result}"
        
        bot.send_message(
            chat_id, 
            message_text,
            reply_markup=get_admin_keyboard()
        )
    
    elif text == "➕ Добавить в вайтлист":
        if not Config.is_admin(user_id):
            bot.send_message(chat_id, ERROR_MESSAGES.get("no_permission", "Нет прав"))
            return
        
        msg = bot.send_message(
            chat_id,
            "➕ Добавление в вайтлист\n\nВведите Minecraft никнейм игрока:",
            reply_markup=get_back_to_admin_keyboard()
        )
        bot.register_next_step_handler(msg, process_admin_add_whitelist)
    
    elif text == "➖ Удалить из вайтлиста":
        if not Config.is_admin(user_id):
            bot.send_message(chat_id, ERROR_MESSAGES.get("no_permission", "Нет прав"))
            return
        
        msg = bot.send_message(
            chat_id,
            "➖ Удаление из вайтлиста\n\nВведите Minecraft никнейм игрока:",
            reply_markup=get_back_to_admin_keyboard()
        )
        bot.register_next_step_handler(msg, process_admin_remove_whitelist)
    
    elif text == "🔍 Проверить игрока":
        if not Config.is_admin(user_id):
            bot.send_message(chat_id, ERROR_MESSAGES.get("no_permission", "Нет прав"))
            return
        
        msg = bot.send_message(
            chat_id,
            "🔍 Проверка игрока\n\nВведите Minecraft никнейм игрока:",
            reply_markup=get_back_to_admin_keyboard()
        )
        bot.register_next_step_handler(msg, process_admin_check_whitelist)
    
    elif text == "👤 Поиск пользователя":
        if not Config.is_admin(user_id):
            bot.send_message(chat_id, ERROR_MESSAGES.get("no_permission", "Нет прав"))
            return
        
        msg = bot.send_message(
            chat_id,
            "🔍 Поиск пользователя\n\nВведите Telegram ID пользователя:",
            reply_markup=get_back_to_admin_keyboard()
        )
        bot.register_next_step_handler(msg, process_user_search)
    
    elif text == "📊 Статистика":
        stats_command(message)
    
    elif text == "🚫 Управление банами":
        if not Config.is_admin(user_id):
            bot.send_message(chat_id, ERROR_MESSAGES.get("no_permission", "Нет прав"))
            return
        
        bot.send_message(
            chat_id,
            "🚫 Управление банами\n\nВыберите действие:",
            reply_markup=get_ban_management_keyboard()
        )
    
    elif text == "🚫 Забанить пользователя":
        if not Config.is_admin(user_id):
            bot.send_message(chat_id, ERROR_MESSAGES.get("no_permission", "Нет прав"))
            return
        
        msg = bot.send_message(
            chat_id,
            "🚫 Блокировка пользователя\n\nВведите Telegram ID пользователя для блокировки:",
            reply_markup=get_back_to_admin_keyboard()
        )
        bot.register_next_step_handler(msg, process_ban_user_id)
    
    elif text == "🔓 Разбанить пользователя":
        if not Config.is_admin(user_id):
            bot.send_message(chat_id, ERROR_MESSAGES.get("no_permission", "Нет прав"))
            return
        
        msg = bot.send_message(
            chat_id,
            "🔓 Разблокировка пользователя\n\nВведите Telegram ID пользователя для разблокировки:",
            reply_markup=get_back_to_admin_keyboard()
        )
        bot.register_next_step_handler(msg, process_unban_user_id)
    
    elif text == "📋 Список банов":
        if not Config.is_admin(user_id):
            bot.send_message(chat_id, ERROR_MESSAGES.get("no_permission", "Нет прав"))
            return
        
        banned_users = user_manager.get_banned_users()
        
        if not banned_users:
            bot.send_message(chat_id, "🚫 Нет заблокированных пользователей", reply_markup=get_ban_management_keyboard())
            return
        
        response = "🚫 Заблокированные пользователи:\n\n"
        
        for i, user in enumerate(banned_users, 1):
            username = f"@{user['username']}" if user.get('username') else user.get('first_name', f"ID: {user['telegram_id']}")
            
            response += f"{i}. {username} (ID: {user['telegram_id']})\n"
            response += f"   Причина: {user.get('ban_reason', 'Не указана')}\n"
            
            if user.get('banned_at'):
                response += f"   Дата бана: {user['banned_at']}\n"
            
            if user.get('banned_until'):
                response += f"   Бани до: {user['banned_until']}\n"
            
            response += "\n"
        
        bot.send_message(chat_id, response, reply_markup=get_ban_management_keyboard())
    
    elif text == "🔙 Назад в админку":
        if Config.is_admin(user_id):
            bot.send_message(
                chat_id,
                "🔧 Панель администратора\n\nВыберите действие:",
                reply_markup=get_admin_keyboard()
            )
        else:
            bot.send_message(chat_id, "Главное меню:", reply_markup=get_main_keyboard())
    
    elif text == "🔙 В главное меню":
        bot.send_message(chat_id, "Главное меню:", reply_markup=get_main_keyboard())
    
    else:
        bot.send_message(chat_id, "Выберите действие из меню:", reply_markup=get_main_keyboard())

# --- ФУНКЦИИ ДЛЯ АДМИНИСТРАТОРОВ ---
def process_admin_add_whitelist(message):
    """Добавление в вайтлист администратором"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if not Config.is_admin(user_id):
        return
    
    nickname = message.text.strip()
    
    if not nickname:
        bot.send_message(chat_id, "❌ Никнейм не может быть пустым", reply_markup=get_whitelist_management_keyboard())
        return
    
    # Пытаемся добавить в вайтлист
    success, result = add_to_whitelist(chat_id, nickname)
    
    if success:
        bot.send_message(
            chat_id,
            f"✅ Игрок {nickname} успешно добавлен в вайтлист!",
            reply_markup=get_whitelist_management_keyboard()
        )
        
        # Логируем действие
        try:
            db.log_admin_action(user_id, "whitelist_add", f"Добавил {nickname} в вайтлист")
        except Exception as e:
            logger.error(f"Ошибка при логировании: {e}")
    else:
        bot.send_message(
            chat_id,
            f"❌ Не удалось добавить игрока {nickname} в вайтлист:\n{result}",
            reply_markup=get_whitelist_management_keyboard()
        )

def process_admin_remove_whitelist(message):
    """Удаление из вайтлиста администратором"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if not Config.is_admin(user_id):
        return
    
    nickname = message.text.strip()
    
    if not nickname:
        bot.send_message(chat_id, "❌ Никнейм не может быть пустым", reply_markup=get_whitelist_management_keyboard())
        return
    
    # Пытаемся удалить из вайтлиста
    success, result = remove_from_whitelist(chat_id, nickname)
    
    if success:
        bot.send_message(
            chat_id,
            f"✅ Игрок {nickname} успешно удален из вайтлиста!",
            reply_markup=get_whitelist_management_keyboard()
        )
        
        # Логируем действие
        try:
            db.log_admin_action(user_id, "whitelist_remove", f"Удалил {nickname} из вайтлиста")
        except Exception as e:
            logger.error(f"Ошибка при логировании: {e}")
    else:
        bot.send_message(
            chat_id,
            f"❌ Не удалось удалить игрока {nickname} из вайтлиста:\n{result}",
            reply_markup=get_whitelist_management_keyboard()
        )

def process_admin_check_whitelist(message):
    """Проверка игрока в вайтлисте администратором"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if not Config.is_admin(user_id):
        return
    
    nickname = message.text.strip()
    
    if not nickname:
        bot.send_message(chat_id, "❌ Никнейм не может быть пустым", reply_markup=get_whitelist_management_keyboard())
        return
    
    # Проверяем статус игрока
    success, result = check_whitelist_status(chat_id, nickname)
    
    if success:
        if "уже в вайтлисте" in result.lower():
            status = "✅ В вайтлисте"
        elif "не найден" in result.lower() or "не в вайтлисте" in result.lower():
            status = "❌ Не в вайтлисте"
        else:
            status = result
        
        bot.send_message(
            chat_id,
            f"🔍 Статус игрока {nickname}:\n\n{status}",
            reply_markup=get_whitelist_management_keyboard()
        )
    else:
        bot.send_message(
            chat_id,
            f"❌ Ошибка при проверке игрока {nickname}:\n{result}",
            reply_markup=get_whitelist_management_keyboard()
        )

def process_user_search(message):
    """Поиск пользователя"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if not Config.is_admin(user_id):
        return
    
    try:
        target_id = int(message.text)
        user_info = user_manager.get_user_info(target_id)
        
        if not user_info:
            bot.send_message(chat_id, f"❌ Пользователь с ID {target_id} не найден", reply_markup=get_back_to_admin_keyboard())
            return
        
        response = f"👤 Информация о пользователе\n\n"
        response += f"🆔 ID: {user_info['telegram_id']}\n"
        response += f"👤 Имя: {user_info.get('first_name', 'Не указано')} {user_info.get('last_name', '')}\n"
        response += f"📛 Username: @{user_info.get('username', 'Не указано')}\n"
        response += f"📅 Зарегистрирован: {user_info.get('created_at', 'Неизвестно')}\n"
        response += f"🕒 Последняя активность: {user_info.get('last_activity', 'Неизвестно')}\n\n"
        
        if user_info.get('is_banned'):
            response += f"🚫 ЗАБЛОКИРОВАН\n"
            response += f"Причина: {user_info.get('ban_reason', 'Не указана')}\n"
            response += f"Дата бана: {user_info.get('banned_at', 'Неизвестно')}\n"
            if user_info.get('banned_until'):
                response += f"Бани до: {user_info['banned_until']}\n"
        else:
            response += "✅ Активен\n"
        
        stats = db.get_user_stats(target_id)
        if stats and stats.get('total_whitelist_requests', 0) > 0:
            response += f"\n📊 Статистика вайтлиста:\n"
            response += f"Всего запросов: {stats.get('total_whitelist_requests', 0)}\n"
            response += f"Успешно: {stats.get('successful', 0)}\n"
            response += f"Неудачно: {stats.get('failed', 0)}\n"
        
        bot.send_message(chat_id, response)
        bot.send_message(chat_id, "Для возврата в админку:", reply_markup=get_back_to_admin_keyboard())
        
    except ValueError:
        bot.send_message(chat_id, "❌ Неверный формат ID", reply_markup=get_back_to_admin_keyboard())
    except Exception as e:
        logger.error(f"Ошибка при поиске пользователя: {e}")
        bot.send_message(chat_id, "❌ Ошибка при поиске пользователя", reply_markup=get_back_to_admin_keyboard())

def process_ban_user_id(message):
    """Бан пользователя"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if not Config.is_admin(user_id):
        return
    
    try:
        target_user_id = int(message.text)
        
        msg = bot.send_message(
            chat_id,
            f"🚫 Блокировка пользователя\n\nID пользователя: {target_user_id}\nВведите причину блокировки:",
            reply_markup=get_back_to_admin_keyboard()
        )
        
        admin_states[user_id] = {
            "action": "ban_user",
            "target_user_id": target_user_id
        }
        
        bot.register_next_step_handler(msg, process_ban_reason)
        
    except ValueError:
        bot.send_message(chat_id, "❌ Неверный формат ID", reply_markup=get_back_to_admin_keyboard())

def process_ban_reason(message):
    """Причина бана"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if not Config.is_admin(user_id):
        return
    
    if user_id not in admin_states:
        return
    
    state = admin_states[user_id]
    
    if state["action"] == "ban_user":
        target_user_id = state["target_user_id"]
        reason = message.text.strip() or "Не указана"
        
        if user_manager.ban_user(target_user_id, reason):
            bot.send_message(
                chat_id, 
                f"✅ Пользователь {target_user_id} заблокирован.\nПричина: {reason}",
                reply_markup=get_admin_keyboard()
            )
    
    if user_id in admin_states:
        del admin_states[user_id]

def process_unban_user_id(message):
    """Разбан пользователя"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    if not Config.is_admin(user_id):
        return
    
    try:
        target_user_id = int(message.text)
        
        if user_manager.unban_user(target_user_id):
            bot.send_message(
                chat_id, 
                f"✅ Пользователь {target_user_id} разблокирован",
                reply_markup=get_admin_keyboard()
            )
        else:
            bot.send_message(
                chat_id, 
                "❌ Не удалось разблокировать пользователя или пользователь не заблокирован",
                reply_markup=get_admin_keyboard()
            )
        
    except ValueError:
        bot.send_message(chat_id, "❌ Неверный формат ID", reply_markup=get_back_to_admin_keyboard())

# --- ЗАПУСК БОТА ---
if __name__ == "__main__":
    logger.info("=" * 50)
    logger.info("🤖 Бот EmpireGodzill запущен")
    logger.info(f"📁 База данных: {Config.DB_NAME}")
    logger.info(f"📢 Канал: @empiregodzill (ID: {Config.TELEGRAM_CHANNEL_ID})")
    logger.info(f"👑 Администраторов: {len(Config.ADMIN_IDS)}")
    
    if checker and checker.rcon_enabled:
        logger.info(f"🎮 RCON подключен: {Config.RCON_HOST}:{Config.RCON_PORT}")
    else:
        logger.warning("⚠️ RCON не настроен, работа с вайтлистом будет ограничена")
    
    # Проверяем, добавлен ли бот в канал
    logger.info("=" * 50)
    logger.info("🔍 Проверка доступа к каналу...")
    
    bot_in_channel, message = check_bot_in_channel()
    
    if bot_in_channel:
        logger.info(f"✅ {message}")
        logger.info("✅ Бот готов проверять подписки")
    else:
        logger.error(f"❌ {message}")
        logger.error("⚠️ ВНИМАНИЕ: Бот не сможет проверять подписки!")
    
    logger.info("=" * 50)
    
    try:
        bot.infinity_polling()
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"Ошибка при работе бота: {e}")
    finally:
        user_states.clear()
        admin_states.clear()
        logger.info("Бот завершил работу")