"""Expense entry and editing forms with server-side validation."""

from datetime import date
from decimal import Decimal
from flask_wtf import FlaskForm
from wtforms import DateField, DecimalField, SelectField, StringField, SubmitField
from wtforms.validators import (
    AnyOf,
    DataRequired,
    InputRequired,
    Length,
    NumberRange,
    ValidationError,
)
from app.constants import CATEGORIES, CATEGORY_CHOICES


class ExpenseForm(FlaskForm):
    """Shared form for creating and editing user expenses."""

    amount = DecimalField(
        "Amount",
        places=2,
        rounding=None,
        validators=[
            InputRequired(message="Please enter an expense amount."),
            NumberRange(
                min=Decimal("0.01"),
                max=Decimal("9999999999.99"),
                message="Amount must be greater than zero.",
            ),
        ],
    )
    category = SelectField(
        "Category",
        choices=CATEGORY_CHOICES,
        validators=[
            DataRequired(message="Please select a category."),
            AnyOf(CATEGORIES, message="Please choose an approved category."),
        ],
    )
    description = StringField(
        "Description",
        validators=[
            DataRequired(message="Please enter a short description."),
            Length(
                min=2,
                max=255,
                message="Description must be between 2 and 255 characters.",
            ),
        ],
    )
    transaction_date = DateField(
        "Date",
        default=date.today,
        format="%Y-%m-%d",
        validators=[DataRequired(message="Please select a valid date.")],
    )
    submit = SubmitField("Save Expense")

    def validate_description(self, field):
        if not (field.data or "").strip():
            raise ValidationError("Description cannot be blank.")
