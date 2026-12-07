"""Unit tests for filter strategies and core ExpenseService use cases."""

from decimal import Decimal
import unittest

from expense_tracker.filters import (
    CategoryFilter,
    CompositeFilter,
    ExpenseFilter,
    MinAmountFilter,
    MonthFilter,
)
from expense_tracker.models import Expense, ValidationError
from expense_tracker.service import ExpenseService
from expense_tracker.storage import InMemoryStorageRepository


class _MinAmountFilter(ExpenseFilter):
    """Custom filter verifying Open/Closed extensibility."""

    def __init__(self, minimum: Decimal) -> None:
        self._minimum = minimum

    def matches(self, expense: Expense) -> bool:
        return expense.amount >= self._minimum


class TestFilters(unittest.TestCase):
    def setUp(self) -> None:
        self.expense = Expense(
            id=1,
            date="2026-03-10",
            category="food",
            amount=Decimal("24.50"),
            description="Groceries",
        )

    def test_month_filter(self) -> None:
        self.assertTrue(MonthFilter("2026-03").matches(self.expense))
        self.assertFalse(MonthFilter("2026-04").matches(self.expense))
        with self.assertRaises(ValidationError):
            MonthFilter("2026-13")

    def test_category_filter_normalizes_input(self) -> None:
        self.assertTrue(CategoryFilter(" FOOD ").matches(self.expense))
        self.assertFalse(CategoryFilter("transport").matches(self.expense))
        with self.assertRaises(ValidationError):
            CategoryFilter("   ")

    def test_composite_filter_empty_and_combined(self) -> None:
        self.assertTrue(CompositeFilter(()).matches(self.expense))
        combined = CompositeFilter((MonthFilter("2026-03"), CategoryFilter("Food")))
        self.assertTrue(combined.matches(self.expense))
        mismatch = CompositeFilter((MonthFilter("2026-03"), CategoryFilter("books")))
        self.assertFalse(mismatch.matches(self.expense))

    def test_min_amount_filter(self) -> None:
        self.assertTrue(MinAmountFilter("24.50").matches(self.expense))
        self.assertTrue(MinAmountFilter(Decimal("20")).matches(self.expense))
        self.assertFalse(MinAmountFilter("24.51").matches(self.expense))

        combined = CompositeFilter(
            (MonthFilter("2026-03"), CategoryFilter("food"), MinAmountFilter("24.5"))
        )
        self.assertTrue(combined.matches(self.expense))

        for bad_value in ("0", "-5", "1.234", "1e2", "abc"):
            with self.subTest(bad_value=bad_value):
                with self.assertRaises(ValidationError):
                    MinAmountFilter(bad_value)


