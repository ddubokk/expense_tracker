"""Модуль Telegram-бота для учета расходов."""

import asyncio
import io
import logging
import sys
import uuid
from datetime import date, datetime, timedelta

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
        "📋 <b>Доступные команды:</b>\n"
        "• /today — отчет за сегодня\n"
        "• /week — отчет за последние 7 дней\n"
        "• /month — отчет за текущий месяц\n"
        "• /period YYYY-MM-DD YYYY-MM-DD — отчет за период\n"
        "• /report — отчет за всё время\n"
        "• /details <категория> [дата_нач] [дата_кон] — "
        "список товаров в категории\n"
        "• /undo — отменить последний чек\n"
        "• /start — справка",
        parse_mode="HTML",
    )


async def _send_period_report(
    message: types.Message,
    start_date: date | None,
    end_date: date | None,
    title: str,
) -> None:
    """Вспомогательная функция для отправки отчета за период."""
    user = message.from_user
    if not user:
        return
    settings = get_settings()
    storage = ExpenseStorage(settings.database_path)

    transactions = storage.get_transactions(
        user_id=user.id,
        start_date=start_date,
        end_date=end_date,
    )
    if not transactions:
        await message.answer(f"📭 За период ({title}) нет записанных расходов.")
        return

    report = analyze_expenses(transactions)

    lines = [
        f"📊 <b>Отчет по расходам ({title})</b>\n",
        f"💵 <b>Общая сумма:</b> {report.total_amount:.2f}",
        f"📝 <b>Всего транзакций:</b> {report.transactions_count}\n",
        "📂 <b>По категориям:</b>",
    ]
    for cat, amt in report.by_category.items():
        lines.append(f"• {cat}: {amt:.2f}")

    await message.answer("\n".join(lines), parse_mode="HTML")


async def cmd_today(message: types.Message) -> None:
    """Обработчик команды /today."""
    if not await check_allowed_user(message):
        return
    today = date.today()
    await _send_period_report(message, today, today, "сегодня")


async def cmd_week(message: types.Message) -> None:
    """Обработчик команды /week."""
    if not await check_allowed_user(message):
        return
    today = date.today()
    start = today - timedelta(days=6)
    await _send_period_report(message, start, today, "последние 7 дней")


async def cmd_month(message: types.Message) -> None:
    """Обработчик команды /month."""
    if not await check_allowed_user(message):
        return
    today = date.today()
    start = date(today.year, today.month, 1)
    await _send_period_report(message, start, today, "текущий месяц")


async def cmd_period(message: types.Message) -> None:
    """Обработчик команды /period YYYY-MM-DD YYYY-MM-DD."""
    if not await check_allowed_user(message):
        return

    text = message.text or ""
    parts = text.split()
    if len(parts) != 3:
        await message.answer(
            "❌ Неверный формат команды.\n"
            "Используйте: <code>/period YYYY-MM-DD YYYY-MM-DD</code>\n"
            "Например: <code>/period 2026-12-01 2026-12-18</code>",
            parse_mode="HTML",
        )
        return

    try:
        start_date = datetime.strptime(parts[1], "%Y-%m-%d").date()
        end_date = datetime.strptime(parts[2], "%Y-%m-%d").date()
    except ValueError:
        await message.answer(
            "❌ Ошибка в формате дат. Даты должны быть "
            "в формате <code>YYYY-MM-DD</code>.\n"
            "Например: <code>/period 2026-12-01 2026-12-18</code>",
            parse_mode="HTML",
        )
        return

    if start_date > end_date:
        await message.answer(
            "❌ Дата начала периода не может быть позже даты окончания."
        )
        return

    await _send_period_report(
        message,
        start_date,
        end_date,
        f"{parts[1]} — {parts[2]}",
    )


async def cmd_report(message: types.Message) -> None:
    """Обработчик команды /report (за всё время)."""
    if not await check_allowed_user(message):
        return
    await _send_period_report(message, None, None, "всё время")


