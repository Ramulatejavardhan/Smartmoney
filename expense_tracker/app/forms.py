from datetime import date
from decimal import Decimal

from flask_wtf import FlaskForm
from wtforms import (BooleanField, DateField, DecimalField, PasswordField, SelectField,
                     StringField, TextAreaField)
from wtforms.validators import (DataRequired, Email, EqualTo, Length, Optional, StopValidation,
                                ValidationError)
from wtforms.widgets import NumberInput

from .constants import PAYMENT_METHODS
from .extensions import db
from .models import User

MAX_AMOUNT = Decimal("9999999999.99")


def _strip(value):
    return value.strip() if isinstance(value, str) else value


def _normalise_email(value):
    return value.strip().lower() if isinstance(value, str) else value


def valid_amount(form, field):
    """Positive, finite, at most 2 decimals. Stops the chain so NaN never reaches comparisons."""
    value = field.data
    if value is None:
        raise StopValidation("Enter an amount.")
    if not value.is_finite():
        raise StopValidation("Enter a valid amount.")
    if value <= 0:
        raise StopValidation("Amount must be greater than 0.")
    if value > MAX_AMOUNT:
        raise StopValidation("Amount is too large.")
    if value.as_tuple().exponent < -2:
        raise StopValidation("Use at most 2 decimal places.")


def amount_field(label="Amount (₹)"):
    return DecimalField(label, validators=[valid_amount], places=2,
                        widget=NumberInput(step="0.01", min="0.01"))


class RegistrationForm(FlaskForm):
    name = StringField("Full name", filters=[_strip],
                       validators=[DataRequired(), Length(min=2, max=80)])
    email = StringField("Email", filters=[_normalise_email],
                        validators=[DataRequired(), Email(), Length(max=120)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, max=128)])
    confirm = PasswordField("Confirm password",
                            validators=[DataRequired(), EqualTo("password", "Passwords do not match.")])

    def validate_email(self, field):
        if db.session.execute(db.select(User.id).where(User.email == field.data)).first():
            raise ValidationError("An account with this email already exists.")


class LoginForm(FlaskForm):
    email = StringField("Email", filters=[_normalise_email], validators=[DataRequired()])
    password = PasswordField("Password", validators=[DataRequired()])
    remember = BooleanField("Keep me signed in")


class RecordForm(FlaskForm):
    title = StringField("Title", filters=[_strip], validators=[DataRequired(), Length(max=120)])
    amount = amount_field()
    category = StringField("Category", filters=[_strip], validators=[DataRequired(), Length(max=50)])
    date = DateField("Date", default=date.today, validators=[DataRequired()])
    description = TextAreaField("Description", filters=[_strip],
                                validators=[Optional(), Length(max=500)])


class ExpenseForm(RecordForm):
    payment_method = SelectField("Payment method", choices=[(m, m) for m in PAYMENT_METHODS])


class IncomeForm(RecordForm):
    pass


class BudgetForm(FlaskForm):
    category = StringField("Category", filters=[_strip], validators=[Optional(), Length(max=50)])
    amount = amount_field("Monthly limit (₹)")
