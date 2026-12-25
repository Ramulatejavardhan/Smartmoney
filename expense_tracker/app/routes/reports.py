import csv
import io
from datetime import date

from flask import Blueprint, Response, flash, render_template, request
from flask_login import current_user, login_required

from .. import services
from ..models import Expense, Income
from ..extensions import db
from ..utils import csv_safe, month_bounds, add_months, parse_date

bp = Blueprint("reports", __name__, url_prefix="/reports")


def _range_from_request():
    """Date range from ?start&end, defaulting to the current month."""
    today = date.today()
    start, end = parse_date(request.args.get("start")), parse_date(request.args.get("end"))
    if (request.args.get("start") and not start) or (request.args.get("end") and not end):
        flash("Ignored an invalid date.", "warning")
    if not start and not end:
        start, end = month_bounds(today.year, today.month)
    if start and end and start > end:
        flash("Start date was after end date, so the dates were swapped.", "warning")
        start, end = end, start
    return start, end


def _with_share(rows):
    grand = sum((t for _, t in rows), start=0)
    return [{"category": c, "total": t, "percent": float(t / grand * 100) if grand else 0.0} for c, t in rows]


@bp.route("/")
@login_required
def index():
    start, end = _range_from_request()
    uid = current_user.id
    income, expense = services.totals(uid, start, end)
    exp_cats = services.category_totals(Expense, uid, start, end)
    exp_days = services.daily_totals(Expense, uid, start, end)
    inc_days = services.daily_totals(Income, uid, start, end)
    days = [{"date": d, "income": inc_days.get(d, 0), "expense": exp_days.get(d, 0),
             "net": inc_days.get(d, 0) - exp_days.get(d, 0)}
            for d in sorted(set(exp_days) | set(inc_days), reverse=True)]
    latest_month, unusual = services.unusual_spending(uid)
    today = date.today()
    ly, lm = add_months(today.year, today.month, -1)
    quick = {
        "this_month": month_bounds(today.year, today.month),
        "last_month": month_bounds(ly, lm),
        "this_year": (date(today.year, 1, 1), date(today.year, 12, 31)),
    }
    return render_template(
        "reports.html", start=start, end=end, income=income, expense=expense, balance=income - expense,
        expense_categories=_with_share(exp_cats),
        income_categories=_with_share(services.category_totals(Income, uid, start, end)),
        days=days, top_category=exp_cats[0] if exp_cats else None,
        unusual=unusual, unusual_month=latest_month, quick=quick)


@bp.route("/export.csv")
@login_required
def export_csv():
    """CSV of transactions. Optional: ?type=expenses|income, ?start=, ?end= (YYYY-MM-DD)."""
    start, end = parse_date(request.args.get("start")), parse_date(request.args.get("end"))
    kind = request.args.get("type", "all")
    rows = []
    for name, model, label in (("expenses", Expense, "Expense"), ("income", Income, "Income")):
        if kind not in ("all", name):
            continue
        conds = [model.user_id == current_user.id]
        if start:
            conds.append(model.date >= start)
        if end:
            conds.append(model.date <= end)
        for r in db.session.scalars(db.select(model).where(*conds)):
            rows.append((r.date, r.id, label, r.title, r.category, getattr(r, "payment_method", ""),
                         f"{r.amount:.2f}", r.description or ""))
    rows.sort(key=lambda r: (r[0], r[1]), reverse=True)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Date", "Type", "Title", "Category", "Payment method", "Amount", "Description"])
    for day, _, label, title, category, method, amount, description in rows:
        writer.writerow([day.isoformat(), label, csv_safe(title), csv_safe(category), csv_safe(method),
                         amount, csv_safe(description)])
    filename = f"transactions-{date.today().isoformat()}.csv"
    return Response("\ufeff" + buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
