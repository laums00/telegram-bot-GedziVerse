import telebot
import os
from dotenv import load_dotenv

load_dotenv()

bot = telebot.TeleBot(os.getenv("API_TOKEN"))

print("🔍 Получение информации о каналах...")
print("=" * 50)

# Пробуем получить канал @empiregodzill
try:
    chat = bot.get_chat("@testgodzi")
    print(f"✅ Канал @empiregodzill найден!")
    print(f"   Название: {chat.title}")
    print(f"   ID: {chat.id}")
    print(f"   Тип: {chat.type}")
    print(f"   Username: @{chat.username}")
except Exception as e:
    print(f"❌ Не удалось получить канал @empiregodzill: {e}")

print("\n" + "=" * 50)
print("📝 Что делать дальше:")
print("1. Убедитесь, что бот добавлен в канал")
print("2. Канал должен быть публичным или бот должен быть администратором")
print("3. Правильный ID для каналов начинается с -100")
print("\nПример ID: -1001234567890")