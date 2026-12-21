"""Модуль Telegram-бота для учета расходов."""

import asyncio
import io
import logging
import sys
import uuid
from datetime import date, datetime, timedelta
from typing import Any

from aiogram import Bot, Dispatcher, F, types
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from src.analyzer import analyze_expenses
from src.config import get_settings
from src.storage import ExpenseStorage
from src.vision_parser import parse_expense_text, parse_receipt_image


class PeriodStates(StatesGroup):
    """Состояния для FSM ввода периода."""

    waiting_for_period = State()


# Постоянная клавиатура (4 ряда кнопок)
main_reply_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="📅 Сегодня"),
            KeyboardButton(text="📆 Неделя"),
        ],
        [
            KeyboardButton(text="🗓 Месяц"),
            KeyboardButton(text="📊 Всё время"),
        ],
        [
            KeyboardButton(text="🔍 Период"),
            KeyboardButton(text="↩️ Отменить чек"),
        ],
        [
            KeyboardButton(text="🗑 Очистить базу"),
        ],
    ],
    resize_keyboard=True,
)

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


async def check_allowed_callback(callback_query: types.CallbackQuery) -> bool:
    """Проверяет, разрешен ли доступ пользователю из callback_query.from_user."""
    settings = get_settings()
    user = callback_query.from_user
    user_id = user.id if user else None
    if user_id is None or user_id not in settings.allowed_user_ids:
        logger.warning(
            "Неавторизованный callback-запрос от пользователя ID: %s",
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
        "📸 Отправь мне фото чека, скриншот оплаты или просто текст "
        "с тратами (например, «кофе 300 хлеб 100»), "
        "и я автоматически распознаю их и сохраню.\n\n"
        "📋 <b>Доступные команды:</b>\n"
        "• /today — отчет за сегодня\n"
        "• /week — отчет за последние 7 дней\n"
        "• /month — отчет за текущий месяц\n"
        "• /period YYYY-MM-DD YYYY-MM-DD — отчет за период\n"
        "• /report — отчет за всё время\n"
        "• /details [категория] [дата_нач] [дата_кон] — "
        "список товаров в категории\n"
        "• /undo — отменить последний чек\n"
        "• /start — справка",
        parse_mode="HTML",
        reply_markup=main_reply_keyboard,
    )


async def _send_period_report(
    message: types.Message,
    start_date: date | None,
    end_date: date | None,
    title: str,
    period_key: str = "all",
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
        await message.answer(
            f"📭 За период ({title}) нет записанных расходов.",
            reply_markup=main_reply_keyboard,
        )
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

    inline_buttons = []
    for cat in report.by_category.keys():
        cb_data = f"cat:{period_key}:{cat}"
        if len(cb_data.encode("utf-8")) > 64:
            max_len = 64 - len(f"cat:{period_key}:".encode("utf-8"))
            cat_truncated = cat[:max_len]
            cb_data = f"cat:{period_key}:{cat_truncated}"

        inline_buttons.append([InlineKeyboardButton(text=f"📁 {cat}", callback_data=cb_data)])

    reply_markup = InlineKeyboardMarkup(inline_keyboard=inline_buttons) if inline_buttons else None

    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=reply_markup,
    )


async def cmd_today(message: types.Message) -> None:
    """Обработчик команды /today."""
    if not await check_allowed_user(message):
        return
    today = date.today()
    await _send_period_report(message, today, today, "сегодня", period_key="today")


async def cmd_week(message: types.Message) -> None:
    """Обработчик команды /week."""
    if not await check_allowed_user(message):
        return
    today = date.today()
    start = today - timedelta(days=6)
    await _send_period_report(message, start, today, "последние 7 дней", period_key="week")


async def cmd_month(message: types.Message) -> None:
    """Обработчик команды /month."""
    if not await check_allowed_user(message):
        return
    today = date.today()
    start = date(today.year, today.month, 1)
    await _send_period_report(message, start, today, "текущий месяц", period_key="month")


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
        await message.answer("❌ Дата начала периода не может быть позже даты окончания.")
        return

    period_key = f"{start_date.isoformat()}_{end_date.isoformat()}"
    await _send_period_report(
        message,
        start_date,
        end_date,
        f"{parts[1]} — {parts[2]}",
        period_key=period_key,
    )


async def cmd_report(message: types.Message) -> None:
    """Обработчик команды /report (за всё время) и кнопки 📊 Всё время."""
    if not await check_allowed_user(message):
        return
    await _send_period_report(message, None, None, "всё время", period_key="all")


