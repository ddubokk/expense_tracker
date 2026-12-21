"""Модуль схем данных.

Содержит Pydantic-модели для валидации транзакций и отчетов о расходах.
"""

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class Transaction(BaseModel):
    """Модель данных финансовой транзакции.

    Attributes:
        date: Дата совершения транзакции.
        category: Категория расхода.
        amount: Сумма транзакции (должна быть строго больше 0).
        description: Описание или примечание к транзакции.
        receipt_id: Уникальный идентификатор чека.
    """

    date: date
    category: str
    amount: float = Field(gt=0)
    description: str = ""
    receipt_id: str = ""


class ParsedTransaction(BaseModel):
    """Легкая модель транзакции для ответа Gemini без ограничений gt=0."""

    date: str
    category: str
    amount: float
    description: Optional[str] = None


class ReceiptParseResult(BaseModel):
    """Модель-обертка для результатов распознавания списка транзакций."""

    transactions: list[ParsedTransaction]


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
