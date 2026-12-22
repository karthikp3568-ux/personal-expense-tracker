"""Flask-WTF forms for v3.0 features: subscriptions, settings, and shared groups."""

from datetime import date
from decimal import Decimal
from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    DecimalField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.validators import (
    AnyOf,
    DataRequired,
    Email,
    InputRequired,
    Length,
    NumberRange,
    Optional,
    ValidationError,
)
from app.constants import (
    CATEGORIES,
    CATEGORY_CHOICES,
    CURRENCY_CHOICES,
    SUBSCRIPTION_CYCLES,
    THEME_CHOICES,
    VALID_CURRENCIES,
    VALID_SUBSCRIPTION_CYCLES,
    VALID_THEMES,
)

SPLIT_TYPE_CHOICES = [
    ("equal", "Equal Split"),
    ("exact", "Exact Amounts"),
    ("percent", "Percentages"),
]
VALID_SPLIT_TYPES = [c[0] for c in SPLIT_TYPE_CHOICES]


class SubscriptionForm(FlaskForm):
    """Form for adding a tracked subscription."""

    name = StringField(
        "Subscription Name",
        validators=[
            DataRequired(message="Please enter a subscription name."),
            Length(
                min=2,
                max=100,
                message="Name must be between 2 and 100 characters.",
            ),
        ],
    )
    category = SelectField(
        "Category",
        choices=CATEGORY_CHOICES,
        default="Bills and Taxes",
        validators=[
            DataRequired(message="Please select a category."),
            AnyOf(CATEGORIES, message="Please choose an approved category."),
        ],
    )
    price = DecimalField(
        "Price",
        places=2,
        rounding=None,
        validators=[
            InputRequired(message="Please enter a subscription price."),
            NumberRange(
                min=Decimal("0.01"),
                max=Decimal("9999999999.99"),
                message="Price must be greater than zero.",
            ),
        ],
    )
    billing_cycle = SelectField(
        "Billing Cycle",
        choices=SUBSCRIPTION_CYCLES,
        default="monthly",
        validators=[
            DataRequired(message="Please select a billing cycle."),
            AnyOf(
                VALID_SUBSCRIPTION_CYCLES,
                message="Please choose a valid billing cycle.",
            ),
        ],
    )
    renewal_date = DateField(
        "Next Renewal Date",
        default=date.today,
        format="%Y-%m-%d",
        validators=[DataRequired(message="Please select a valid renewal date.")],
    )
    notes = StringField(
        "Notes",
        validators=[
            Optional(),
            Length(max=255, message="Notes must be 255 characters or fewer."),
        ],
    )
    submit = SubmitField("Add Subscription")

    def validate_name(self, field):
        if not (field.data or "").strip():
            raise ValidationError("Subscription name cannot be blank.")


class SettingsProfileForm(FlaskForm):
    """Form for updating user profile name and email."""

    first_name = StringField(
        "First Name",
        validators=[
            DataRequired(message="First name is required."),
            Length(min=1, max=50, message="First name must be 1–50 characters."),
        ],
    )
    last_name = StringField(
        "Last Name",
        validators=[
            DataRequired(message="Last name is required."),
            Length(min=1, max=50, message="Last name must be 1–50 characters."),
        ],
    )
    email = StringField(
        "Email Address",
        validators=[
            DataRequired(message="Email address is required."),
            Email(message="Please enter a valid email address."),
            Length(max=120, message="Email must be 120 characters or fewer."),
        ],
    )
    submit = SubmitField("Save Profile")

    def validate_first_name(self, field):
        if not (field.data or "").strip():
            raise ValidationError("First name cannot be blank.")

    def validate_last_name(self, field):
        if not (field.data or "").strip():
            raise ValidationError("Last name cannot be blank.")


class SettingsPrefsForm(FlaskForm):
    """Form for currency, theme, and smart notification preferences."""

    currency_symbol = SelectField(
        "Preferred Currency",
        choices=CURRENCY_CHOICES,
        default="₹",
        validators=[
            DataRequired(message="Please choose a currency."),
            AnyOf(VALID_CURRENCIES, message="Please choose a supported currency."),
        ],
    )
    theme = SelectField(
        "Interface Theme",
        choices=THEME_CHOICES,
        default="light",
        validators=[
            DataRequired(message="Please choose a theme."),
            AnyOf(VALID_THEMES, message="Please choose a valid theme."),
        ],
    )
    notify_budget = BooleanField("Budget threshold alerts (75%, 90%, 100%)", default=True)
    notify_recurring = BooleanField("Recurring bill due & overdue reminders", default=True)
    notify_subscriptions = BooleanField("Upcoming subscription renewals (7 days)", default=True)
    notify_goals = BooleanField("Savings goal milestones (50%, 75%, 100%)", default=True)
    notify_summary = BooleanField("Monthly financial summary digest", default=True)
    submit = SubmitField("Save Preferences")