async def cmd_period_prompt(message: types.Message, state: FSMContext) -> None:
    """Обработчик нажатия кнопки 🔍 Период или команды /period без аргументов."""
    if not await check_allowed_user(message):
        return

    if len((message.text or "").split()) == 3:
        await cmd_period(message)
        return

    await state.set_state(PeriodStates.waiting_for_period)
    await message.answer(
        "🔍 Введите диапазон дат в формате <b>ДД.ММ.ГГГГ - ДД.ММ.ГГГГ</b> "
        "(например, <code>01.10.2026 - 21.12.2026</code>) "
        "или <code>YYYY-MM-DD YYYY-MM-DD</code>:",
        parse_mode="HTML",
        reply_markup=main_reply_keyboard,
    )


async def handle_period_input(message: types.Message, state: FSMContext) -> None:
    """Обработчик ввода дат пользователем в состоянии waiting_for_period."""
    if not await check_allowed_user(message):
        return

    text = (message.text or "").strip()

    # Проверка, не нажал ли пользователь другую кнопку меню
    menu_handlers: dict[str, Any] = {
        "📅 Сегодня": cmd_today,
        "📆 Неделя": cmd_week,
        "🗓 Месяц": cmd_month,
        "📊 Всё время": cmd_report,
        "🔍 Период": cmd_period_prompt,
        "↩️ Отменить чек": cmd_undo,
        "🗑 Очистить базу": cmd_clear_db,
    }

    if text in menu_handlers:
        await state.clear()
        handler = menu_handlers[text]
        if text == "🔍 Период":
            await handler(message, state)
        else:
            await handler(message)
        return

    # Также проверим если команда /start или другие
    if text.startswith("/"):
        await state.clear()
        # Позволим основному диспетчеру обработать команду
        raise SkipHandler()

    # Парсинг дат
    # Поддерживаем форматы: "01.10.2026 - 21.12.2026", "2026-10-01 2026-12-21", "01.10.2026 21.12.2026", etc.
    cleaned_text = text.replace(" — ", " ").replace(" - ", " ").replace("/", ".")
    parts = cleaned_text.split()

    if len(parts) != 2:
        await message.answer(
            "❌ Неверный формат дат.\n"
            "Пожалуйста, введите две даты, например: "
            "<code>01.10.2026 - 21.12.2026</code> или <code>2026-10-01 2026-12-21</code>",
            parse_mode="HTML",
            reply_markup=main_reply_keyboard,
        )
        return

    start_date: date | None = None
    end_date: date | None = None

    # Попробуем распарсить DD.MM.YYYY или YYYY-MM-DD
    date_formats = ["%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"]

    for fmt in date_formats:
        try:
            start_date = datetime.strptime(parts[0], fmt).date()
            break
        except ValueError:
            continue

    for fmt in date_formats:
        try:
            end_date = datetime.strptime(parts[1], fmt).date()
            break
        except ValueError:
            continue

    if start_date is None or end_date is None:
        await message.answer(
            "❌ Не удалось распознать даты. Используйте формат "
            "<code>ДД.ММ.ГГГГ - ДД.ММ.ГГГГ</code> или <code>YYYY-MM-DD YYYY-MM-DD</code>.",
            parse_mode="HTML",
            reply_markup=main_reply_keyboard,
        )
        return

    if start_date > end_date:
        await message.answer(
            "❌ Дата начала периода не может быть позже даты окончания.",
            reply_markup=main_reply_keyboard,
        )
        return

    await state.clear()

    period_key = f"{start_date.isoformat()}_{end_date.isoformat()}"
    await _send_period_report(
        message,
        start_date,
        end_date,
        f"{start_date.strftime('%d.%m.%Y')} — {end_date.strftime('%d.%m.%Y')}",
        period_key=period_key,
    )


async def cmd_clear_db(message: types.Message) -> None:
    """Обработчик кнопки 🗑 Очистить базу / команды очистки."""
    if not await check_allowed_user(message):
        return

    inline_buttons = [
        [
            InlineKeyboardButton(text="✅ Да, удалить всё", callback_data="clear_db_confirm"),
            InlineKeyboardButton(text="❌ Отмена", callback_data="clear_db_cancel"),
        ]
    ]
    reply_markup = InlineKeyboardMarkup(inline_keyboard=inline_buttons)

    await message.answer(
        "⚠️ <b>Вы уверены, что хотите удалить ВСЕ записи о расходах?</b>\n" "Это действие необратимо.",
        parse_mode="HTML",
        reply_markup=reply_markup,
    )


