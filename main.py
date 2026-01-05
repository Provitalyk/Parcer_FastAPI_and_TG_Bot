import threading
import asyncio
import uvicorn
from web_app import web_app
from bot_handler import start_bot
from db.database import init_db
from dotenv import load_dotenv
import os
import sys

# Настройка для Windows
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Загрузка переменных
load_dotenv()
init_db()
print("База данных подключена")


BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    print("BOT_TOKEN не найден в .env")
    exit()

# Функция для запуска бота в фоновом потоке
def run_bot():
    # Создаём новый event loop в этом потоке
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.create_task(start_bot(BOT_TOKEN))
        loop.run_forever()  # Работает всегда, пока не остановим
    except Exception as e:
        print(f"Ошибка в потоке бота: {e}")
    finally:
        loop.close()

if __name__ == "__main__":
    # Запускаем бота в фоновом потоке
    bot_thread = threading.Thread(target=run_bot, daemon=True)
    bot_thread.start()

    print("Запуск веб-сервера на http://127.0.0.1:8000")
    print("Бот запущен в фоне...")

    # Запускаем веб в основном потоке
    uvicorn.run(web_app, host="127.0.0.1", port=8000, log_level="info")