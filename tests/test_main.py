from unittest.mock import patch

from src.main import main


def test_main(tmp_path, capsys):
    csv_path = tmp_path / "expenses.csv"
    csv_path.write_text(
        "date,category,amount,description\n" "2026-12-01,Food,150.5,Lunch"
    )

    with patch(
        "sys.argv",
        ["main.py", str(csv_path)],
    ):
        main()

    captured = capsys.readouterr()
    assert "=== Отчет по расходам ===" in captured.out
    assert "Количество операций: 1" in captured.out
    assert "Общая сумма: 150.50" in captured.out
    assert "Food: 150.50" in captured.out