async def handle_callback_clear_db(callback_query: types.CallbackQuery) -> None:
    """Обработчик callback-кнопок подтверждения/отмены очистки базы."""
    message = callback_query.message
    if not message or not isinstance(message, types.Message):
        await callback_query.answer()
        return

    if not await check_allowed_callback(callback_query):
        await callback_query.answer("Доступ запрещен", show_alert=True)
        return

    data = callback_query.data or ""
    user = callback_query.from_user

    if data == "clear_db_cancel":
        await callback_query.answer("Отменено")
        await message.edit_text("❌ Очистка базы отменена.")
        return

    if data == "clear_db_confirm":
        if not user:
            await callback_query.answer()
            return

        settings = get_settings()
        storage = ExpenseStorage(settings.database_path)
        deleted_count = storage.delete_all_transactions(user.id)

        await callback_query.answer("База очищена")
        await message.edit_text(
            f"✅ База данных успешно очищена. Удалено записей: <b>{deleted_count}</b>.",
            parse_mode="HTML",
        )
        return

    await callback_query.answer()


async def cmd_details(message: types.Message) -> None:
    """Обработчик команды /details <категория> [start_date] [end_date]."""
    if not await check_allowed_user(message):
        return

    user = message.from_user
    if not user:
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
            reply_markup=main_reply_keyboard,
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
                "❌ Ошибка в формате дат. Даты должны быть " "в формате <code>YYYY-MM-DD</code>.",
                parse_mode="HTML",
                reply_markup=main_reply_keyboard,
            )
            return

    await _send_category_details(message, user.id, category_query, start_date, end_date)


async def _send_category_details(
    message: types.Message,
    user_id: int,
    category_query: str,
    start_date: date | None = None,
    end_date: date | None = None,
) -> None:
    """Вспомогательная функция для отправки деталей по категории."""
    settings = get_settings()
    storage = ExpenseStorage(settings.database_path)
    transactions = storage.get_transactions(
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
    )

    filtered = [tx for tx in transactions if tx.category.strip().lower() == category_query.strip().lower()]

    if not filtered:
        await message.answer(
            f"📭 В категории <b>{category_query}</b> " "за выбранный период\nничего не найдено.",
            parse_mode="HTML",
            reply_markup=main_reply_keyboard,
        )
        return

    lines = [f"📋 <b>Детали по категории: {category_query}</b>\n"]
    total_cat = 0.0
    for tx in filtered:
        desc_str = f" — {tx.description}" if tx.description else ""
        lines.append(f"• {tx.date}: <b>{tx.amount:.2f}</b>{desc_str}")
        total_cat += tx.amount

    lines.append(f"\n💵 <b>Итого в категории:</b> {total_cat:.2f}")

    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=main_reply_keyboard,
    )


