"""Модуль схем данных.

Содержит Pydantic-модели для валидации транзакций и отчетов о расходах.
"""

from datetime import date

from pydantic import BaseModel, Field


class Transaction(BaseModel):
    """Модель данных финансовой транзакции.

    Attributes:
        date: Дата совершения транзакции.
        category: Категория расхода.
        amount: Сумма транзакции (должна быть строго больше 0).
        description: Описание или примечание к транзакции.
    """

    date: date
    category: str
    amount: float = Field(gt=0)
    description: str = ""


class ExpenseReport(BaseModel):
    """Модель итогового отчета по расходам.

    Attributes:
        total_amount: Общая сумма всех расходов.
        by_category: Словарь с суммами расходов по категориям.
        transactions_count: Общее количество успешно учтенных транзакций.
    """

    total_amount: float
    by_category: dict[str, float]
    transactions_count: int
