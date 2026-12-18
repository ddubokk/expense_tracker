from unittest.mock import patch

from src.main import main


def test_main(tmp_path):
    csv_path = tmp_path / "expenses.csv"
    csv_path.write_text(
        "date,category,amount,description\n" "2026-12-01,Food,150.5,Lunch"
    )

    with patch(
        "sys.argv",
        ["main.py", str(csv_path)],
    ):
        main()