async def handle_callback_category(callback_query: types.CallbackQuery) -> None:
    """Обработчик нажатия на инлайн-кнопку категории."""
    message = callback_query.message
    if not message or not isinstance(message, types.Message):
        await callback_query.answer()
        return

    if not await check_allowed_callback(callback_query):
        await callback_query.answer("Доступ запрещен", show_alert=True)
        return

    user = callback_query.from_user
    if not user:
        await callback_query.answer()
        return

    data = callback_query.data or ""
    parts = data.split(":", 2)
    if len(parts) != 3 or parts[0] != "cat":
        await callback_query.answer()
        return

    period_key = parts[1]
    category = parts[2]

    today = date.today()
    start_date: date | None = None
    end_date: date | None = None

    if period_key == "today":
        start_date = today
        end_date = today
    elif period_key == "week":
        start_date = today - timedelta(days=6)
        end_date = today
    elif period_key == "month":
        start_date = date(today.year, today.month, 1)
        end_date = today
    elif period_key == "all":
        start_date = None
        end_date = None
    else:
        if "_" in period_key:
            date_parts = period_key.split("_", 1)
            try:
                start_date = datetime.strptime(date_parts[0], "%Y-%m-%d").date()
                end_date = datetime.strptime(date_parts[1], "%Y-%m-%d").date()
            except ValueError:
                pass

    await callback_query.answer()
    await _send_category_details(message, user.id, category, start_date, end_date)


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
        await message.answer(
            "📭 Нет последних чеков для отмены.",
            reply_markup=main_reply_keyboard,
        )
        return

    await message.answer(
        f"✅ Последний чек успешно отменен. Удалено позиций: " f"<b>{deleted_count}</b>.",
        parse_mode="HTML",
        reply_markup=main_reply_keyboard,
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

    photo = message.photo[-1]

    await message.answer("⏳ Скачиваю и анализирую чек...")

    try:
        file_info = await bot.get_file(photo.file_id)
        if not file_info.file_path:
            await message.answer(
                "❌ Не удалось получить файл от сервера.",
                reply_markup=main_reply_keyboard,
            )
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
            await message.answer(
                "❌ На изображении не найдено транзакций.",
                reply_markup=main_reply_keyboard,
            )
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
            lines.append(f"<b>{idx}.</b> 📅 {tx.date} | 📂 {tx.category} | " f"💰 {tx.amount:.2f}{desc_str}")

        await message.answer(
            "\n".join(lines),
            parse_mode="HTML",
            reply_markup=main_reply_keyboard,
        )
    except Exception as e:
        logger.error("Ошибка при обработке чека: %s", e)
        await message.answer(
            "❌ Не удалось распознать чек или сохранить транзакцию.",
            reply_markup=main_reply_keyboard,
        )


async def handle_text_expense(message: types.Message) -> None:
    """Обработчик обычного текста с тратами (F.text)."""
    if not await check_allowed_user(message):
        return

    text = message.text or ""
    if not text.strip():
        return

    user = message.from_user
    if not user:
        return

    await message.answer("⏳ Анализирую текст с тратами...")

    try:
        settings = get_settings()
        api_key = settings.gemini_api_key.get_secret_value()
        proxy_url = settings.proxy_url

        transactions = parse_expense_text(
            text=text,
            api_key=api_key,
            proxy_url=proxy_url,
        )

        if not transactions:
            await message.answer(
                "❌ В тексте не найдено расходов.",
                reply_markup=main_reply_keyboard,
            )
            return

        receipt_id = str(uuid.uuid4())
        for tx in transactions:
            tx.receipt_id = receipt_id

        storage = ExpenseStorage(settings.database_path)
        storage.add_transactions(user.id, transactions)

        total_amount = sum(tx.amount for tx in transactions)
        lines = [
            f"✅ <b>Записано позиций: {len(transactions)}</b>",
            f"💵 <b>Общая сумма:</b> {total_amount:.2f}\n",
            "📂 <b>Позиции:</b>",
        ]
        for idx, tx in enumerate(transactions, start=1):
            desc_str = f" — {tx.description}" if tx.description else ""
            lines.append(f"<b>{idx}.</b> 📅 {tx.date} | 📂 {tx.category} | " f"💰 {tx.amount:.2f}{desc_str}")

        await message.answer(
            "\n".join(lines),
            parse_mode="HTML",
            reply_markup=main_reply_keyboard,
        )
    except Exception as e:
        logger.error("Ошибка при обработке текста трат: %s", e)
        await message.answer(
            "❌ Не удалось распознать траты из текста.",
            reply_markup=main_reply_keyboard,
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

    # Регистрация обработчиков Reply-кнопок постоянной клавиатуры
    dp.message.register(cmd_today, F.text == "📅 Сегодня")
    dp.message.register(cmd_week, F.text == "📆 Неделя")
    dp.message.register(cmd_month, F.text == "🗓 Месяц")
    dp.message.register(cmd_report, F.text == "📊 Всё время")
    dp.message.register(cmd_period_prompt, F.text == "🔍 Период")
    dp.message.register(cmd_undo, F.text == "↩️ Отменить чек")
    dp.message.register(cmd_clear_db, F.text == "🗑 Очистить базу")

    # Регистрация обработчика FSM ожидания периода
    dp.message.register(handle_period_input, PeriodStates.waiting_for_period)

    # Регистрация команд
    dp.message.register(cmd_start, Command("start"))
    dp.message.register(cmd_today, Command("today"))
    dp.message.register(cmd_week, Command("week"))
    dp.message.register(cmd_month, Command("month"))
    dp.message.register(cmd_period_prompt, Command("period"))
    dp.message.register(cmd_report, Command("report"))
    dp.message.register(cmd_details, Command("details"))
    dp.message.register(cmd_undo, Command("undo"))
    dp.message.register(cmd_clear_db, Command("clear"))

    # Обработчик инлайн-кнопок категорий
    dp.callback_query.register(
        handle_callback_category,
        F.data.startswith("cat:"),
    )

    # Обработчик инлайн-кнопок очистки базы
    dp.callback_query.register(
        handle_callback_clear_db,
        F.data.in_({"clear_db_confirm", "clear_db_cancel"}),
    )

    # Обработчики фото и обычного текста
    dp.message.register(handle_photo, F.photo)
    dp.message.register(handle_text_expense, F.text)

    logger.info("Бот запущен и ожидает сообщения...")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
