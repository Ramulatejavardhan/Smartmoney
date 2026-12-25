"""Expense and income CRUD. Both share one implementation, built by `make_records_blueprint`."""
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from ..constants import EXPENSE_CATEGORIES, INCOME_CATEGORIES, PAYMENT_METHODS
from ..extensions import db
from ..forms import ExpenseForm, IncomeForm
from ..models import Expense, Income
from ..utils import escape_like, parse_date, to_money


def make_records_blueprint(name, model, form_class, meta, default_categories):
    bp = Blueprint(name, __name__, url_prefix=f"/{name}")

    def get_owned_or_404(record_id):
        record = db.session.execute(
            db.select(model).where(model.id == record_id, model.user_id == current_user.id)
        ).scalar_one_or_none()
        if record is None:
            abort(404)
        return record

    def category_options():
        used = db.session.scalars(
            db.select(model.category).where(model.user_id == current_user.id).distinct()).all()
        return sorted(set(default_categories) | set(used), key=str.lower)

    def filters_from_request():
        args = request.args
        start, end = parse_date(args.get("start")), parse_date(args.get("end"))
        filters = {"q": args.get("q", "").strip(), "category": args.get("category", "").strip(),
                   "start": start, "end": end}
        if meta["has_payment"]:
            method = args.get("payment_method", "").strip()
            filters["payment_method"] = method if method in PAYMENT_METHODS else ""
        return filters

    def conditions_for(filters):
        conds = [model.user_id == current_user.id]
        if filters["q"]:
            like = f"%{escape_like(filters['q'])}%"
            conds.append(model.title.ilike(like, escape="\\") | model.description.ilike(like, escape="\\"))
        if filters["category"]:
            conds.append(model.category == filters["category"])
        if filters["start"]:
            conds.append(model.date >= filters["start"])
        if filters["end"]:
            conds.append(model.date <= filters["end"])
        if filters.get("payment_method"):
            conds.append(model.payment_method == filters["payment_method"])
        return conds

    @bp.route("/")
    @login_required
    def index():
        filters = filters_from_request()
        for key in ("start", "end"):
            if request.args.get(key) and filters[key] is None:
                flash(f"Ignored an invalid {key} date.", "warning")
        conds = conditions_for(filters)
        page = request.args.get("page", 1, type=int)
        pagination = db.paginate(
            db.select(model).where(*conds).order_by(model.date.desc(), model.id.desc()),
            page=page, per_page=current_app.config["PER_PAGE"], error_out=False)
        filtered_total = db.session.scalar(db.select(func.coalesce(func.sum(model.amount), 0)).where(*conds))
        return render_template(
            "records/list.html", meta=meta, pagination=pagination, filters=filters,
            filtered_total=filtered_total, categories=category_options(),
            payment_methods=PAYMENT_METHODS,
            has_filters=any(v for v in filters.values()))

    def save_form(form, record):
        form.populate_obj(record)
        record.amount = to_money(record.amount)
        record.description = record.description or None
        db.session.add(record)
        db.session.commit()

    @bp.route("/add", methods=["GET", "POST"])
    @login_required
    def add():
        form = form_class()
        if form.validate_on_submit():
            record = model(user_id=current_user.id)
            save_form(form, record)
            flash(f"{meta['singular'].capitalize()} added.", "success")
            return redirect(url_for(f"{name}.index"))
        return render_template("records/form.html", meta=meta, form=form, categories=category_options(),
                               editing=False)

    @bp.route("/<int:record_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit(record_id):
        record = get_owned_or_404(record_id)
        form = form_class(obj=record)
        if form.validate_on_submit():
            save_form(form, record)
            flash(f"{meta['singular'].capitalize()} updated.", "success")
            return redirect(url_for(f"{name}.index"))
        return render_template("records/form.html", meta=meta, form=form, categories=category_options(),
                               editing=True)

    @bp.route("/<int:record_id>/delete", methods=["POST"])
    @login_required
    def delete(record_id):
        record = get_owned_or_404(record_id)
        db.session.delete(record)
        db.session.commit()
        flash(f"{meta['singular'].capitalize()} deleted.", "success")
        return redirect(url_for(f"{name}.index"))

    return bp


expenses_bp = make_records_blueprint(
    "expenses", Expense, ExpenseForm,
    {"name": "expenses", "singular": "expense", "plural": "Expenses", "has_payment": True,
     "icon": "bi-credit-card-2-front", "title_label": "Title"},
    EXPENSE_CATEGORIES)

income_bp = make_records_blueprint(
    "income", Income, IncomeForm,
    {"name": "income", "singular": "income", "plural": "Income", "has_payment": False,
     "icon": "bi-cash-coin", "title_label": "Source / title"},
    INCOME_CATEGORIES)
