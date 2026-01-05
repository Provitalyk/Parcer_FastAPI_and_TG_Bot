from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)
from utils import get_news
import asyncio
import logging
from db.database import (
    add_to_history, get_history,
    add_to_favorites, get_favorites, is_favorited,
    set_default_source, get_default_source
)
import hashlib
from typing import Dict



# Временное хранилище для данных кнопок (в памяти)
button_data_store: Dict[str, Dict[str, str]] = {}


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

#  ОБРАБОТЧИКИ

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Напиши любой запрос — и я найду новости.\n"
        "Потом выбери, где искать: GNews, Habr, Lenta.ru или РБК."
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if not text or text.startswith("/"):
        return

    # Сохраняем запрос в контекст пользователя
    context.user_data["pending_query"] = text

    # Кнопки выбора источника
    keyboard = [
        [
            InlineKeyboardButton("GNews", callback_data="src_gnews"),
            InlineKeyboardButton("Habr", callback_data="src_habr")
        ],
        [
            InlineKeyboardButton("Lenta.ru", callback_data="src_lenta"),
            InlineKeyboardButton("РБК", callback_data="src_rbk")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        f"Запрос: *{text}*\n\nВыберите, где искать:",
        parse_mode="Markdown",
        reply_markup=reply_markup
    )


async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    data = query.data

    # Извлекаем сохранённый запрос
    user_query = context.user_data.get("pending_query")
    if not user_query:
        await query.edit_message_text("Сессия устарела. Напишите запрос заново.")
        return

    if data == "src_gnews":
        source_name = "GNews"
        source_key = "gnews"
    elif data == "src_habr":
        source_name = "Habr"
        source_key = "habr"
    elif data == "src_lenta":
        source_name = "Lenta.ru"
        source_key = "lenta"
    elif data == "src_rbk":
        source_name = "РБК"
        source_key = "rbk"
    else:
        await query.edit_message_text("Неизвестный источник.")
        return

    # Редактируем сообщение: показываем, что ищем
    await query.edit_message_text(
        f"Ищем в *{source_name}* по: {user_query}...",
        parse_mode="Markdown"
    )

    # Получаем новости
    articles = get_news(user_query, source=source_key, max_articles=5)

    if not articles:
        await query.message.reply_text("Новостей не найдено.")
        return

    # Отправляем статьи
    for article in articles:
        title = article.get("title", "Без названия")
        description = article.get("description", "Нет описания")
        url = article.get("url", "#")
        source_name = article.get("source", {}).get("name", "Неизвестно")

        message = (
            f"*{title}*\n\n"
            f"{description[:200]}...\n\n"
            f"{source_name}\n"
            f"[Читать]({url})"
        )
        await query.message.reply_text(message, parse_mode="Markdown")

    if not is_favorited(user_id, article['url']):
        hash_id = hashlib.md5(url.encode()).hexdigest()[:10]

        # Сохраняем данные в память
        button_data_store[hash_id] = {
            "url": url,
            "title": title,
            "source": source_name
        }

        # Передаём короткий ID
        fav_btn = [[InlineKeyboardButton("Сохранить", callback_data=f"save_{hash_id}")]]
        await query.message.reply_text("Добавить в избранное?", reply_markup=InlineKeyboardMarkup(fav_btn))


    # Кнопка "Ещё"
    more_data = f"more_{source_key}"
    more_btn = [[InlineKeyboardButton("Ещё", callback_data=more_data)]]
    await query.message.reply_text(
        "Показать ещё статьи?",
        reply_markup=InlineKeyboardMarkup(more_btn)
    )


async def button_click_more(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    # Восстанавливаем запрос
    user_query = context.user_data.get("pending_query")
    if not user_query:
        await query.message.reply_text("Сессия устарела.")
        return

    # Определяем источник из callback_data
    data = query.data  # more_gnews, more_habr и т.д.
    if not data.startswith("more_"):
        return
    source_key = data.replace("more_", "")

    source_map = {
        "gnews": "GNews",
        "habr": "Habr",
        "lenta": "Lenta.ru",
        "rbk": "РБК"
    }
    source_name = source_map.get(source_key, "Неизвестный")

    await query.message.reply_text(f"Загружаю ещё из *{source_name}*...", parse_mode="Markdown")

    articles = get_news(user_query, source=source_key, max_articles=3)
    if not articles:
        await query.message.reply_text("Больше статей нет.")
        return

    for article in articles:
        message = f"*{article.get('title')}*\n\n[Читать]({article.get('url')})"
        await query.message.reply_text(message, parse_mode="Markdown")


async def history_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    history = get_history(user_id, limit=10)
    if not history:
        await update.message.reply_text("История пуста.")
        return

    text = "Ваша история поиска:\n\n"
    for item in history:
        text += f" `{item['query']}` — {item['source']} ({item['timestamp'][:16]})\n"
    await update.message.reply_text(text, parse_mode="Markdown")


async def favorites_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    favs = get_favorites(user_id)
    if not favs:
        await update.message.reply_text("У вас нет избранных новостей.")
        return

    for item in favs:
        text = f" *{item['title']}*\n\n"
        text += f" {item['source']}\n"
        text += f" [Читать]({item['url']})"
        await update.message.reply_text(text, parse_mode="Markdown")


async def button_save(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query

    # Подтверждаем нажатие кнопки
    try:
        await query.answer()
    except Exception as e:
        print(f" Не удалось подтвердить кнопку: {e}")

    # Получаем hash_id
    data = query.data.replace("save_", "")
    if not data:
        await query.message.reply_text(" Ошибка: неверные данные.")
        return

    hash_id = data
    stored = button_data_store.get(hash_id)
    if not stored:
        await query.message.reply_text(" Данные устарели или недоступны.")
        return

    url = stored["url"]
    title = stored["title"]
    source = stored["source"]
    user_id = query.from_user.id

    try:
        # Проверяем, нет ли уже в избранном
        if is_favorited(user_id, url):
            await query.message.reply_text(" Эта новость уже в избранном.")
        else:
            add_to_favorites(user_id, title, url, source)
            await query.message.reply_text(" Новость добавлена в избранное!")
    except Exception as e:
        await query.message.reply_text(f" Ошибка при сохранении: {e}")
        print(f"Ошибка БД: {e}")





#  ЗАПУСК БОТА
async def start_bot(token: str):

    application = Application.builder().token(token).build()

    # обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("history", history_command))
    application.add_handler(CommandHandler("favorites", favorites_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(CallbackQueryHandler(button_click, pattern=r"^src_"))
    application.add_handler(CallbackQueryHandler(button_click_more, pattern=r"^more_"))
    application.add_handler(CallbackQueryHandler(button_save, pattern=r"^save_"))

    print("Telegram-бот: готов к работе")

    # Запускаем polling
    await application.initialize()
    await application.start()
    await application.updater.start_polling(drop_pending_updates=True)

    # Остаемся в режиме ожидания
    try:
        while True:
            await asyncio.sleep(1)
    except asyncio.CancelledError:
        pass
    finally:
        await application.updater.stop()
        await application.stop()
        await application.shutdown()