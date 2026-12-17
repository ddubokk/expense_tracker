from src.schemas import ExpenseReport, Transaction


def analyze_expenses(transactions: list[Transaction]) -> ExpenseReport:
    total_sum = 0.0
    category_sums = {}
    transaction_count = 0

    for transaction in transactions:
        total_sum += transaction.amount
        category = transaction.category
        if category in category_sums:
            category_sums[category] += transaction.amount
        else:
            category_sums[category] = transaction.amount
        transaction_count += 1

    total_sum = round(total_sum, 2)
    for category in category_sums:
        category_sums[category] = round(category_sums[category], 2)

    return ExpenseReport(
        total_sum=total_sum,
        category_sums=category_sums,
        transaction_count=transaction_count,
    )
