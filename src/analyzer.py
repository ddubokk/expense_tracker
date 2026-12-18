"""Модуль анализа расходов.

Содержит логику агрегации транзакций и формирования итоговых отчетов.
"""

from src.schemas import ExpenseReport, Transaction


def analyze_expenses(transactions: list[Transaction]) -> ExpenseReport:
    """Анализирует список транзакций и формирует сводный отчет.

    Args:
        transactions: Список валидированных объектов Transaction.

    Returns:
        Объект ExpenseReport с общей суммой, разбивкой и количеством.
    """
    total_sum = 0.0
    category_sums: dict[str, float] = {}
    transaction_count = 0

    for transaction in transactions:
        total_sum += transaction.amount
        category = transaction.category
        if category in category_sums:
            category_sums[category] += transaction.amount
        else:
            category_sums[category] = transaction.amount
        transaction_count += 1

    # Округление сумм до 2 знаков для точности
    total_sum = round(total_sum, 2)
    for category in category_sums:
        category_sums[category] = round(category_sums[category], 2)

    return ExpenseReport(
        total_amount=total_sum,
        by_category=category_sums,
        transactions_count=transaction_count,
    )