class DeleteAccountForm(FlaskForm):
    """Form confirming permanent account deletion."""

    confirm_text = StringField(
        "Type DELETE to confirm",
        validators=[
            DataRequired(message="Please type DELETE to confirm account removal."),
        ],
    )
    password = PasswordField(
        "Current Password",
        validators=[DataRequired(message="Please enter your password to confirm.")],
    )
    submit = SubmitField("Permanently Delete Account")

    def validate_confirm_text(self, field):
        if (field.data or "").strip() != "DELETE":
            raise ValidationError("You must type DELETE in all caps to confirm.")


class GroupForm(FlaskForm):
    """Form for creating a shared expense group."""

    name = StringField(
        "Group Name",
        validators=[
            DataRequired(message="Please enter a group name."),
            Length(
                min=2,
                max=100,
                message="Group name must be between 2 and 100 characters.",
            ),
        ],
    )
    description = StringField(
        "Description",
        validators=[
            Optional(),
            Length(max=255, message="Description must be 255 characters or fewer."),
        ],
    )
    submit = SubmitField("Create Group")

    def validate_name(self, field):
        if not (field.data or "").strip():
            raise ValidationError("Group name cannot be blank.")


class GroupMemberForm(FlaskForm):
    """Form for adding a member to a shared expense group."""

    display_name = StringField(
        "Member Name",
        validators=[
            DataRequired(message="Please enter the member's name."),
            Length(
                min=1,
                max=80,
                message="Member name must be between 1 and 80 characters.",
            ),
        ],
    )
    email = StringField(
        "Email (Optional)",
        validators=[
            Optional(),
            Email(message="Please enter a valid email address."),
            Length(max=120, message="Email must be 120 characters or fewer."),
        ],
    )
    submit = SubmitField("Add Member")

    def validate_display_name(self, field):
        if not (field.data or "").strip():
            raise ValidationError("Member name cannot be blank.")


class GroupExpenseForm(FlaskForm):
    """Form for recording a shared expense inside a group."""

    paid_by_member_id = SelectField(
        "Paid By",
        coerce=int,
        validators=[InputRequired(message="Please select who paid.")],
    )
    description = StringField(
        "Description",
        validators=[
            DataRequired(message="Please enter an expense description."),
            Length(
                min=2,
                max=255,
                message="Description must be between 2 and 255 characters.",
            ),
        ],
    )
    category = SelectField(
        "Category",
        choices=CATEGORY_CHOICES,
        default="Miscellaneous",
        validators=[
            DataRequired(message="Please select a category."),
            AnyOf(CATEGORIES, message="Please choose an approved category."),
        ],
    )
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
    split_type = SelectField(
        "Split Method",
        choices=SPLIT_TYPE_CHOICES,
        default="equal",
        validators=[
            DataRequired(message="Please select a split method."),
            AnyOf(VALID_SPLIT_TYPES, message="Please choose a valid split method."),
        ],
    )
    expense_date = DateField(
        "Expense Date",
        default=date.today,
        format="%Y-%m-%d",
        validators=[DataRequired(message="Please select a valid date.")],
    )
    submit = SubmitField("Add Group Expense")

    def validate_description(self, field):
        if not (field.data or "").strip():
            raise ValidationError("Description cannot be blank.")


class GroupSettlementForm(FlaskForm):
    """Form for recording a settlement payment between group members."""

    from_member_id = SelectField(
        "Paid By (From)",
        coerce=int,
        validators=[InputRequired(message="Please select the sender.")],
    )
    to_member_id = SelectField(
        "Paid To",
        coerce=int,
        validators=[InputRequired(message="Please select the recipient.")],
    )
    amount = DecimalField(
        "Settlement Amount",
        places=2,
        rounding=None,
        validators=[
            InputRequired(message="Please enter a settlement amount."),
            NumberRange(
                min=Decimal("0.01"),
                max=Decimal("9999999999.99"),
                message="Amount must be greater than zero.",
            ),
        ],
    )
    settled_date = DateField(
        "Settlement Date",
        default=date.today,
        format="%Y-%m-%d",
        validators=[DataRequired(message="Please select a valid date.")],
    )
    note = StringField(
        "Note (Optional)",
        validators=[
            Optional(),
            Length(max=255, message="Note must be 255 characters or fewer."),
        ],
    )
    submit = SubmitField("Record Settlement")

    def validate_to_member_id(self, field):
        if self.from_member_id.data is not None and field.data == self.from_member_id.data:
            raise ValidationError("Sender and recipient must be different members.")