async def cmd_details(message: types.Message) -> None:
    """Обработчик команды /details <категория> [start_date] [end_date]."""
    if not await check_allowed_user(message):
        return

    text = message.text or ""
    parts = text.split(maxsplit=3)
    if len(parts) < 2:
        await message.answer(
            "❌ Укажите категорию.\n"
            "Используйте: <code>/details Категория "
            "[YYYY-MM-DD YYYY-MM-DD]</code>\n"
            "Например: <code>/details Продукты</code> или "
            "<code>/details Продукты 2026-12-01 2026-12-18</code>",
            parse_mode="HTML",
        )
        return

    category_query = parts[1].strip()
    start_date: date | None = None
    end_date: date | None = None

    if len(parts) >= 4:
        try:
            start_date = datetime.strptime(parts[2], "%Y-%m-%d").date()
            end_date = datetime.strptime(parts[3], "%Y-%m-%d").date()
        except ValueError:
            await message.answer(
                "❌ Ошибка в формате дат. Даты должны быть "
                "в формате <code>YYYY-MM-DD</code>.",
                parse_mode="HTML",
            )
            return

    user = message.from_user
    if not user:
        return

    settings = get_settings()
    storage = ExpenseStorage(settings.database_path)
    transactions = storage.get_transactions(
        user_id=user.id,
        start_date=start_date,
        end_date=end_date,
    )

    filtered = [
        tx for tx in transactions if tx.category.lower() == category_query.lower()
    ]

    if not filtered:
        await message.answer(
            f"📭 В категории <b>{category_query}</b> "
            "за выбранный период\nничего не найдено.",
            parse_mode="HTML",
        )
        return

    lines = [f"📋 <b>Детали по категории: {category_query}</b>\n"]
    total_cat = 0.0
    for tx in filtered:
        desc_str = f" — {tx.description}" if tx.description else ""
        lines.append(f"• {tx.date}: <b>{tx.amount:.2f}</b>{desc_str}")
        total_cat += tx.amount

    lines.append(f"\n💵 <b>Итого в категории:</b> {total_cat:.2f}")

    await message.answer("\n".join(lines), parse_mode="HTML")


async def cmd_undo(message: types.Message) -> None:
    """Обработчик команды /undo."""
    if not await check_allowed_user(message):
        return

    user = message.from_user
    if not user:
        return

    settings = get_settings()
    storage = ExpenseStorage(settings.database_path)
    deleted_count = storage.delete_last_receipt(user.id)

    if deleted_count == 0:
        await message.answer("📭 Нет последних чеков для отмены.")
        return

    await message.answer(
        f"✅ Последний чек успешно отменен. Удалено позиций: "
        f"<b>{deleted_count}</b>.",
        parse_mode="HTML",
    )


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

        receipt_id = str(uuid.uuid4())
        for tx in transactions:
            tx.receipt_id = receipt_id

        storage = ExpenseStorage(settings.database_path)
        storage.add_transactions(user.id, transactions)

        total_receipt = sum(tx.amount for tx in transactions)
        lines = [
            f"✅ <b>Распознано позиций: {len(transactions)}</b>",
            f"💵 <b>Общая сумма чека:</b> {total_receipt:.2f}\n",
            "📂 <b>Позиции:</b>",
        ]
        for idx, tx in enumerate(transactions, start=1):
            desc_str = f" — {tx.description}" if tx.description else ""
            lines.append(
                f"<b>{idx}.</b> 📅 {tx.date} | 📂 {tx.category} | "
                f"💰 {tx.amount:.2f}{desc_str}"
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
    dp.message.register(cmd_today, Command("today"))
    dp.message.register(cmd_week, Command("week"))
    dp.message.register(cmd_month, Command("month"))
    dp.message.register(cmd_period, Command("period"))
    dp.message.register(cmd_report, Command("report"))
    dp.message.register(cmd_details, Command("details"))
    dp.message.register(cmd_undo, Command("undo"))
    dp.message.register(handle_photo, F.photo)

    logger.info("Бот запущен и ожидает сообщения...")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
