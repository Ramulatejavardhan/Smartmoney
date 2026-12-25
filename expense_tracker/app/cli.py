"""Command line helpers: `flask init-db` and `flask import-legacy`."""
import json
from decimal import Decimal, InvalidOperation

import click

from .constants import OVERALL_BUDGET
from .extensions import db
from .models import Budget, Expense, Income, User
from .utils import parse_date, to_money


def register_cli(app):
    @app.cli.command("init-db")
    def init_db():
        """Create all tables (safe to run again; existing tables are kept)."""
        db.create_all()
        click.echo("Database tables are ready.")

    @app.cli.command("import-legacy")
    @click.option("--email", required=True, help="Email of the registered user who will own the records.")
    @click.option("--transactions", "tx_file", type=click.Path(exists=True, dir_okay=False),
                  help="transactions.json from the original command line app.")
    @click.option("--budgets", "budget_file", type=click.Path(exists=True, dir_okay=False),
                  help="budgets.json from the original command line app.")
    def import_legacy(email, tx_file, budget_file):
        """Import data saved by the original JSON based command line app."""
        user = db.session.execute(db.select(User).where(User.email == email.strip().lower())).scalar_one_or_none()
        if user is None:
            raise click.ClickException(f"No user with email {email}. Register in the web app first.")

        added = skipped = 0
        if tx_file:
            with open(tx_file, encoding="utf-8") as fh:
                items = json.load(fh)
            for item in items:
                try:
                    day = parse_date(item["date"])
                    amount = to_money(Decimal(str(item["amount"])))
                    category = str(item["category"]).strip()[:50]
                    kind = str(item["type"]).strip().lower()
                    description = str(item.get("description", "")).strip()
                    if not day or amount <= 0 or not category or kind not in ("income", "expense"):
                        raise ValueError
                except (KeyError, ValueError, InvalidOperation, TypeError):
                    skipped += 1
                    continue
                fields = dict(user_id=user.id, title=(description or category)[:120], amount=amount,
                              category=category, date=day, description=description or None)
                db.session.add(Expense(payment_method="Other", **fields) if kind == "expense" else Income(**fields))
                added += 1

        budgets = 0
        if budget_file:
            with open(budget_file, encoding="utf-8") as fh:
                data = json.load(fh)
            for category, amount in data.items():
                try:
                    value = to_money(Decimal(str(amount)))
                except InvalidOperation:
                    continue
                category = str(category).strip()[:50] or OVERALL_BUDGET
                budget = db.session.execute(db.select(Budget).where(
                    Budget.user_id == user.id, Budget.category == category)).scalar_one_or_none()
                if budget is None:
                    budget = Budget(user_id=user.id, category=category)
                    db.session.add(budget)
                budget.amount = value
                budgets += 1
        db.session.commit()
        click.echo(f"Imported {added} transactions ({skipped} skipped) and {budgets} budgets.")
