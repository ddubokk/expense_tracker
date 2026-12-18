"""Модуль хранилища данных на базе SQLite.

Обеспечивает сохранение и получение транзакций с использованием
параметризованных запросов.
"""

import contextlib
import sqlite3
from pathlib import Path

from src.schemas import Transaction


class ExpenseStorage:
    """Класс для управления хранилищем расходов в SQLite."""

    def __init__(self, db_path: Path | str) -> None:
        """Инициализирует хранилище с указанным путем к БД."""
        self.db_path = Path(db_path)

    def init_db(self) -> None:
        """Создает необходимые таблицы, если они не существуют."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    date TEXT NOT NULL,
                    category TEXT NOT NULL,
                    amount REAL NOT NULL,
                    description TEXT NOT NULL
                )
                """)
            conn.commit()

    def add_transaction(self, user_id: int, transaction: Transaction) -> None:
        """Добавляет новую транзакцию в базу данных."""
        self.init_db()
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO transactions (
                    user_id, date, category, amount, description
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    transaction.date.isoformat(),
                    transaction.category,
                    transaction.amount,
                    transaction.description,
                ),
            )
            conn.commit()

    def get_transactions(self, user_id: int) -> list[Transaction]:
        """Возвращает список всех транзакций пользователя."""
        self.init_db()
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT date, category, amount, description
                FROM transactions
                WHERE user_id = ?
                ORDER BY id ASC
                """,
                (user_id,),
            )
            rows = cursor.fetchall()
            transactions = []
            for row in rows:
                from datetime import date as date_cls

                d_str, category, amount, description = row
                d = date_cls.fromisoformat(d_str)
                transactions.append(
                    Transaction(
                        date=d,
                        category=category,
                        amount=amount,
                        description=description,
                    )
                )
            return transactions
