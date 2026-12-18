"""Главный модуль приложения (CLI).

Точка входа для запуска утилиты учета расходов из командной строки.
"""

import argparse
import logging
from pathlib import Path

from src.analyzer import analyze_expenses
from src.parser import parse_expenses

logging.basicConfig(level=logging.INFO)


def main() -> None:
    """Главная функция интерфейса командной строки (CLI).

    Считывает аргументы, запускает парсинг и анализ,
    а затем выводит отчет.
    """
    parser = argparse.ArgumentParser(description="Expense Tracker CLI")
    parser.add_argument(
        "file_path",
        type=Path,
        help="Path to the expense file",
    )
    args = parser.parse_args()

    transactions = parse_expenses(args.file_path)
    report = analyze_expenses(transactions)
    print(report)


if __name__ == "__main__":
    main()
