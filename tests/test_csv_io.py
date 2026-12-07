"""Unit tests for CSV I/O helpers and ExpenseService CSV integration."""

from decimal import Decimal
from pathlib import Path
import tempfile
import unittest

from expense_tracker.csv_io import read_expenses_csv, write_expenses_csv
from expense_tracker.filters import CategoryFilter, CompositeFilter, MonthFilter
from expense_tracker.models import Expense, ValidationError
from expense_tracker.service import ExpenseService
from expense_tracker.storage import InMemoryStorageRepository, JsonStorageRepository


class TestCsvIo(unittest.TestCase):
    def setUp(self) -> None:
        self._temp_dir = tempfile.TemporaryDirectory()
        self.base_path = Path(self._temp_dir.name)

    def tearDown(self) -> None:
        self._temp_dir.cleanup()

    def test_write_and_read_expenses_csv_roundtrip(self) -> None:
        csv_path = self.base_path / "nested" / "expenses.csv"
        expenses = [
            Expense(
                id=1,
                date="2026-03-05",
                category="food",
                amount=Decimal("120.00"),
                description="Monthly groceries, market",
            ),
            Expense(
                id=2,
                date="2026-03-12",
                category="food",
                amount=Decimal("45.50"),
                description='Dinner "special"',
            ),
        ]

        written = write_expenses_csv(csv_path, expenses)
        self.assertEqual(written, 2)
        self.assertTrue(csv_path.exists())

        rows = read_expenses_csv(csv_path)
        self.assertEqual(
            rows,
            [
                ("2026-03-05", "food", Decimal("120.00"), "Monthly groceries, market"),
                ("2026-03-12", "food", Decimal("45.50"), 'Dinner "special"'),
            ],
        )

    def test_read_header_only_csv_is_valid(self) -> None:
        csv_path = self.base_path / "header_only.csv"
        csv_path.write_text("date,category,amount,description\n", encoding="utf-8")

        self.assertEqual(read_expenses_csv(csv_path), [])

    def test_read_missing_file_raises_validation_error(self) -> None:
        with self.assertRaises(ValidationError):
            read_expenses_csv(self.base_path / "missing.csv")

    def test_read_invalid_header_reports_line_1(self) -> None:
        csv_path = self.base_path / "bad_header.csv"
        csv_path.write_text("date,cat,amount,description\n", encoding="utf-8")

        with self.assertRaises(ValidationError) as ctx:
            read_expenses_csv(csv_path)
        self.assertIn("Line 1:", str(ctx.exception))

    def test_read_empty_file_reports_line_1(self) -> None:
        csv_path = self.base_path / "empty.csv"
        csv_path.write_text("", encoding="utf-8")

        with self.assertRaises(ValidationError) as ctx:
            read_expenses_csv(csv_path)
        self.assertIn("Line 1:", str(ctx.exception))

    def test_read_wrong_column_count_reports_line_number(self) -> None:
        csv_path = self.base_path / "bad_cols.csv"
        csv_path.write_text(
            "date,category,amount,description\n"
            "2026-03-01,food,12.50,Lunch\n"
            "2026-03-02,food,10.00\n",
            encoding="utf-8",
        )

        with self.assertRaises(ValidationError) as ctx:
            read_expenses_csv(csv_path)
        self.assertIn("Line 3:", str(ctx.exception))

    def test_read_invalid_field_reports_exact_line_and_reason(self) -> None:
        csv_path = self.base_path / "bad_amount.csv"
        csv_path.write_text(
            "date,category,amount,description\n"
            "2026-03-01,food,12.50,Lunch\n"
            "2026-03-02,food,-3.00,Invalid row\n",
            encoding="utf-8",
        )

        with self.assertRaises(ValidationError) as ctx:
            read_expenses_csv(csv_path)
        self.assertEqual(str(ctx.exception), "Line 3: Amount must be greater than 0.")

    def test_read_invalid_utf8_raises_validation_error(self) -> None:
        csv_path = self.base_path / "bad_utf8.csv"
        csv_path.write_bytes(b"\xff\xfe\x00")

        with self.assertRaises(ValidationError):
            read_expenses_csv(csv_path)


class TestServiceCsvIntegration(unittest.TestCase):
    def setUp(self) -> None:
        self._temp_dir = tempfile.TemporaryDirectory()
        self.base_path = Path(self._temp_dir.name)

    def tearDown(self) -> None:
        self._temp_dir.cleanup()

    def test_export_filtered_and_import_into_clean_store(self) -> None:
        source_service = ExpenseService(InMemoryStorageRepository())
        source_service.add_expense("2026-03-12", "food", "45.50", "Dinner out")
        source_service.add_expense("2026-03-05", "Food", "120.00", "Monthly groceries")
        source_service.add_expense("2026-03-15", "transport", "18.00", "Bus pass")

        export_path = self.base_path / "exports" / "out.csv"
        exported_count = source_service.export_csv(
            export_path,
            CompositeFilter((MonthFilter("2026-03"), CategoryFilter("food"))),
        )
        self.assertEqual(exported_count, 2)

        target_repo = InMemoryStorageRepository()
        target_service = ExpenseService(target_repo)
        target_service.add_expense("2026-02-01", "books", "15.00", "Existing")

        imported_count = target_service.import_csv(export_path)
        self.assertEqual(imported_count, 2)

        stored, total = target_service.list_expenses()
        self.assertEqual([e.id for e in stored], [1, 2, 3])
        self.assertEqual(total, Decimal("180.50"))
        self.assertEqual(stored[1].date, "2026-03-05")
        self.assertEqual(stored[2].date, "2026-03-12")

    def test_import_is_atomic_on_malformed_row(self) -> None:
        store_path = self.base_path / "store.json"
        repo = JsonStorageRepository(store_path)
        service = ExpenseService(repo)
        service.add_expense("2026-03-01", "food", "10.00", "Existing")

        bad_csv = self.base_path / "bad.csv"
        bad_csv.write_text(
            "date,category,amount,description\n"
            "2026-03-02,food,12.50,Valid row\n"
            "2026-03-03,food,-3.00,Invalid row\n",
            encoding="utf-8",
        )

        with self.assertRaises(ValidationError) as ctx:
            service.import_csv(bad_csv)
        self.assertEqual(str(ctx.exception), "Line 3: Amount must be greater than 0.")
        self.assertEqual(len(repo.load_expenses()), 1)

    def test_export_empty_store_does_not_create_storage_file(self) -> None:
        store_path = self.base_path / "nonexistent.json"
        service = ExpenseService(JsonStorageRepository(store_path))
        export_path = self.base_path / "empty.csv"

        count = service.export_csv(export_path)
        self.assertEqual(count, 0)
        self.assertFalse(store_path.exists())
        self.assertEqual(
            export_path.read_text(encoding="utf-8"),
            "date,category,amount,description\n",
        )

    def test_import_header_only_csv_leaves_storage_untouched(self) -> None:
        store_path = self.base_path / "store.json"
        service = ExpenseService(JsonStorageRepository(store_path))
        csv_path = self.base_path / "empty.csv"
        csv_path.write_text("date,category,amount,description\n", encoding="utf-8")

        imported = service.import_csv(csv_path)
        self.assertEqual(imported, 0)
        self.assertFalse(store_path.exists())


if __name__ == "__main__":
    unittest.main()
