from datetime import datetime, timezone

from flask_login import UserMixin
from sqlalchemy.orm import declared_attr
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)

    expenses = db.relationship("Expense", back_populates="user", cascade="all, delete-orphan",
                               passive_deletes=True)
    incomes = db.relationship("Income", back_populates="user", cascade="all, delete-orphan",
                              passive_deletes=True)
    budgets = db.relationship("Budget", back_populates="user", cascade="all, delete-orphan",
                              passive_deletes=True)

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


class RecordMixin:
    """Columns shared by expenses and income so both can use the same views."""

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    category = db.Column(db.String(50), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    @declared_attr
    def user_id(cls):
        return db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                         nullable=False, index=True)


class Expense(RecordMixin, db.Model):
    __tablename__ = "expenses"

    payment_method = db.Column(db.String(30), nullable=False, default="Cash")
    user = db.relationship("User", back_populates="expenses")


class Income(RecordMixin, db.Model):
    __tablename__ = "income"

    user = db.relationship("User", back_populates="incomes")


class Budget(db.Model):
    """Monthly budget. category == '' means the overall monthly budget."""

    __tablename__ = "budgets"
    __table_args__ = (db.UniqueConstraint("user_id", "category", name="uq_budget_user_category"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                        nullable=False, index=True)
    category = db.Column(db.String(50), nullable=False, default="")
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    updated_at = db.Column(db.DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)
    user = db.relationship("User", back_populates="budgets")
