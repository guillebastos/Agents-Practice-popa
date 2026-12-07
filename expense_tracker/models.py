"""Domain constants, validation helpers, and immutable data models."""

from dataclasses import dataclass
from datetime import date as calendar_date
from decimal import Decimal, InvalidOperation

DATE_LENGTH = 10
MONTH_LENGTH = 7
MAX_CATEGORY_LENGTH = 50
MAX_DESCRIPTION_LENGTH = 200
MAX_DECIMAL_PLACES = 2
MONEY_QUANTUM = Decimal("0.01")
CSV_HEADERS = ("date", "category", "amount", "description")

MIN_YEAR = 1
MAX_YEAR = 9999
MIN_MONTH = 1
MAX_MONTH = 12
MIN_PRINTABLE_ASCII = 32
ASCII_DELETE = 127


class ValidationError(Exception):
    """Raised when user input or stored data violates domain rules."""


def _contains_control_chars(value: str) -> bool:
    return any(
        ord(ch) < MIN_PRINTABLE_ASCII or ord(ch) == ASCII_DELETE
        for ch in value
    )


def _is_ascii_digits(value: str) -> bool:
    return bool(value) and value.isascii() and value.isdigit()


def _is_plain_decimal_text(value: str) -> bool:
    if not value:
        return False
    body = value[1:] if value[0] == "-" else value
    if not body or body.count(".") > 1:
        return False
    if "." in body:
        whole, frac = body.split(".", 1)
        return _is_ascii_digits(whole) and _is_ascii_digits(frac)
    return _is_ascii_digits(body)


