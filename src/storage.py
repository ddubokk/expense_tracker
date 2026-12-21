"""Модуль хранилища данных на базе SQLite.

Обеспечивает сохранение и получение транзакций с использованием
параметризованных запросов.
"""

import contextlib
import sqlite3
from datetime import date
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
                    description TEXT NOT NULL,
                    receipt_id TEXT NOT NULL DEFAULT ''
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
                    user_id, date, category, amount, description, receipt_id
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    transaction.date.isoformat(),
                    transaction.category,
                    transaction.amount,
                    transaction.description,
                    transaction.receipt_id,
                ),
            )
            conn.commit()

    def add_transactions(
        self,
        user_id: int,
        transactions: list[Transaction],
    ) -> None:
        """Добавляет список транзакций

        (позиций чека) в базу данных.
        """
        if not transactions:
            return
        self.init_db()
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            cursor = conn.cursor()
            data = [
                (
                    user_id,
                    tx.date.isoformat(),
                    tx.category,
                    tx.amount,
                    tx.description,
                    tx.receipt_id,
                )
                for tx in transactions
            ]
            cursor.executemany(
                """
                INSERT INTO transactions (
                    user_id, date, category, amount, description, receipt_id
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                data,
            )
            conn.commit()

    def get_transactions(
        self,
        user_id: int,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[Transaction]:
        """Возвращает список транзакций пользователя

        с опциональной фильтрацией по датам.
        """
        self.init_db()
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            cursor = conn.cursor()
            query = """
                SELECT date, category, amount, description, receipt_id
                FROM transactions
                WHERE user_id = ?
            """
            params: list[object] = [user_id]

            if start_date is not None:
                query += " AND date >= ?"
                params.append(start_date.isoformat())
            if end_date is not None:
                query += " AND date <= ?"
                params.append(end_date.isoformat())

            query += " ORDER BY id ASC"

            cursor.execute(query, params)
            rows = cursor.fetchall()
            transactions = []
            for row in rows:
                d_str, category, amount, description, receipt_id = row
                d = date.fromisoformat(d_str)
                transactions.append(
                    Transaction(
                        date=d,
                        category=category,
                        amount=amount,
                        description=description,
                        receipt_id=receipt_id,
                    )
                )
            return transactions

    def delete_last_receipt(self, user_id: int) -> int:
        """Находит последний receipt_id пользователя,

        удаляет его записи и возвращает кол-во.
        """
        self.init_db()
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT receipt_id FROM transactions
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (user_id,),
            )
            row = cursor.fetchone()
            if not row:
                return 0

            receipt_id = row[0]
            if not receipt_id:
                cursor.execute(
                    """
                    DELETE FROM transactions
                    WHERE id = (
                        SELECT MAX(id) FROM transactions WHERE user_id = ?
                    )
                    """,
                    (user_id,),
                )
                deleted_count = cursor.rowcount
                conn.commit()
                return deleted_count if deleted_count > 0 else 0

            cursor.execute(
                """
                DELETE FROM transactions
                WHERE user_id = ? AND receipt_id = ?
                """,
                (user_id, receipt_id),
            )
            deleted_count = cursor.rowcount
            conn.commit()
            return deleted_count

    def delete_all_transactions(self, user_id: int) -> int:
        """Удаляет все транзакции конкретного пользователя

        и возвращает количество удаленных строк.
        """
        self.init_db()
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                DELETE FROM transactions
                WHERE user_id = ?
                """,
                (user_id,),
            )
            deleted_count = cursor.rowcount
            conn.commit()
            return deleted_count
