"""Unit tests for domain models and input validators."""

from dataclasses import FrozenInstanceError
from decimal import Decimal
import unittest

from expense_tracker import __version__
from expense_tracker.models import (
    CSV_HEADERS,
    DATE_LENGTH,
    MAX_CATEGORY_LENGTH,
    MAX_DESCRIPTION_LENGTH,
    MONEY_QUANTUM,
    MONTH_LENGTH,
    Budget,
    CategorySummary,
    Expense,
    MonthlySummary,
    ValidationError,
    parse_category,
    parse_date,
    parse_description,
    parse_money,
    parse_month,
)


class TestPackageAndConstants(unittest.TestCase):
    def test_version_and_constants(self) -> None:
        self.assertEqual(__version__, "1.1.0")
        self.assertEqual(DATE_LENGTH, 10)
        self.assertEqual(MONTH_LENGTH, 7)
        self.assertEqual(MAX_CATEGORY_LENGTH, 50)
        self.assertEqual(MAX_DESCRIPTION_LENGTH, 200)
        self.assertEqual(MONEY_QUANTUM, Decimal("0.01"))
        self.assertEqual(CSV_HEADERS, ("date", "category", "amount", "description"))


class TestDateAndMonthValidation(unittest.TestCase):
    def test_parse_date_valid(self) -> None:
        self.assertEqual(parse_date("2026-03-05"), "2026-03-05")
        self.assertEqual(parse_date("2024-02-29"), "2024-02-29")
        self.assertEqual(parse_date("0001-01-01"), "0001-01-01")
        self.assertEqual(parse_date("9999-12-31"), "9999-12-31")

    def test_parse_date_invalid(self) -> None:
        invalid_dates = [
            "",
            "2026-3-1",
            "2026/03/01",
            "2026-02-30",
            "2025-02-29",
            "2026-13-01",
            "2026-00-10",
            "2026-W01-1",
            " 2026-03-05",
            "2026-03-05 ",
            "20260305",
        ]
        for raw in invalid_dates:
            with self.subTest(raw=raw):
                with self.assertRaises(ValidationError) as ctx:
                    parse_date(raw)
                self.assertEqual(
                    str(ctx.exception),
                    f"Invalid date '{raw}'. Expected YYYY-MM-DD.",
                )

    def test_parse_month_valid(self) -> None:
        self.assertEqual(parse_month("2026-03"), "2026-03")
        self.assertEqual(parse_month("0001-01"), "0001-01")
        self.assertEqual(parse_month("9999-12"), "9999-12")

    def test_parse_month_invalid(self) -> None:
        invalid_months = [
            "",
            "2026-3",
            "2026-00",
            "2026-13",
            "0000-01",
            "2026-03-10",
            "2026/03",
            " 2026-03",
            "2026-03 ",
        ]
        for raw in invalid_months:
            with self.subTest(raw=raw):
                with self.assertRaises(ValidationError) as ctx:
                    parse_month(raw)
                self.assertEqual(
                    str(ctx.exception),
                    f"Invalid month '{raw}'. Expected YYYY-MM.",
                )


class TestCategoryAndDescriptionValidation(unittest.TestCase):
    def test_parse_category_valid(self) -> None:
        self.assertEqual(parse_category("Food"), "food")
        self.assertEqual(parse_category("  Coffee & Tea  "), "coffee & tea")
        max_cat = "a" * MAX_CATEGORY_LENGTH
        self.assertEqual(parse_category(max_cat), max_cat)

    def test_parse_category_invalid(self) -> None:
        invalid_categories = [
            "",
            "   ",
            "a" * (MAX_CATEGORY_LENGTH + 1),
            "food,drink",
            "food\n",
            "food\r",
            "\tfood",
            "food\x00bar",
            "food\x7f",
        ]
        for raw in invalid_categories:
            with self.subTest(raw=raw):
                with self.assertRaises(ValidationError):
                    parse_category(raw)

    def test_parse_description_valid(self) -> None:
        self.assertEqual(parse_description("  Groceries, weekly  "), "Groceries, weekly")
        max_desc = "x" * MAX_DESCRIPTION_LENGTH
        self.assertEqual(parse_description(max_desc), max_desc)

    def test_parse_description_invalid(self) -> None:
        invalid_descriptions = [
            "",
            "    ",
            "x" * (MAX_DESCRIPTION_LENGTH + 1),
            "Line 1\nLine 2",
            "Line 1\r",
            "Tab\there",
            "Null\x00byte",
            "Del\x7fchar",
        ]
        for raw in invalid_descriptions:
            with self.subTest(raw=raw):
                with self.assertRaises(ValidationError):
                    parse_description(raw)


