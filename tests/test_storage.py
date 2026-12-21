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
        receipt_id="rec-1",
    )
    tx2 = Transaction(
        date=date(2026, 12, 5),
        category="Транспорт",
        amount=150.5,
        description="Метро",
        receipt_id="rec-2",
    )
    tx3 = Transaction(
        date=date(2026, 12, 10),
        category="Еда",
        amount=300.0,
        description="Хлеб",
        receipt_id="rec-2",
    )

    # Добавление транзакций (поодиночке и пакетно)
    storage.add_transaction(user_id, tx1)
    storage.add_transactions(user_id, [tx2, tx3])

    # Получение всех транзакций
    retrieved = storage.get_transactions(user_id)
    assert len(retrieved) == 3

    # Фильтрация по датам
    filtered = storage.get_transactions(
        user_id,
        start_date=date(2026, 12, 2),
        end_date=date(2026, 12, 8),
    )
    assert len(filtered) == 1
    assert filtered[0].description == "Метро"

    # Тестирование delete_last_receipt
    # Последний receipt_id это rec-2 (tx2 и tx3)
    deleted_cnt = storage.delete_last_receipt(user_id)
    assert deleted_cnt == 2

    remaining = storage.get_transactions(user_id)
    assert len(remaining) == 1
    assert remaining[0].description == "Обед"

    # Тестирование delete_all_transactions
    deleted_all_cnt = storage.delete_all_transactions(user_id)
    assert deleted_all_cnt == 1
    assert len(storage.get_transactions(user_id)) == 0

    # Получение транзакций для другого пользователя (должно быть пусто)
    other_user_retrieved = storage.get_transactions(999999)
    assert len(other_user_retrieved) == 0
