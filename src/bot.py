"""Модуль Telegram-бота для учета расходов."""

import asyncio
import io
import logging
import sys

from aiogram import Bot, Dispatcher, F, types
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.filters import Command

from src.analyzer import analyze_expenses
from src.config import get_settings
from src.storage import ExpenseStorage
from src.vision_parser import parse_receipt_image

# Настройка логирования (исключая токены и секреты)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


async def check_allowed_user(message: types.Message) -> bool:
    """Проверяет, разрешен ли доступ пользователю из allowed_user_ids."""
    settings = get_settings()
    user = message.from_user
    user_id = user.id if user else None
    if user_id is None or user_id not in settings.allowed_user_ids:
        logger.warning(
            "Неавторизованный запрос от пользователя ID: %s",
            user_id,
        )
        return False

    return True


async def cmd_start(message: types.Message) -> None:
    """Обработчик команды /start."""
    if not await check_allowed_user(message):
        return

    await message.answer(
        "👋 Привет! Я бот для учета личных расходов.\n\n"
        "📸 Отправь мне фото чека или скриншот оплаты, "
        "и я автоматически распознаю его и сохраню трату.\n\n"
        "📊 Используй команду /report, чтобы посмотреть сводку."
    )


async def cmd_report(message: types.Message) -> None:
    """Обработчик команды /report."""
    if not await check_allowed_user(message):
        return

    settings = get_settings()
    user = message.from_user
    if not user:
        return
    user_id = user.id
    storage = ExpenseStorage(settings.database_path)

    transactions = storage.get_transactions(user_id)
    if not transactions:
        await message.answer("📭 У вас пока нет записанных расходов.")
        return

    report = analyze_expenses(transactions)

    lines = [
        "📊 <b>Отчет по расходам</b>\n",
        f"💵 <b>Общая сумма:</b> {report.total_amount:.2f}",
        f"📝 <b>Всего транзакций:</b> {report.transactions_count}\n",
        "📂 <b>По категориям:</b>",
    ]
    for cat, amt in report.by_category.items():
        lines.append(f"• {cat}: {amt:.2f}")

    await message.answer("\n".join(lines), parse_mode="HTML")


async def handle_photo(message: types.Message, bot: Bot) -> None:
    """Обработчик входящих фотографий (чеков)."""
    if not await check_allowed_user(message):
        return

    if not message.photo:
        return

    user = message.from_user
    if not user:
        return

    # Берем самое крупное фото (последнее в списке)
    photo = message.photo[-1]

    await message.answer("⏳ Скачиваю и анализирую чек...")

    try:
        file_info = await bot.get_file(photo.file_id)
        if not file_info.file_path:
            await message.answer("❌ Не удалось получить файл от сервера.")
            return

        file_bytes_io = io.BytesIO()
        await bot.download_file(
            file_info.file_path,
            destination=file_bytes_io,
        )
        image_bytes = file_bytes_io.getvalue()

        settings = get_settings()
        api_key = settings.gemini_api_key.get_secret_value()
        proxy_url = settings.proxy_url

        transactions = parse_receipt_image(
            image_bytes=image_bytes,
            api_key=api_key,
            proxy_url=proxy_url,
        )

        if not transactions:
            await message.answer("❌ На изображении не найдено транзакций.")
            return

        storage = ExpenseStorage(settings.database_path)
        for tx in transactions:
            storage.add_transaction(user.id, tx)

        lines = ["✅ <b>Сохранено " f"операций: {len(transactions)}!</b>\n"]
        for idx, tx in enumerate(transactions, start=1):
            lines.append(
                f"<b>{idx}.</b> 📅 {tx.date} | 📂 {tx.category} | "
                f"💰 {tx.amount:.2f} | 📝 {tx.description}"
            )

        await message.answer("\n".join(lines), parse_mode="HTML")
    except Exception as e:
        logger.error("Ошибка при обработке чека: %s", e)
        await message.answer(
            "❌ Не удалось распознать чек " "или сохранить транзакцию."
        )


async def main() -> None:
    """Точка входа Telegram-бота."""
    settings = get_settings()
    token = settings.telegram_bot_token.get_secret_value()

    session = None
    if settings.proxy_url:
        session = AiohttpSession(proxy=settings.proxy_url)

    bot = Bot(token=token, session=session)
    dp = Dispatcher()

    # Регистрация обработчиков
    dp.message.register(cmd_start, Command("start"))
    dp.message.register(cmd_report, Command("report"))
    dp.message.register(handle_photo, F.photo)

    logger.info("Бот запущен и ожидает сообщения...")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
