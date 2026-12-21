"""Модуль тестов для распознавания чеков через vision_parser."""

from unittest.mock import MagicMock, patch

from src.schemas import ParsedTransaction, ReceiptParseResult
from vision_parser import parse_expense_text, parse_receipt_image


@patch("vision_parser.genai.Client")
def test_parse_receipt_image_success(
    mock_client_cls: MagicMock,
) -> None:
    """Тестирует успешное распознавание чека с моком GenAI Client."""
    mock_client = MagicMock()
    mock_client_cls.return_value = mock_client

    expected_tx = ParsedTransaction(
        date="2026-12-10",
        category="Супермаркет",
        amount=1250.0,
        description="Продукты",
    )
    expected_result = ReceiptParseResult(transactions=[expected_tx])

    mock_response = MagicMock()
    mock_response.parsed = expected_result
    mock_response.text = expected_result.model_dump_json()
    mock_client.models.generate_content.return_value = mock_response

    image_bytes = b"fake_image_bytes"
    result = parse_receipt_image(
        image_bytes=image_bytes,
        api_key="fake_api_key",
        proxy_url="http://proxy:3128",
    )

    assert len(result) == 1
    assert result[0].date.isoformat() == "2026-12-10"
    assert result[0].category == "Супермаркет"
    assert result[0].amount == 1250.0
    assert result[0].description == "Продукты"
    mock_client_cls.assert_called_once_with(
        api_key="fake_api_key",
    )
    mock_client.models.generate_content.assert_called_once()


@patch("vision_parser.genai.Client")
def test_parse_receipt_image_text_fallback(
    mock_client_cls: MagicMock,
) -> None:
    """Тестирует fallback, если parsed отсутствует."""
    mock_client = MagicMock()
    mock_client_cls.return_value = mock_client

    mock_response = MagicMock()
    mock_response.parsed = None
    mock_response.text = (
        '{"transactions": [{"date": "2026-12-11", "category": "Кафе", '
        '"amount": 450.5, "description": "Кофе"}, '
        '{"date": "invalid-date", "category": "Bad", "amount": 100}, '
        '{"date": "2026-12-11", "category": "Zero", "amount": 0}]}'
    )
    mock_client.models.generate_content.return_value = mock_response

    image_bytes = b"fake_image_bytes"
    result = parse_receipt_image(
        image_bytes=image_bytes,
        api_key="fake_api_key",
    )

    assert len(result) == 1
    assert result[0].date.isoformat() == "2026-12-11"
    assert result[0].category == "Кафе"
    assert result[0].amount == 450.5
    assert result[0].description == "Кофе"


@patch("vision_parser.genai.Client")
def test_parse_expense_text_success(
    mock_client_cls: MagicMock,
) -> None:
    """Тестирует успешный парсинг текстовых трат с моком GenAI Client."""
    mock_client = MagicMock()
    mock_client_cls.return_value = mock_client

    expected_tx = ParsedTransaction(
        date="2026-06-03",
        category="Кафе",
        amount=250.0,
        description="Кофе",
    )
    expected_result = ReceiptParseResult(transactions=[expected_tx])

    mock_response = MagicMock()
    mock_response.parsed = expected_result
    mock_response.text = expected_result.model_dump_json()
    mock_client.models.generate_content.return_value = mock_response

    text = "Кофе 250"
    result = parse_expense_text(
        text=text,
        api_key="fake_api_key",
        proxy_url="http://proxy:3128",
    )

    assert len(result) == 1
    assert result[0].date.isoformat() == "2026-06-03"
    assert result[0].category == "Кафе"
    assert result[0].amount == 250.0
    assert result[0].description == "Кофе"
    mock_client_cls.assert_called_once_with(
        api_key="fake_api_key",
    )
    mock_client.models.generate_content.assert_called_once()