class TestMoneyValidation(unittest.TestCase):
    def test_parse_money_valid(self) -> None:
        self.assertEqual(parse_money("12"), Decimal("12.00"))
        self.assertEqual(parse_money("12.5"), Decimal("12.50"))
        self.assertEqual(parse_money("12.50"), Decimal("12.50"))
        self.assertEqual(parse_money("0.01"), Decimal("0.01"))
        self.assertEqual(parse_money(Decimal("5")), Decimal("5.00"))
        self.assertEqual(parse_money(Decimal("5.5")), Decimal("5.50"))

    def test_parse_money_non_positive_error_messages(self) -> None:
        for raw in ("0", "0.00", "-5", "-5.00"):
            with self.subTest(raw=raw):
                with self.assertRaises(ValidationError) as ctx:
                    parse_money(raw)
                self.assertEqual(str(ctx.exception), "Amount must be greater than 0.")

        with self.assertRaises(ValidationError) as ctx:
            parse_money("0", field_name="Limit")
        self.assertEqual(str(ctx.exception), "Limit must be greater than 0.")

    def test_parse_money_precision_error_messages(self) -> None:
        for raw in ("1.234", "12.345", "12.500", Decimal("1.234")):
            with self.subTest(raw=raw):
                with self.assertRaises(ValidationError) as ctx:
                    parse_money(raw)
                self.assertEqual(
                    str(ctx.exception),
                    "Amount must have at most 2 decimal places.",
                )

        with self.assertRaises(ValidationError) as ctx:
            parse_money("1.234", field_name="Limit")
        self.assertEqual(
            str(ctx.exception),
            "Limit must have at most 2 decimal places.",
        )

    def test_parse_money_invalid_formats(self) -> None:
        invalid_values = [
            "",
            "   ",
            "abc",
            "NaN",
            "Infinity",
            "-Infinity",
            "1e2",
            "1E-1",
            "1_000",
            "+12",
            "12.",
            ".50",
            " 12.50",
            "12.50 ",
            Decimal("NaN"),
            Decimal("Infinity"),
            Decimal("-Infinity"),
        ]
        for raw in invalid_values:
            with self.subTest(raw=raw):
                with self.assertRaises(ValidationError):
                    parse_money(raw)


class TestDomainDataclasses(unittest.TestCase):
    def test_expense_normalizes_and_is_frozen(self) -> None:
        expense = Expense(
            id=1,
            date="2026-03-05",
            category=" Food ",
            amount=Decimal("24.5"),
            description=" Groceries ",
        )
        self.assertEqual(expense.category, "food")
        self.assertEqual(expense.amount, Decimal("24.50"))
        self.assertEqual(expense.description, "Groceries")
        with self.assertRaises(FrozenInstanceError):
            expense.amount = Decimal("10.00")  # type: ignore[misc]

    def test_expense_rejects_invalid_id(self) -> None:
        for bad_id in (0, -1, True, False):
            with self.subTest(bad_id=bad_id):
                with self.assertRaises(ValidationError):
                    Expense(
                        id=bad_id,  # type: ignore[arg-type]
                        date="2026-03-05",
                        category="food",
                        amount=Decimal("10.00"),
                        description="Lunch",
                    )

    def test_budget_normalizes_and_is_frozen(self) -> None:
        budget = Budget(month="2026-03", category=" Books ", limit=Decimal("40"))
        self.assertEqual(budget.category, "books")
        self.assertEqual(budget.limit, Decimal("40.00"))
        with self.assertRaises(FrozenInstanceError):
            budget.limit = Decimal("50.00")  # type: ignore[misc]

    def test_category_and_monthly_summary_records(self) -> None:
        row_with_budget = CategorySummary(
            category="Food",
            spent=Decimal("165.5"),
            budget=Decimal("150"),
            remaining=Decimal("-15.5"),
        )
        row_without_budget = CategorySummary(
            category="transport",
            spent=Decimal("18"),
            budget=None,
            remaining=None,
        )
        summary = MonthlySummary(
            month="2026-03",
            categories=(row_with_budget, row_without_budget),
            total_spent=Decimal("183.5"),
        )
        self.assertEqual(row_with_budget.category, "food")
        self.assertEqual(row_with_budget.spent, Decimal("165.50"))
        self.assertEqual(row_with_budget.remaining, Decimal("-15.50"))
        self.assertIsNone(row_without_budget.budget)
        self.assertEqual(summary.total_spent, Decimal("183.50"))

        with self.assertRaises(ValidationError):
            CategorySummary(
                category="food",
                spent=Decimal("10.00"),
                budget=Decimal("50.00"),
                remaining=None,
            )


if __name__ == "__main__":
    unittest.main()
