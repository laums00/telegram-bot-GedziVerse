import os
import time
import threading
import telebot
from dotenv import load_dotenv
from random import randint
load_dotenv()
TOKEN = os.getenv('TOKEN')
bot = telebot.TeleBot(TOKEN)
STICKERS = [
    "CAACAgIAAxkBAAEP7-BpMXiImdCDMWROOaBHAAExnC8ZYnIAArNvAAJlO0BK_AjXyjzT1hs2BA",
    "CAACAgIAAxkBAAEP8ahpMvtdJIoJ0ws-F4Qmd4A7WWsaLQACwYkAAmOUwEkhzmVGmJiQ2zYE",
    "CAACAgIAAxkBAAEP8appMvtfZU7Eqms58NxdtG8HNlrTzgACm3sAAjAO-UhgXO85_VIOKDYE",
    "CAACAgIAAxkBAAEP8axpMvtj3L5dBPYjrKTo8G2Ej-lLTwACvXIAAiNN-EjP4wh4aUdrjjYE",
    "CAACAgIAAxkBAAEP8a5pMvtmGEt_nvaWqEHHl1CAMGc42QACoYMAAoG86UrBKdEORKcvSjYE"
]

def send_loop(chat_id):
    """Функция для отправки сообщений в цикле"""
    try:
        while True:
            bot.send_message(chat_id, "Иди нахуй")
            bot.send_sticker(chat_id, STICKERS[randint(0, len(STICKERS) - 1)])
            time.sleep(1)
    except Exception as e:
        print(f"Ошибка: {e}")

@bot.message_handler(commands=['start'])
def start_loop(message):
    """Запуск цикла отправки сообщений"""
    chat_id = message.chat.id
    thread = threading.Thread(target=send_loop, args=(chat_id,))
    thread.daemon = True
    thread.start()

@bot.message_handler(func=lambda message: True)
def ignore_other_messages(message):
    """Игнорирует все сообщения кроме команд"""
    pass

if __name__ == '__main__':
    print("🤖 Бот запущен...")
    bot.polling(none_stop=True)