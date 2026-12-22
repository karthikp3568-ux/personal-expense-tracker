"""Flask-WTF forms for budgets, income, recurring expenses, and savings goals."""

from datetime import date
from decimal import Decimal
from flask_wtf import FlaskForm
from wtforms import (
    DateField,
    DecimalField,
    IntegerField,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.validators import (
    AnyOf,
    DataRequired,
    InputRequired,
    Length,
    NumberRange,
    ValidationError,
)
from app.constants import (
    BUDGET_CATEGORIES,
    BUDGET_CATEGORY_CHOICES,
    CATEGORIES,
    CATEGORY_CHOICES,
    GOAL_COLORS,
    GOAL_ICON_CHOICES,
    INCOME_SOURCES,
    INCOME_SOURCE_CHOICES,
    RECURRING_FREQUENCIES,
    VALID_FREQUENCIES,
)

VALID_GOAL_ICONS = [choice[0] for choice in GOAL_ICON_CHOICES]
VALID_GOAL_COLORS = [choice[0] for choice in GOAL_COLORS]


class BudgetForm(FlaskForm):
    """Form for creating or updating a monthly spending budget."""

    category = SelectField(
        "Category",
        choices=BUDGET_CATEGORY_CHOICES,
        validators=[
            DataRequired(message="Please select a budget category."),
            AnyOf(BUDGET_CATEGORIES, message="Please choose an approved category."),
        ],
    )
    monthly_limit = DecimalField(
        "Monthly Limit",
        places=2,
        rounding=None,
        validators=[
            InputRequired(message="Please enter a monthly budget limit."),
            NumberRange(
                min=Decimal("0.01"),
                max=Decimal("9999999999.99"),
                message="Monthly limit must be greater than zero.",
            ),
        ],
    )
    alert_threshold = IntegerField(
        "Alert Threshold (%)",
        default=80,
        validators=[
            InputRequired(message="Please enter an alert threshold percentage."),
            NumberRange(
                min=10,
                max=100,
                message="Alert threshold must be between 10 and 100 percent.",
            ),
        ],
    )
    submit = SubmitField("Save Budget")


class IncomeForm(FlaskForm):
    """Form for recording an income entry."""

    amount = DecimalField(
        "Amount",
        places=2,
        rounding=None,
        validators=[
            InputRequired(message="Please enter an income amount."),
            NumberRange(
                min=Decimal("0.01"),
                max=Decimal("9999999999.99"),
                message="Amount must be greater than zero.",
            ),
        ],
    )
    source = SelectField(
        "Source",
        choices=INCOME_SOURCE_CHOICES,
        validators=[
            DataRequired(message="Please select an income source."),
            AnyOf(INCOME_SOURCES, message="Please choose an approved income source."),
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
    income_date = DateField(
        "Date",
        default=date.today,
        format="%Y-%m-%d",
        validators=[DataRequired(message="Please select a valid date.")],
    )
    submit = SubmitField("Add Income")

    def validate_description(self, field):
        if not (field.data or "").strip():
            raise ValidationError("Description cannot be blank.")


class RecurringForm(FlaskForm):
    """Form for scheduling a recurring bill or subscription."""

    amount = DecimalField(
        "Amount",
        places=2,
        rounding=None,
        validators=[
            InputRequired(message="Please enter a bill amount."),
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
    frequency = SelectField(
        "Frequency",
        choices=RECURRING_FREQUENCIES,
        validators=[
            DataRequired(message="Please select a billing frequency."),
            AnyOf(VALID_FREQUENCIES, message="Please choose a valid frequency."),
        ],
    )
    next_due_date = DateField(
        "Next Due Date",
        default=date.today,
        format="%Y-%m-%d",
        validators=[DataRequired(message="Please select a valid due date.")],
    )
    submit = SubmitField("Save Recurring Bill")

    def validate_description(self, field):
        if not (field.data or "").strip():
            raise ValidationError("Description cannot be blank.")


class GoalForm(FlaskForm):
    """Form for creating a new savings goal."""

    title = StringField(
        "Goal Title",
        validators=[
            DataRequired(message="Please enter a goal title."),
            Length(
                min=2,
                max=100,
                message="Goal title must be between 2 and 100 characters.",
            ),
        ],
    )
    target_amount = DecimalField(
        "Target Amount",
        places=2,
        rounding=None,
        validators=[
            InputRequired(message="Please enter a target amount."),
            NumberRange(
                min=Decimal("0.01"),
                max=Decimal("9999999999.99"),
                message="Target amount must be greater than zero.",
            ),
        ],
    )
    current_amount = DecimalField(
        "Starting Balance",
        default=Decimal("0.00"),
        places=2,
        rounding=None,
        validators=[
            InputRequired(message="Please enter a starting balance (0 or higher)."),
            NumberRange(
                min=Decimal("0.00"),
                max=Decimal("9999999999.99"),
                message="Starting balance cannot be negative.",
            ),
        ],
    )
    target_date = DateField(
        "Target Date",
        format="%Y-%m-%d",
        validators=[DataRequired(message="Please select a valid target date.")],
    )
    icon = SelectField(
        "Icon",
        choices=GOAL_ICON_CHOICES,
        default="bi-piggy-bank",
        validators=[
            DataRequired(message="Please select an icon."),
            AnyOf(VALID_GOAL_ICONS, message="Please choose an approved icon."),
        ],
    )
    color = SelectField(
        "Accent Color",
        choices=GOAL_COLORS,
        default="#2563eb",
        validators=[
            DataRequired(message="Please select a color."),
            AnyOf(VALID_GOAL_COLORS, message="Please choose an approved color."),
        ],
    )
    submit = SubmitField("Create Goal")

    def validate_title(self, field):
        if not (field.data or "").strip():
            raise ValidationError("Goal title cannot be blank.")


class GoalContributeForm(FlaskForm):
    """Form for adding a contribution toward an existing savings goal."""

    amount = DecimalField(
        "Contribution Amount",
        places=2,
        rounding=None,
        validators=[
            InputRequired(message="Please enter a contribution amount."),
            NumberRange(
                min=Decimal("0.01"),
                max=Decimal("9999999999.99"),
                message="Contribution amount must be greater than zero.",
            ),
        ],
    )
    submit = SubmitField("Add Contribution")
