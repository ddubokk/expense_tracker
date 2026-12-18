# Expense Tracker

Консольное приложение на Python для анализа личных расходов из CSV-файлов. Проект использует Poetry для управления зависимостями, Pydantic для валидации данных и Pytest для тестирования.

## Структура папок

```text
expense_tracker/
├── src/
│   ├── __init__.py
│   ├── analyzer.py   # Модуль агрегации и анализа расходов
│   ├── main.py       # Точка входа CLI
│   ├── parser.py     # Модуль чтения и валидации CSV
│   └── schemas.py    # Pydantic-модели (Transaction, ExpenseReport)
├── tests/
│   ├── test_core.py  # Юнит-тесты парсера и анализатора
│   └── test_main.py  # Тесты CLI
├── pyproject.toml    # Конфигурация проекта и зависимостей (Poetry)
├── poetry.lock       # Зафиксированные версии зависимостей
└── README.md         # Документация проекта
```

## Установка через Poetry

Убедитесь, что у вас установлены Python 3.9+ и [Poetry](https://python-poetry.org/).

1. Клонируйте репозиторий или перейдите в папку проекта.
2. Установите зависимости:
   ```bash
   poetry install
   ```

## Пример запуска из терминала

Для запуска утилиты подготовьте CSV-файл (например, `expenses.csv`) со следующим содержимым:

```csv
date,category,amount,description
2026-12-01,Food,1500.50,Supermarket
2026-12-02,Transport,450.00,Taxi
2026-12-03,Food,300.25,Cafe
```

Запустите утилиту через Poetry:
```bash
poetry run python -m src.main expenses.csv
```

Пример вывода:
```text
=== Отчет по расходам ===
Количество операций: 3
Общая сумма: 2250.75
Категории:
  - Food: 1800.75
  - Transport: 450.00
```

## Проверка линтеров и тестов

Для проверки кода линтерами (isort, black, flake8, mypy) и запуска тестов с отчетом о покрытии выполните команду:

```bash
poetry run isort . ; poetry run black . ; poetry run flake8 src tests ; poetry run mypy src ; poetry run pytest --cov=src
```