def _validate_positive_id(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValidationError("Expense id must be a positive integer.")
    return value


def parse_date(value: str) -> str:
    """Validate a strict YYYY-MM-DD calendar date."""
    if (
        not isinstance(value, str)
        or len(value) != DATE_LENGTH
        or value[4] != "-"
        or value[7] != "-"
        or not _is_ascii_digits(value[:4])
        or not _is_ascii_digits(value[5:7])
        or not _is_ascii_digits(value[8:10])
    ):
        raise ValidationError(f"Invalid date '{value}'. Expected YYYY-MM-DD.")
    try:
        calendar_date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError(
            f"Invalid date '{value}'. Expected YYYY-MM-DD."
        ) from exc
    return value


def parse_month(value: str) -> str:
    """Validate a strict YYYY-MM month string."""
    if (
        not isinstance(value, str)
        or len(value) != MONTH_LENGTH
        or value[4] != "-"
        or not _is_ascii_digits(value[:4])
        or not _is_ascii_digits(value[5:7])
    ):
        raise ValidationError(f"Invalid month '{value}'. Expected YYYY-MM.")
    year = int(value[:4])
    month = int(value[5:7])
    if not (MIN_YEAR <= year <= MAX_YEAR and MIN_MONTH <= month <= MAX_MONTH):
        raise ValidationError(f"Invalid month '{value}'. Expected YYYY-MM.")
    return value


def parse_category(value: str) -> str:
    """Validate and normalize a category name."""
    if not isinstance(value, str):
        raise ValidationError("Category must be a string.")
    if "," in value or _contains_control_chars(value):
        raise ValidationError(
            "Category cannot contain commas, newlines, or control characters."
        )
    normalized = value.strip().lower()
    if not normalized:
        raise ValidationError("Category cannot be empty.")
    if len(normalized) > MAX_CATEGORY_LENGTH:
        raise ValidationError(
            f"Category must be at most {MAX_CATEGORY_LENGTH} characters."
        )
    return normalized


def parse_description(value: str) -> str:
    """Validate and trim an expense description."""
    if not isinstance(value, str):
        raise ValidationError("Description must be a string.")
    if _contains_control_chars(value):
        raise ValidationError(
            "Description cannot contain newlines or control characters."
        )
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError("Description cannot be empty.")
    if len(cleaned) > MAX_DESCRIPTION_LENGTH:
        raise ValidationError(
            f"Description must be at most {MAX_DESCRIPTION_LENGTH} characters."
        )
    return cleaned


def parse_money(
    value: str | Decimal,
    *,
    field_name: str = "Amount",
) -> Decimal:
    """Validate a positive decimal amount with at most 2 decimal places."""
    if isinstance(value, Decimal):
        parsed = value
    elif isinstance(value, str):
        if not _is_plain_decimal_text(value):
            raise ValidationError(f"Invalid {field_name.lower()} '{value}'.")
        try:
            parsed = Decimal(value)
        except InvalidOperation as exc:
            raise ValidationError(
                f"Invalid {field_name.lower()} '{value}'."
            ) from exc
    else:
        raise ValidationError(f"Invalid {field_name.lower()} '{value}'.")

    if not parsed.is_finite():
        raise ValidationError(f"Invalid {field_name.lower()} '{value}'.")
    if parsed <= 0:
        raise ValidationError(f"{field_name} must be greater than 0.")
    exponent = parsed.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -MAX_DECIMAL_PLACES:
        raise ValidationError(
            f"{field_name} must have at most {MAX_DECIMAL_PLACES} decimal places."
        )
    return parsed.quantize(MONEY_QUANTUM)


@dataclass(frozen=True)
class Expense:
    """Immutable expense record."""

    id: int
    date: str
    category: str
    amount: Decimal
    description: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", _validate_positive_id(self.id))
        object.__setattr__(self, "date", parse_date(self.date))
        object.__setattr__(self, "category", parse_category(self.category))
        object.__setattr__(
            self, "amount", parse_money(self.amount, field_name="Amount")
        )
        object.__setattr__(
            self, "description", parse_description(self.description)
        )


@dataclass(frozen=True)
class Budget:
    """Immutable monthly budget record for a category."""

    month: str
    category: str
    limit: Decimal

    def __post_init__(self) -> None:
        object.__setattr__(self, "month", parse_month(self.month))
        object.__setattr__(self, "category", parse_category(self.category))
        object.__setattr__(
            self, "limit", parse_money(self.limit, field_name="Limit")
        )


@dataclass(frozen=True)
class CategorySummary:
    """Immutable spending and budget summary for one category in a month."""

    category: str
    spent: Decimal
    budget: Decimal | None
    remaining: Decimal | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "category", parse_category(self.category))
        if not isinstance(self.spent, Decimal) or not self.spent.is_finite() or self.spent < 0:
            raise ValidationError("Spent amount must be a non-negative Decimal.")
        object.__setattr__(self, "spent", self.spent.quantize(MONEY_QUANTUM))
        if (self.budget is None) != (self.remaining is None):
            raise ValidationError(
                "Budget and remaining must both be set or both be None."
            )
        if self.budget is not None:
            object.__setattr__(
                self, "budget", parse_money(self.budget, field_name="Limit")
            )
        if self.remaining is not None:
            if not isinstance(self.remaining, Decimal) or not self.remaining.is_finite():
                raise ValidationError("Remaining amount must be a finite Decimal.")
            object.__setattr__(
                self, "remaining", self.remaining.quantize(MONEY_QUANTUM)
            )


@dataclass(frozen=True)
class MonthlySummary:
    """Immutable monthly summary across categories."""

    month: str
    categories: tuple[CategorySummary, ...]
    total_spent: Decimal

    def __post_init__(self) -> None:
        object.__setattr__(self, "month", parse_month(self.month))
        object.__setattr__(self, "categories", tuple(self.categories))
        if (
            not isinstance(self.total_spent, Decimal)
            or not self.total_spent.is_finite()
            or self.total_spent < 0
        ):
            raise ValidationError("Total spent must be a non-negative Decimal.")
        object.__setattr__(
            self, "total_spent", self.total_spent.quantize(MONEY_QUANTUM)
        )
