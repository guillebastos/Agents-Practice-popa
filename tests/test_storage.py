"""Unit tests for storage repositories."""

from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest

from expense_tracker.models import Budget, Expense, ValidationError
from expense_tracker.storage import (
    InMemoryStorageRepository,
    JsonStorageRepository,
    StorageRepository,
)


class TestInMemoryStorageRepository(unittest.TestCase):
    def test_contract_and_isolation(self) -> None:
        repo: StorageRepository = InMemoryStorageRepository()
        self.assertEqual(repo.load_expenses(), [])
        self.assertEqual(repo.load_budgets(), [])

        expense = Expense(
            id=1,
            date="2026-03-10",
            category="food",
            amount=Decimal("24.50"),
            description="Groceries",
        )
        budget = Budget(month="2026-03", category="food", limit=Decimal("150.00"))

        expenses_input = [expense]
        budgets_input = [budget]
        repo.save_expenses(expenses_input)
        repo.save_budgets(budgets_input)

        expenses_input.clear()
        budgets_input.clear()

        loaded_expenses = repo.load_expenses()
        loaded_budgets = repo.load_budgets()
        self.assertEqual(loaded_expenses, [expense])
        self.assertEqual(loaded_budgets, [budget])

        loaded_expenses.clear()
        loaded_budgets.clear()
        self.assertEqual(repo.load_expenses(), [expense])
        self.assertEqual(repo.load_budgets(), [budget])


class TestJsonStorageRepository(unittest.TestCase):
    def setUp(self) -> None:
        self._temp_dir = tempfile.TemporaryDirectory()
        self.base_path = Path(self._temp_dir.name)

    def tearDown(self) -> None:
        self._temp_dir.cleanup()

    def test_missing_file_returns_empty_without_creating_file(self) -> None:
        store_path = self.base_path / "nested" / "store.json"
        repo = JsonStorageRepository(store_path)

        self.assertEqual(repo.load_expenses(), [])
        self.assertEqual(repo.load_budgets(), [])
        self.assertFalse(store_path.exists())
        self.assertFalse(store_path.parent.exists())

    def test_save_creates_parent_dirs_and_persists_two_decimal_strings(self) -> None:
        store_path = self.base_path / "deep" / "dir" / "store.json"
        repo = JsonStorageRepository(store_path)

        expense = Expense(
            id=1,
            date="2026-03-10",
            category="Food",
            amount=Decimal("24.5"),
            description="Groceries",
        )
        budget = Budget(month="2026-03", category="Food", limit=Decimal("150"))

        repo.save_expenses([expense])
        repo.save_budgets([budget])

        self.assertTrue(store_path.exists())
        raw = json.loads(store_path.read_text(encoding="utf-8"))
        self.assertEqual(
            raw,
            {
                "expenses": [
                    {
                        "id": 1,
                        "date": "2026-03-10",
                        "category": "food",
                        "amount": "24.50",
                        "description": "Groceries",
                    }
                ],
                "budgets": [
                    {
                        "month": "2026-03",
                        "category": "food",
                        "limit": "150.00",
                    }
                ],
            },
        )

        reloaded = JsonStorageRepository(store_path)
        self.assertEqual(reloaded.load_expenses(), [expense])
        self.assertEqual(reloaded.load_budgets(), [budget])

    def test_saving_one_collection_preserves_the_other(self) -> None:
        store_path = self.base_path / "store.json"
        repo = JsonStorageRepository(store_path)

        expense = Expense(
            id=1,
            date="2026-03-05",
            category="food",
            amount=Decimal("12.00"),
            description="Lunch",
        )
        budget = Budget(month="2026-03", category="books", limit=Decimal("40.00"))

        repo.save_budgets([budget])
        repo.save_expenses([expense])

        self.assertEqual(repo.load_expenses(), [expense])
        self.assertEqual(repo.load_budgets(), [budget])

    def test_malformed_json_raises_validation_error(self) -> None:
        store_path = self.base_path / "broken.json"
        store_path.write_text("{not valid json", encoding="utf-8")
        repo = JsonStorageRepository(store_path)

        with self.assertRaises(ValidationError):
            repo.load_expenses()
        with self.assertRaises(ValidationError):
            repo.load_budgets()
        with self.assertRaises(ValidationError):
            repo.save_expenses([])

    def test_invalid_utf8_raises_validation_error(self) -> None:
        store_path = self.base_path / "binary.json"
        store_path.write_bytes(b"\xff\xfe\x00\x01")
        repo = JsonStorageRepository(store_path)

        with self.assertRaises(ValidationError):
            repo.load_expenses()

    def test_invalid_schema_structures_raise_validation_error(self) -> None:
        invalid_payloads = [
            [],
            {"expenses": []},
            {"expenses": {}, "budgets": []},
            {"expenses": [], "budgets": {}, },
            {"expenses": [], "budgets": [], "extra": []},
            {"expenses": [{"id": 1}], "budgets": []},
            {
                "expenses": [
                    {
                        "id": 1,
                        "date": "2026-03-10",
                        "category": "food",
                        "amount": 24.5,
                        "description": "Float instead of string",
                    }
                ],
                "budgets": [],
            },
            {
                "expenses": [
                    {
                        "id": 1,
                        "date": "2026-02-30",
                        "category": "food",
                        "amount": "10.00",
                        "description": "Invalid date",
                    }
                ],
                "budgets": [],
            },
            {
                "expenses": [
                    {
                        "id": 1,
                        "date": "2026-03-01",
                        "category": "food",
                        "amount": "10.00",
                        "description": "First",
                    },
                    {
                        "id": 1,
                        "date": "2026-03-02",
                        "category": "food",
                        "amount": "20.00",
                        "description": "Duplicate ID",
                    },
                ],
                "budgets": [],
            },
            {
                "expenses": [],
                "budgets": [
                    {"month": "2026-03", "category": "food", "limit": 100},
                ],
            },
            {
                "expenses": [],
                "budgets": [
                    {"month": "2026-03", "category": "food", "limit": "100.00"},
                    {"month": "2026-03", "category": "food", "limit": "200.00"},
                ],
            },
        ]

        for idx, payload in enumerate(invalid_payloads):
            with self.subTest(idx=idx, payload=payload):
                store_path = self.base_path / f"invalid_{idx}.json"
                store_path.write_text(json.dumps(payload), encoding="utf-8")
                repo = JsonStorageRepository(store_path)
                with self.assertRaises(ValidationError):
                    repo.load_expenses()


if __name__ == "__main__":
    unittest.main()
