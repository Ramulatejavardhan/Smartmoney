"""Shared constants. Categories are suggestions only: users may type their own."""

EXPENSE_CATEGORIES = [
    "Food", "Rent", "Transport", "Utilities", "Health", "Shopping",
    "Entertainment", "Education", "Travel", "Other",
]
INCOME_CATEGORIES = ["Salary", "Freelance", "Business", "Investments", "Gift", "Other"]
PAYMENT_METHODS = ["Cash", "Card", "UPI", "Bank Transfer", "Other"]

CURRENCY_SYMBOL = "₹"
# Spending at or above this share of a budget triggers a "nearly used up" warning.
BUDGET_WARNING_PERCENT = 80
# A category is "unusual" when this month's spend exceeds its usual monthly average by 30%.
UNUSUAL_SPENDING_FACTOR = 1.3
# Budget rows with this category apply to total monthly spending.
OVERALL_BUDGET = ""
