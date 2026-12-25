from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from .. import services
from ..constants import EXPENSE_CATEGORIES, OVERALL_BUDGET
from ..extensions import db
from ..forms import BudgetForm
from ..models import Budget, Expense
from ..utils import to_money

bp = Blueprint("budgets", __name__, url_prefix="/budgets")


def _category_suggestions():
    used = db.session.scalars(db.select(Expense.category).where(Expense.user_id == current_user.id).distinct()).all()
    return sorted(set(EXPENSE_CATEGORIES) | set(used), key=str.lower)


@bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    form = BudgetForm()
    if form.validate_on_submit():
        category = form.category.data or OVERALL_BUDGET
        budget = db.session.execute(
            db.select(Budget).where(Budget.user_id == current_user.id, Budget.category == category)
        ).scalar_one_or_none()
        if budget is None:  # set or update, like the original "Set/Update Budget"
            budget = Budget(user_id=current_user.id, category=category)
            db.session.add(budget)
        budget.amount = to_money(form.amount.data)
        db.session.commit()
        flash("Budget saved.", "success")
        return redirect(url_for("budgets.index"))
    today = date.today()
    return render_template("budgets.html", form=form, status=services.budget_status(current_user.id, today.year, today.month),
                           month_label=today.strftime("%B %Y"), categories=_category_suggestions())


@bp.route("/<int:budget_id>/delete", methods=["POST"])
@login_required
def delete(budget_id):
    budget = db.session.execute(
        db.select(Budget).where(Budget.id == budget_id, Budget.user_id == current_user.id)).scalar_one_or_none()
    if budget is None:
        abort(404)
    db.session.delete(budget)
    db.session.commit()
    flash("Budget removed.", "success")
    return redirect(url_for("budgets.index"))
