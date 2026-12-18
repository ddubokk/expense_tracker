"""Модуль парсинга данных.

Отвечает за чтение CSV-файлов и валидацию строк в модели транзакций.
"""

import csv
import logging
from pathlib import Path

from pydantic import ValidationError

from src.schemas import Transaction

logger = logging.getLogger(__name__)


def parse_expenses(file_path: Path) -> list[Transaction]:
    """Парсит CSV-файл с расходами и возвращает список транзакций.

    Args:
        file_path: Путь к CSV-файлу с данными о расходах.

    Returns:
        Список объектов Transaction, прошедших валидацию.

    Raises:
        Exception: При критических ошибках чтения файла.
    """
    transactions: list[Transaction] = []
    try:
        with file_path.open(encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                try:
                    # Валидация словаря строки CSV через Pydantic-модель
                    transaction = Transaction.model_validate(row)
                    transactions.append(transaction)
                except ValidationError as e:
                    # Пропуск битых строк (неверный формат или данные)
                    error_msg_parts = []
                    for err in e.errors():
                        msg = err["msg"]
                        if err["loc"]:
                            msg = f"{err['loc'][0]}: {msg}"
                        error_msg_parts.append(msg)
                    error_messages = ", ".join(error_msg_parts)
                    logger.warning(
                        "Validation error in row %s: %s",
                        row,
                        error_messages,
                    )
                except KeyError as e:
                    # Пропуск строк с отсутствующими колонками
                    logger.warning(f"Missing column {e} in row {row}")
    except Exception as e:
        logger.error(f"Error reading file {file_path}: {e}")
    return transactions
