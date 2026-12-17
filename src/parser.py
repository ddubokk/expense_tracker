import csv
import logging
from pathlib import Path

from pydantic import ValidationError

from src.schemas import Transaction

logger = logging.getLogger(__name__)


def parse_expenses(file_path: Path) -> list[Transaction]:
    transactions: list[Transaction] = []
    try:
        with file_path.open(encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                try:
                    transaction = Transaction(**row)
                    transactions.append(transaction)
                except ValidationError as e:
                    logger.warning(f"Validation error in row {row}: {e}")
                except KeyError as e:
                    logger.warning(f"Missing column {e} in row {row}")
    except Exception as e:
        logger.error(f"Error reading file {file_path}: {e}")
    return transactions
