"""Модуль тестов для хранилища данных SQLite."""

from datetime import date
from pathlib import Path

from schemas import Transaction
from storage import ExpenseStorage


def test_expense_storage(tmp_path: Path) -> None:
    """Тестирует инициализацию БД, добавление и получение транзакций."""
    db_file = tmp_path / "test_expenses.db"
    storage = ExpenseStorage(db_file)

    # Инициализация БД
    storage.init_db()
    assert db_file.exists()

    user_id = 123456
    tx1 = Transaction(
        date=date(2026, 12, 1),
        category="Еда",
        amount=500.0,
        description="Обед",
    )
    tx2 = Transaction(
        date=date(2026, 12, 2),
        category="Транспорт",
        amount=150.5,
        description="Метро",
    )

    # Добавление транзакций
    storage.add_transaction(user_id, tx1)
    storage.add_transaction(user_id, tx2)

    # Получение транзакций для правильного пользователя
    retrieved = storage.get_transactions(user_id)
    assert len(retrieved) == 2
    assert retrieved[0].category == "Еда"
    assert retrieved[0].amount == 500.0
    assert retrieved[0].description == "Обед"
    assert retrieved[0].date == date(2026, 12, 1)

    assert retrieved[1].category == "Транспорт"
    assert retrieved[1].amount == 150.5
    assert retrieved[1].description == "Метро"
    assert retrieved[1].date == date(2026, 12, 2)

    # Получение транзакций для другого пользователя (должно быть пусто)
    other_user_retrieved = storage.get_transactions(999999)
    assert len(other_user_retrieved) == 0
