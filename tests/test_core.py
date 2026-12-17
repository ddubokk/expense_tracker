from datetime import date
from pathlib import Path

import pytest

from src.parser import parse_expenses


def test_parse_expenses_valid(tmp_path):
    # Create a CSV file with valid data
    csv_path = tmp_path / "expenses.csv"
    csv_path.write_text("date,category,amount,description\n2026-12-01,Food,150.5,Lunch")

    # Parse the CSV
    transactions = parse_expenses(csv_path)

    # Assert the result is a list of Transaction objects
    assert isinstance(transactions, list)
    assert len(transactions) == 1
    transaction = transactions[0]
    assert transaction.date == date(2026, 12, 1)
    assert transaction.category == "Food"
    assert transaction.amount == 150.5
    assert transaction.description == "Lunch"
