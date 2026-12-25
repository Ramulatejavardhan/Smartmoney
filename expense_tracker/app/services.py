"""Read-only queries behind the dashboard, budgets and reports. Every query is scoped to a user."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func

from .constants import BUDGET_WARNING_PERCENT, OVERALL_BUDGET, UNUSUAL_SPENDING_FACTOR
from .extensions import db
from .models import Budget, Expense, Income
from .utils import add_months, month_bounds

ZERO = Decimal("0")


def _in_range(model, user_id, start=None, end=None):
    conditions = [model.user_id == user_id]
    if start:
        conditions.append(model.date >= start)
    if end:
        conditions.append(model.date <= end)
    return conditions


def total(model, user_id, start=None, end=None) -> Decimal:
    value = db.session.scalar(
        db.select(func.coalesce(func.sum(model.amount), 0)).where(*_in_range(model, user_id, start, end)))
    return Decimal(value)


def totals(user_id, start=None, end=None):
    income = total(Income, user_id, start, end)
    expense = total(Expense, user_id, start, end)
    return income, expense


def category_totals(model, user_id, start=None, end=None):
    """[(category, total)] sorted by total descending."""
    rows = db.session.execute(
        db.select(model.category, func.sum(model.amount))
        .where(*_in_range(model, user_id, start, end))
        .group_by(model.category)).all()
    return sorted(((c, Decimal(t)) for c, t in rows), key=lambda r: (-r[1], r[0]))


def daily_totals(model, user_id, start=None, end=None):
    rows = db.session.execute(
        db.select(model.date, func.sum(model.amount))
        .where(*_in_range(model, user_id, start, end))
        .group_by(model.date)).all()
    return {d: Decimal(t) for d, t in rows}


def monthly_series(user_id, months=6, today=None):
    """Income and expense per month for the last `months` months, oldest first."""
    today = today or date.today()
    keys = [add_months(today.year, today.month, -i) for i in range(months - 1, -1, -1)]
    start = month_bounds(*keys[0])[0]
    out = {}
    for name, model in (("income", Income), ("expense", Expense)):
        buckets = defaultdict(lambda: ZERO)
        for day, amount in daily_totals(model, user_id, start, today).items():
            buckets[(day.year, day.month)] += amount
        out[name] = [float(buckets[k]) for k in keys]
    labels = [date(y, m, 1).strftime("%b %Y") for y, m in keys]
    return {"labels": labels, "income": out["income"], "expense": out["expense"]}


def spending_trend(user_id, days=30, today=None):
    today = today or date.today()
    start = today - timedelta(days=days - 1)
    per_day = daily_totals(Expense, user_id, start, today)
    dates = [start + timedelta(days=i) for i in range(days)]
    return {"labels": [d.strftime("%d %b") for d in dates],
            "values": [float(per_day.get(d, ZERO)) for d in dates]}


def recent_transactions(user_id, limit=8):
    items = []
    for kind, model in (("expense", Expense), ("income", Income)):
        rows = db.session.scalars(
            db.select(model).where(model.user_id == user_id)
            .order_by(model.date.desc(), model.id.desc()).limit(limit)).all()
        items.extend({"kind": kind, "id": r.id, "title": r.title, "category": r.category,
                      "date": r.date, "amount": r.amount, "created_at": r.created_at} for r in rows)
    items.sort(key=lambda i: (i["date"], i["created_at"], i["id"]), reverse=True)
    return items[:limit]


def budget_status(user_id, year, month):
    """Budget usage for one month. Overall budget first, then categories A-Z."""
    start, end = month_bounds(year, month)
    budgets = db.session.scalars(db.select(Budget).where(Budget.user_id == user_id)).all()
    if not budgets:
        return []
    spent_by_cat = defaultdict(lambda: ZERO)
    for c, t in category_totals(Expense, user_id, start, end):
        spent_by_cat[c.lower()] += t  # 'food' and 'Food' count together
    overall_spent = total(Expense, user_id, start, end)
    result = []
    for b in budgets:
        spent = overall_spent if b.category == OVERALL_BUDGET else spent_by_cat[b.category.lower()]
        percent = float(spent / b.amount * 100) if b.amount else 0.0
        if spent > b.amount:
            state = "exceeded"
        elif percent >= BUDGET_WARNING_PERCENT:
            state = "warning"
        else:
            state = "ok"
        result.append({"id": b.id, "category": b.category, "label": b.category or "Overall monthly budget",
                       "budget": b.amount, "spent": spent, "percent": percent, "state": state,
                       "remaining": b.amount - spent, "over": spent - b.amount})
    result.sort(key=lambda r: (r["category"] != OVERALL_BUDGET, r["category"].lower()))
    return result


def unusual_spending(user_id):
    """Categories where the latest month's spend is >30% above the usual monthly average.

    Same rule as the original CLI: the latest month with any expense is compared with the
    average of the earlier months in which that category had spending.
    """
    rows = db.session.execute(
        db.select(Expense.date, Expense.category, func.sum(Expense.amount))
        .where(Expense.user_id == user_id).group_by(Expense.date, Expense.category)).all()
    if not rows:
        return None, []
    per_cat_month = defaultdict(lambda: defaultdict(lambda: ZERO))
    for day, category, amount in rows:
        per_cat_month[category][(day.year, day.month)] += Decimal(amount)
    latest = max(m for months in per_cat_month.values() for m in months)
    findings = []
    for category, months in per_cat_month.items():
        current = months.get(latest)
        previous = [v for m, v in months.items() if m != latest]
        if current is None or not previous:
            continue
        average = sum(previous) / len(previous)
        if average > 0 and current > average * Decimal(str(UNUSUAL_SPENDING_FACTOR)):
            findings.append({"category": category, "average": average, "current": current,
                             "increase": float((current / average - 1) * 100)})
    findings.sort(key=lambda f: -f["increase"])
    return date(latest[0], latest[1], 1), findings


def dashboard_data(user_id, today=None):
    today = today or date.today()
    start, end = month_bounds(today.year, today.month)
    py, pm = add_months(today.year, today.month, -1)
    prev_start, prev_end = month_bounds(py, pm)

    total_income, total_expense = totals(user_id)
    month_expense = total(Expense, user_id, start, end)
    prev_expense = total(Expense, user_id, prev_start, prev_end)
    month_cats = category_totals(Expense, user_id, start, end)
    change = None
    if prev_expense > 0:
        change = float((month_expense - prev_expense) / prev_expense * 100)

    budgets = budget_status(user_id, today.year, today.month)
    return {
        "total_income": total_income, "total_expense": total_expense,
        "balance": total_income - total_expense,
        "month_label": today.strftime("%B %Y"),
        "month_expense": month_expense, "prev_expense": prev_expense, "change_percent": change,
        "top_category": month_cats[0] if month_cats else None,
        "recent": recent_transactions(user_id),
        "budgets": budgets,
        "overall_budget": next((b for b in budgets if b["category"] == OVERALL_BUDGET), None),
        "exceeded": [b for b in budgets if b["state"] == "exceeded"],
        "charts": {
            "categories": {"labels": [c for c, _ in month_cats], "values": [float(t) for _, t in month_cats]},
            "monthly": monthly_series(user_id, 6, today),
            "trend": spending_trend(user_id, 30, today),
        },
    }
