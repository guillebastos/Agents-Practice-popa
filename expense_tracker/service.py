"""Application use cases for expense tracking and monthly budgeting."""

from decimal import Decimal
from pathlib import Path

from expense_tracker.csv_io import read_expenses_csv, write_expenses_csv
from expense_tracker.filters import (
    CategoryFilter,
    CompositeFilter,
    ExpenseFilter,
    MonthFilter,
)
from expense_tracker.models import (
    MONEY_QUANTUM,
    Budget,
    CategorySummary,
    Expense,
    MonthlySummary,
    parse_category,
    parse_date,
    parse_description,
    parse_money,
    parse_month,
)
from expense_tracker.storage import StorageRepository

ZERO_MONEY = Decimal("0.00")
EMPTY_FILTER = CompositeFilter(())


class ExpenseService:
    """Coordinates expense and budget workflows against a StorageRepository."""

    def __init__(self, repository: StorageRepository) -> None:
        self._repository = repository

    def add_expense(
        self,
        date: str,
        category: str,
        amount: str | Decimal,
        description: str,
    ) -> Expense:
        """Validate, assign the next sequential ID, and store a new expense."""
        valid_date = parse_date(date)
        valid_category = parse_category(category)
        valid_amount = parse_money(amount, field_name="Amount")
        valid_description = parse_description(description)

        expenses = self._repository.load_expenses()
        next_id = max((expense.id for expense in expenses), default=0) + 1
        new_expense = Expense(
            id=next_id,
            date=valid_date,
            category=valid_category,
            amount=valid_amount,
            description=valid_description,
        )
        expenses.append(new_expense)
        self._repository.save_expenses(expenses)
        return new_expense

    def set_budget(
        self,
        month: str,
        category: str,
        limit: str | Decimal,
    ) -> Budget:
        """Create or overwrite the monthly budget for a (month, category) pair."""
        new_budget = Budget(
            month=parse_month(month),
            category=parse_category(category),
            limit=parse_money(limit, field_name="Limit"),
        )
        budgets = self._repository.load_budgets()
        updated = [
            existing
            for existing in budgets
            if (existing.month, existing.category)
            != (new_budget.month, new_budget.category)
        ]
        updated.append(new_budget)
        self._repository.save_budgets(updated)
        return new_budget

    def list_expenses(
        self,
        expense_filter: ExpenseFilter = EMPTY_FILTER,
    ) -> tuple[list[Expense], Decimal]:
        """Return matching expenses sorted by (date, id) and their total amount."""
        matching = self._filter_and_sort_expenses(expense_filter)
        total = sum((expense.amount for expense in matching), ZERO_MONEY).quantize(
            MONEY_QUANTUM
        )
        return matching, total

    def get_monthly_summary(
        self,
        month: str,
        category: str | None = None,
    ) -> MonthlySummary:
        """Aggregate monthly spending and remaining budget per category."""
        valid_month = parse_month(month)
        valid_category = parse_category(category) if category is not None else None

        active_filters: list[ExpenseFilter] = [MonthFilter(valid_month)]
        if valid_category is not None:
            active_filters.append(CategoryFilter(valid_category))
        period_filter = CompositeFilter(tuple(active_filters))

        expenses = self._filter_and_sort_expenses(period_filter)
        budgets = [
            budget
            for budget in self._repository.load_budgets()
            if budget.month == valid_month
            and (valid_category is None or budget.category == valid_category)
        ]

        spent_by_category: dict[str, Decimal] = {}
        for expense in expenses:
            spent_by_category[expense.category] = (
                spent_by_category.get(expense.category, ZERO_MONEY) + expense.amount
            )

        budget_by_category = {budget.category: budget.limit for budget in budgets}
        all_categories = sorted(set(spent_by_category) | set(budget_by_category))

        category_summaries: list[CategorySummary] = []
        total_spent = ZERO_MONEY
        for cat in all_categories:
            spent = spent_by_category.get(cat, ZERO_MONEY).quantize(MONEY_QUANTUM)
            budget_limit = budget_by_category.get(cat)
            remaining = None if budget_limit is None else budget_limit - spent
            category_summaries.append(
                CategorySummary(
                    category=cat,
                    spent=spent,
                    budget=budget_limit,
                    remaining=remaining,
                )
            )
            total_spent += spent

        return MonthlySummary(
            month=valid_month,
            categories=tuple(category_summaries),
            total_spent=total_spent.quantize(MONEY_QUANTUM),
        )

    def export_csv(
        self,
        path: Path,
        expense_filter: ExpenseFilter = EMPTY_FILTER,
    ) -> int:
        """Export filtered expenses sorted by (date, id) to a CSV file."""
        matching = self._filter_and_sort_expenses(expense_filter)
        return write_expenses_csv(path, matching)

    def import_csv(self, path: Path) -> int:
        """Validate all rows in a CSV file and save them atomically."""
        parsed_rows = read_expenses_csv(path)
        existing_expenses = self._repository.load_expenses()
        if not parsed_rows:
            return 0

        next_id = max((expense.id for expense in existing_expenses), default=0) + 1
        for offset, (date, category, amount, description) in enumerate(parsed_rows):
            existing_expenses.append(
                Expense(
                    id=next_id + offset,
                    date=date,
                    category=category,
                    amount=amount,
                    description=description,
                )
            )
        self._repository.save_expenses(existing_expenses)
        return len(parsed_rows)

    def _filter_and_sort_expenses(
        self,
        expense_filter: ExpenseFilter,
    ) -> list[Expense]:
        expenses = self._repository.load_expenses()
        matching = [
            expense for expense in expenses if expense_filter.matches(expense)
        ]
        matching.sort(key=lambda expense: (expense.date, expense.id))
        return matching
