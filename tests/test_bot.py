"""Модуль тестов для Telegram-бота."""

from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, User
from pydantic import SecretStr

from src.bot import (
    PeriodStates,
    check_allowed_callback,
    check_allowed_user,
    cmd_clear_db,
    cmd_month,
    cmd_period_prompt,
    cmd_report,
    cmd_start,
    cmd_today,
    cmd_undo,
    cmd_week,
    handle_callback_category,
    handle_callback_clear_db,
    handle_period_input,
    handle_photo,
    handle_text_expense,
)
from src.config import Settings
from src.schemas import Transaction
from src.storage import ExpenseStorage


def _make_message(user: User, text: str | None = None) -> MagicMock:
    """Создает мок объекта Message с асинхронными методами ответа."""
    msg = MagicMock(spec=Message)
    msg.from_user = user
    msg.text = text
    msg.answer = AsyncMock()
    msg.edit_text = AsyncMock()
    return msg


def _make_callback(user: User, message: MagicMock, data: str) -> MagicMock:
    """Создает мок объекта CallbackQuery с асинхронным методом answer."""
    cb = MagicMock(spec=CallbackQuery)
    cb.from_user = user
    cb.message = message
    cb.data = data
    cb.answer = AsyncMock()
    return cb


@pytest.fixture
def anyio_backend() -> str:
    """Указывает pytest-anyio использовать только встроенный asyncio."""
    return "asyncio"


