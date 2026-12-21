# Expense Tracker

Приложение на Python для учета и анализа личных расходов (через CSV-файлы и Telegram-бота). Проект использует Poetry для управления зависимостями, Pydantic для валидации данных, Google Gemini для распознавания чеков и Pytest для тестирования.

## Структура папок

```text
expense_tracker/
├── src/
│   ├── __init__.py
│   ├── analyzer.py     # Модуль агрегации и анализа расходов
│   ├── bot.py          # Telegram-бот (aiogram)
│   ├── config.py       # Конфигурация приложения (pydantic-settings)
│   ├── main.py         # Точка входа CLI
│   ├── parser.py       # Модуль чтения и валидации CSV
│   ├── schemas.py      # Pydantic-модели (Transaction, ExpenseReport)
│   ├── storage.py      # Хранилище данных SQLite
│   └── vision_parser.py# Модуль распознавания чеков (Google GenAI)
├── tests/
│   ├── test_config.py  # Тесты конфигурации
│   ├── test_core.py    # Юнит-тесты парсера и анализатора
│   ├── test_main.py    # Тесты CLI
│   ├── test_storage.py # Тесты хранилища SQLite
│   └── test_vision.py  # Тесты распознавания чеков
├── pyproject.toml      # Конфигурация проекта и зависимостей (Poetry)
├── poetry.lock         # Зафиксированные версии зависимостей
└── README.md           # Документация проекта
```

## Установка через Poetry

Убедитесь, что у вас установлены Python 3.9+ и [Poetry](https://python-poetry.org/).

1. Клонируйте репозиторий или перейдите в папку проекта.
2. Установите зависимости:
   ```bash
   poetry install
   ```

## Доступные команды бота

Бот поддерживает следующие команды для работы с расходами:

- `/start` — справка и приветствие.
- `/today` — отчет по расходам за сегодняшний день.
- `/week` — отчет по расходам за последние 7 дней.
- `/month` — отчет по расходам за текущий месяц.
- `/period YYYY-MM-DD YYYY-MM-DD` — отчет по расходам за произвольный период.
- `/report` — отчет по расходам за всё время.
- `/details <категория> [дата_нач] [дата_кон]` — детализация и список трат в выбранной категории.
- `/undo` — отмена (удаление) последнего добавленного чека.

1. Скопируйте файл `.env.example` в `.env`:
   ```bash
   cp .env.example .env
   ```
2. Заполните переменные окружения в файле `.env`:
   - `TELEGRAM_BOT_TOKEN` — токен вашего Telegram-бота, полученный от @BotFather.
   - `GEMINI_API_KEY` — API-ключ Google GenAI для распознавания чеков.
   - `ALLOWED_USER_IDS` — список Telegram ID пользователей через запятую (например, `123456789,987654321`), которым разрешено пользоваться ботом. Остальные запросы бот игнорирует.
   - `PROXY_URL` — прокси (опционально, например, `http://proxy.server:port` или `socks5://...`).
   - `DATABASE_PATH` — путь к файлу SQLite базы данных (по умолчанию `data/expenses.db`).

3. Запустите Telegram-бота:
   ```bash
   poetry run python -m src.bot
   ```

## Пример запуска CLI-утилиты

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
