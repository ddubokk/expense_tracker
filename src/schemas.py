from datetime import date

from pydantic import BaseModel, Field


class Transaction(BaseModel):
    date: date
    category: str
    amount: float = Field(gt=0)
    description: str = ""


class ExpenseReport(BaseModel):
    total_amount: float
    by_category: dict[str, float]
    transactions_count: int