class TestExpenseServiceCore(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = InMemoryStorageRepository()
        self.service = ExpenseService(self.repo)

    def test_add_expense_assigns_sequential_ids_and_normalizes(self) -> None:
        first = self.service.add_expense("2026-03-05", " Food ", "120", " Groceries ")
        second = self.service.add_expense("2026-03-12", "FOOD", "45.5", "Dinner out")

        self.assertEqual(first.id, 1)
        self.assertEqual(first.category, "food")
        self.assertEqual(first.amount, Decimal("120.00"))
        self.assertEqual(first.description, "Groceries")
        self.assertEqual(second.id, 2)
        self.assertEqual(second.amount, Decimal("45.50"))

    def test_add_expense_invalid_input_does_not_mutate_repository(self) -> None:
        self.service.add_expense("2026-03-05", "food", "10.00", "Coffee")
        with self.assertRaises(ValidationError):
            self.service.add_expense("2026-02-30", "food", "10.00", "Bad date")
        with self.assertRaises(ValidationError):
            self.service.add_expense("2026-03-06", "food", "-5", "Negative")
        self.assertEqual(len(self.repo.load_expenses()), 1)

    def test_set_budget_creates_and_overwrites_same_month_and_category(self) -> None:
        first = self.service.set_budget("2026-03", " Food ", "150")
        self.assertEqual(first.limit, Decimal("150.00"))
        self.assertEqual(first.category, "food")

        overwritten = self.service.set_budget("2026-03", "FOOD", "200.5")
        self.assertEqual(overwritten.limit, Decimal("200.50"))

        other_month = self.service.set_budget("2026-04", "food", "180.00")
        self.assertEqual(other_month.month, "2026-04")

        stored = self.repo.load_budgets()
        self.assertEqual(len(stored), 2)
        march_budget = [b for b in stored if b.month == "2026-03"][0]
        self.assertEqual(march_budget.limit, Decimal("200.50"))

    def test_set_budget_invalid_limit_uses_limit_label(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            self.service.set_budget("2026-03", "food", "0")
        self.assertEqual(str(ctx.exception), "Limit must be greater than 0.")
        self.assertEqual(self.repo.load_budgets(), [])

    def test_list_expenses_sorts_by_date_then_id_and_supports_custom_filter(self) -> None:
        empty_items, empty_total = self.service.list_expenses()
        self.assertEqual(empty_items, [])
        self.assertEqual(empty_total, Decimal("0.00"))

        e1 = self.service.add_expense("2026-03-15", "transport", "18.00", "Bus")
        e2 = self.service.add_expense("2026-03-05", "food", "20.00", "Breakfast")
        e3 = self.service.add_expense("2026-03-05", "food", "50.00", "Groceries")
        e4 = self.service.add_expense("2026-04-01", "food", "15.00", "April lunch")

        all_sorted, all_total = self.service.list_expenses()
        self.assertEqual([e.id for e in all_sorted], [e2.id, e3.id, e1.id, e4.id])
        self.assertEqual(all_total, Decimal("103.00"))

        march_food, march_food_total = self.service.list_expenses(
            CompositeFilter((MonthFilter("2026-03"), CategoryFilter("FOOD")))
        )
        self.assertEqual([e.id for e in march_food], [e2.id, e3.id])
        self.assertEqual(march_food_total, Decimal("70.00"))

        high_value, high_value_total = self.service.list_expenses(
            _MinAmountFilter(Decimal("25.00"))
        )
        self.assertEqual([e.id for e in high_value], [e3.id])
        self.assertEqual(high_value_total, Decimal("50.00"))

        combined_min, combined_min_total = self.service.list_expenses(
            CompositeFilter(
                (MonthFilter("2026-03"), CategoryFilter("food"), MinAmountFilter("20.00"))
            )
        )
        self.assertEqual([e.id for e in combined_min], [e2.id, e3.id])
        self.assertEqual(combined_min_total, Decimal("70.00"))

    def test_monthly_summary_covers_budget_only_overspend_and_no_budget(self) -> None:
        self.service.add_expense("2026-03-05", "Food", "120.00", "Monthly groceries")
        self.service.add_expense("2026-03-12", "food", "45.50", "Dinner out")
        self.service.add_expense("2026-03-15", "Transport", "18.00", "Bus pass")
        self.service.add_expense("2026-04-01", "food", "99.00", "Other month")
        self.service.set_budget("2026-03", "food", "150.00")
        self.service.set_budget("2026-03", "books", "40.00")
        self.service.set_budget("2026-04", "books", "90.00")

        summary = self.service.get_monthly_summary("2026-03")
        self.assertEqual(summary.month, "2026-03")
        self.assertEqual(summary.total_spent, Decimal("183.50"))
        self.assertEqual([c.category for c in summary.categories], ["books", "food", "transport"])

        books, food, transport = summary.categories
        self.assertEqual(books.spent, Decimal("0.00"))
        self.assertEqual(books.budget, Decimal("40.00"))
        self.assertEqual(books.remaining, Decimal("40.00"))

        self.assertEqual(food.spent, Decimal("165.50"))
        self.assertEqual(food.budget, Decimal("150.00"))
        self.assertEqual(food.remaining, Decimal("-15.50"))

        self.assertEqual(transport.spent, Decimal("18.00"))
        self.assertIsNone(transport.budget)
        self.assertIsNone(transport.remaining)

    def test_monthly_summary_filtered_by_category_and_empty_period(self) -> None:
        self.service.add_expense("2026-03-05", "food", "30.00", "Lunch")
        self.service.set_budget("2026-03", "food", "100.00")
        self.service.set_budget("2026-03", "books", "40.00")

        filtered = self.service.get_monthly_summary("2026-03", category="FOOD")
        self.assertEqual(len(filtered.categories), 1)
        self.assertEqual(filtered.categories[0].category, "food")
        self.assertEqual(filtered.total_spent, Decimal("30.00"))

        missing_category = self.service.get_monthly_summary("2026-03", category="travel")
        self.assertEqual(missing_category.categories, ())
        self.assertEqual(missing_category.total_spent, Decimal("0.00"))

        empty_month = self.service.get_monthly_summary("2026-05")
        self.assertEqual(empty_month.categories, ())
        self.assertEqual(empty_month.total_spent, Decimal("0.00"))


if __name__ == "__main__":
    unittest.main()