@pytest.fixture
def test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Фикстура настройки тестового окружения с tmp_path и подменой get_settings."""
    db_path = tmp_path / "test_expenses.db"

    dummy_settings = Settings(
        telegram_bot_token=SecretStr("fake_token"),
        gemini_api_key=SecretStr("fake_key"),
        allowed_user_ids=[12345],
        proxy_url=None,
        database_path=db_path,
    )

    monkeypatch.setattr("src.bot.get_settings", lambda: dummy_settings)
    return db_path


@pytest.mark.anyio
async def test_auth_checks(test_env: Path) -> None:
    """Тестирует check_allowed_user и check_allowed_callback для разрешенных и посторонних пользователей."""
    allowed_user = User(id=12345, is_bot=False, first_name="Test")
    other_user = User(id=99999, is_bot=False, first_name="Stranger")

    msg_allowed = _make_message(allowed_user)
    msg_other = _make_message(other_user)

    cb_allowed = _make_callback(allowed_user, msg_allowed, "test")
    cb_other = _make_callback(other_user, msg_other, "test")

    assert await check_allowed_user(msg_allowed) is True
    assert await check_allowed_user(msg_other) is False

    assert await check_allowed_callback(cb_allowed) is True
    assert await check_allowed_callback(cb_other) is False


@pytest.mark.anyio
async def test_cmd_start(test_env: Path) -> None:
    """Тестирует обработчик cmd_start на отсутствие неэкранированных тегов и передачу клавиатуры."""
    user = User(id=12345, is_bot=False, first_name="Test")
    message = _make_message(user)

    await cmd_start(message)

    message.answer.assert_awaited_once()
    call_args = message.answer.call_args
    text = call_args[0][0]
    kwargs = call_args[1]

    assert "<категория>" not in text
    assert kwargs.get("parse_mode") == "HTML"
    assert kwargs.get("reply_markup") is not None


@pytest.mark.anyio
async def test_cmd_reports_and_undo(test_env: Path) -> None:
    """Тестирует cmd_today, cmd_week, cmd_month, cmd_report и cmd_undo."""
    storage = ExpenseStorage(test_env)
    storage.init_db()
    storage.add_transaction(
        12345,
        Transaction(
            date=date.today(),
            category="Еда",
            amount=500.0,
            description="Обед",
            receipt_id="rec-1",
        ),
    )

    user = User(id=12345, is_bot=False, first_name="Test")
    message = _make_message(user)

    await cmd_today(message)
    await cmd_week(message)
    await cmd_month(message)
    await cmd_report(message)

    assert message.answer.await_count == 4

    await cmd_undo(message)
    assert len(storage.get_transactions(12345)) == 0


@pytest.mark.anyio
async def test_clear_db_flow(test_env: Path) -> None:
    """Тестирует cmd_clear_db и handle_callback_clear_db (confirm и cancel)."""
    storage = ExpenseStorage(test_env)
    storage.init_db()
    storage.add_transaction(
        12345,
        Transaction(
            date=date.today(),
            category="Еда",
            amount=300.0,
            description="Хлеб",
        ),
    )

    user = User(id=12345, is_bot=False, first_name="Test")
    message = _make_message(user)

    await cmd_clear_db(message)
    message.answer.assert_awaited_once()

    cb_cancel = _make_callback(user, message, "clear_db_cancel")
    await handle_callback_clear_db(cb_cancel)
    cb_cancel.answer.assert_awaited_with("Отменено")
    message.edit_text.assert_awaited_with("❌ Очистка базы отменена.")
    assert len(storage.get_transactions(12345)) == 1

    cb_confirm = _make_callback(user, message, "clear_db_confirm")
    await handle_callback_clear_db(cb_confirm)
    cb_confirm.answer.assert_awaited_with("База очищена")
    assert len(storage.get_transactions(12345)) == 0


@pytest.mark.anyio
async def test_handle_callback_category(test_env: Path) -> None:
    """Тестирует нажатие на инлайн-кнопку категории (handle_callback_category)."""
    storage = ExpenseStorage(test_env)
    storage.init_db()
    storage.add_transaction(
        12345,
        Transaction(
            date=date.today(),
            category=" Еда ",
            amount=400.0,
            description="Кафе",
        ),
    )

    user = User(id=12345, is_bot=False, first_name="Test")
    message = _make_message(user)
    cb = _make_callback(user, message, "cat:week:еда")

    await handle_callback_category(cb)
    cb.answer.assert_awaited_once()
    message.answer.assert_awaited()


@pytest.mark.anyio
@patch("src.bot.parse_receipt_image")
async def test_handle_photo(mock_parse: MagicMock, test_env: Path) -> None:
    """Тестирует handle_photo с подменой parse_receipt_image и загрузки файла."""
    mock_parse.return_value = [
        Transaction(
            date=date(2026, 12, 10),
            category="Супермаркет",
            amount=1000.0,
            description="Продукты",
        )
    ]

    user = User(id=12345, is_bot=False, first_name="Test")
    message = _make_message(user)
    message.photo = [MagicMock(file_id="file-123")]

    bot = AsyncMock()
    file_info = MagicMock(file_path="photos/file-123.jpg")
    bot.get_file.return_value = file_info

    await handle_photo(message, bot)

    bot.get_file.assert_awaited_once_with("file-123")
    bot.download_file.assert_awaited_once()

    storage = ExpenseStorage(test_env)
    txs = storage.get_transactions(12345)
    assert len(txs) == 1
    assert txs[0].amount == 1000.0
    assert txs[0].category == "Супермаркет"


@pytest.mark.anyio
@patch("src.bot.parse_expense_text")
async def test_handle_text_expense(mock_parse: MagicMock, test_env: Path) -> None:
    """Тестирует handle_text_expense с подменой parse_expense_text."""
    mock_parse.return_value = [
        Transaction(
            date=date(2026, 12, 11),
            category="Транспорт",
            amount=150.0,
            description="Такси",
        )
    ]

    user = User(id=12345, is_bot=False, first_name="Test")
    message = _make_message(user, text="Такси 150")

    await handle_text_expense(message)

    mock_parse.assert_called_once()
    storage = ExpenseStorage(test_env)
    txs = storage.get_transactions(12345)
    assert len(txs) == 1
    assert txs[0].amount == 150.0
    assert txs[0].category == "Транспорт"


@pytest.mark.anyio
async def test_fsm_period_input(test_env: Path) -> None:
    """Тестирует FSM-ввод периода (cmd_period_prompt и handle_period_input для дат и ошибок)."""
    user = User(id=12345, is_bot=False, first_name="Test")
    message = _make_message(user, text="🔍 Период")

    storage = ExpenseStorage(test_env)
    storage.init_db()
    storage.add_transaction(
        12345,
        Transaction(
            date=date(2026, 10, 5),
            category="Еда",
            amount=200.0,
            description="Обед",
        ),
    )

    state = MagicMock(spec=FSMContext)
    state.set_state = AsyncMock()
    state.clear = AsyncMock()

    await cmd_period_prompt(message, state)
    state.set_state.assert_awaited_once_with(PeriodStates.waiting_for_period)

    message.text = "01.10.2026 - 21.12.2026"
    await handle_period_input(message, state)
    state.clear.assert_awaited()
    message.answer.assert_awaited()

    message.text = "invalid_dates"
    await handle_period_input(message, state)
    assert message.answer.await_count >= 2
