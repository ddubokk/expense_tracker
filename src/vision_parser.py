"""Модуль распознавания чеков с помощью Google GenAI."""

import os
from typing import Any, Optional

from google import genai
from google.genai import types
from pydantic import ValidationError

from src.schemas import ReceiptParseResult, Transaction


def _convert_and_filter_transactions(
    parsed_transactions: list[Any],
) -> list[Transaction]:
    """Конвертирует и валидирует сырые транзакции, пропуская некорректные."""
    valid_transactions: list[Transaction] = []
    for item in parsed_transactions:
        try:
            validated = Transaction.model_validate(item.model_dump())
            valid_transactions.append(validated)
        except ValidationError:
            continue
    return valid_transactions


def parse_receipt_image(
    image_bytes: bytes,
    api_key: str,
    proxy_url: Optional[str] = None,
) -> list[Transaction]:
    """Распознает чек или скриншот истории с фотографии.

    Args:
        image_bytes: Байты изображения чека/скриншота.
        api_key: Ключ API Google GenAI.
        proxy_url: URL прокси (опционально).

    Returns:
        Список объектов Transaction с извлеченными данными.
    """
    if proxy_url:
        os.environ["HTTPS_PROXY"] = proxy_url
        os.environ["HTTP_PROXY"] = proxy_url

    client = genai.Client(api_key=api_key)

    prompt = (
        "Текущий год — 2026. "
        "На фотографии товарный/кассовый чек с перечнем позиций "
        "(хлеб, молоко, шампунь и т.д.) или банковский скриншот "
        "без списка товаров (тогда извлеки каждую операцию по названию "
        "магазина/перевода). "
        "Извлеки каждую отдельную позицию/операцию как отдельный объект: "
        "название товара/операции в description, итоговую стоимость "
        "позиции (с учётом скидок/количества) в amount, категорию "
        "(Продукты, Аптеки, Бытовая химия, Транспорт, Кафе и т.д.) "
        "в category, и дату в формате YYYY-MM-DD "
        "(не путай заломы бумаги с 2011 годом, текущий год 2026). "
        "Верни строго в формате JSON по схеме ReceiptParseResult."
    )

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=[
            types.Part.from_bytes(
                data=image_bytes,
                mime_type="image/jpeg",
            ),
            prompt,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ReceiptParseResult,
            temperature=0.1,
        ),
    )

    if isinstance(response.parsed, ReceiptParseResult):
        return _convert_and_filter_transactions(
            response.parsed.transactions,
        )

    if response.text and isinstance(response.text, str):
        parsed_result = ReceiptParseResult.model_validate_json(
            response.text,
        )
        return _convert_and_filter_transactions(
            parsed_result.transactions,
        )

    raise ValueError("Не удалось распознать транзакции из ответа модели.")
