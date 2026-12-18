from datetime import date

from src.analyzer import analyze_expenses
from src.parser import parse_expenses
from src.schemas import Transaction


def test_parse_expenses_valid(
    tmp_path,
):
    # Create a CSV file with valid data
    csv_path = tmp_path / "expenses.csv"
    csv_path.write_text(
        "date,category,amount,description\n" "2026-12-01,Food,150.5,Lunch"
    )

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


def test_parse_expenses_invalid_row(tmp_path, caplog):
    csv_path = tmp_path / "invalid.csv"
    csv_path.write_text(
        "date,category,amount,description\n" "invalid_date,Food,-10,Bad data"
    )

    transactions = parse_expenses(csv_path)
    assert len(transactions) == 0
    assert "Validation error" in caplog.text


def test_parse_expenses_missing_file(
    tmp_path,
):
    missing_path = tmp_path / "non_existent.csv"
    transactions = parse_expenses(missing_path)
    assert len(transactions) == 0


def test_analyze_expenses_non_empty():
    t1 = Transaction(
        date=date(2026, 12, 1),
        category="Food",
        amount=100.0,
        description="Lunch",
    )
    t2 = Transaction(
        date=date(2026, 12, 2),
        category="Transport",
        amount=50.0,
        description="Bus",
    )
    report = analyze_expenses([t1, t2])

    assert report.total_amount == 150.0
    assert report.transactions_count == 2
    assert report.by_category == {
        "Food": 100.0,
        "Transport": 50.0,
    }


def test_analyze_expenses_empty():
    report = analyze_expenses([])
    assert report.total_amount == 0.0
    assert report.transactions_count == 0
    assert report.by_category == {}
