"""Composable filter strategies for expense queries."""

from abc import ABC, abstractmethod
from decimal import Decimal

from expense_tracker.models import (
    MONTH_LENGTH,
    Expense,
    parse_category,
    parse_money,
    parse_month,
)


class ExpenseFilter(ABC):
    """Strategy interface for matching expenses."""

    @abstractmethod
    def matches(self, expense: Expense) -> bool:
        """Return True if the expense satisfies this filter."""


class MonthFilter(ExpenseFilter):
    """Matches expenses whose YYYY-MM date prefix equals the target month."""

    def __init__(self, month: str) -> None:
        self._month = parse_month(month)

    @property
    def month(self) -> str:
        return self._month

    def matches(self, expense: Expense) -> bool:
        return expense.date[:MONTH_LENGTH] == self._month


class CategoryFilter(ExpenseFilter):
    """Matches expenses belonging to a normalized category."""

    def __init__(self, category: str) -> None:
        self._category = parse_category(category)

    @property
    def category(self) -> str:
        return self._category

    def matches(self, expense: Expense) -> bool:
        return expense.category == self._category


class CompositeFilter(ExpenseFilter):
    """Combines zero or more child filters with logical AND."""

    def __init__(self, filters: tuple[ExpenseFilter, ...] = ()) -> None:
        self._filters = tuple(filters)

    @property
    def filters(self) -> tuple[ExpenseFilter, ...]:
        return self._filters

    def matches(self, expense: Expense) -> bool:
        return all(child.matches(expense) for child in self._filters)


class MinAmountFilter(ExpenseFilter):
    """Matches expenses whose amount is greater than or equal to min_amount."""

    def __init__(self, min_amount: str | Decimal) -> None:
        self._min_amount = parse_money(min_amount)

    @property
    def min_amount(self) -> Decimal:
        return self._min_amount

    def matches(self, expense: Expense) -> bool:
        return expense.amount >= self._min_amount
