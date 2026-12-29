"""Flask-WTF forms for the Lend & Borrow page."""

from datetime import date
from decimal import Decimal
from flask_wtf import FlaskForm
from wtforms import DateField, DecimalField, HiddenField, SelectField, StringField
from wtforms.validators import (
    DataRequired,
    InputRequired,
    Length,
    NumberRange,
    Optional,
    ValidationError,
)

_AMOUNT_RANGE = NumberRange(
    min=Decimal("0.01"),
    max=Decimal("9999999999.99"),
    message="Amount must be greater than zero.",
)


class DebtForm(FlaskForm):
    """Add money lent to, or borrowed from, a person."""

    kind = SelectField(
        "What happened?",
        choices=[("lent", "I lent money"), ("borrowed", "I borrowed money")],
        default="lent",
    )
    person_name = StringField(
        "Person's name",
        filters=[lambda value: value.strip() if value else value],
        validators=[
            DataRequired(message="Please enter the person's name."),
            Length(max=60, message="Name must be 60 characters or fewer."),
        ],
    )
    amount = DecimalField(
        "Amount",
        places=2,
        rounding=None,
        validators=[InputRequired(message="Please enter an amount."), _AMOUNT_RANGE],
    )
    note = StringField(
        "Note",
        validators=[
            Optional(),
            Length(max=150, message="Note must be 150 characters or fewer."),
        ],
    )
    entry_date = DateField(
        "Date",
        default=date.today,
        validators=[DataRequired(message="Please choose a date.")],
    )

    def validate_entry_date(self, field):
        if field.data and field.data > date.today():
            raise ValidationError("Date cannot be in the future.")


class SettleForm(FlaskForm):
    """Record a full or partial repayment for one person."""

    person_name = HiddenField(validators=[DataRequired(), Length(max=60)])
    amount = DecimalField(
        "Amount",
        places=2,
        rounding=None,
        validators=[InputRequired(message="Please enter an amount."), _AMOUNT_RANGE],
    )
