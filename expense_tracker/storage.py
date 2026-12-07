"""Storage repository abstraction and JSON / in-memory implementations."""

from abc import ABC, abstractmethod
import json
from pathlib import Path

from expense_tracker.models import (
    Budget,
    Expense,
    ValidationError,
    parse_money,
)

EXPENSES_KEY = "expenses"
BUDGETS_KEY = "budgets"
STORE_KEYS = frozenset({EXPENSES_KEY, BUDGETS_KEY})
EXPENSE_KEYS = frozenset({"id", "date", "category", "amount", "description"})
BUDGET_KEYS = frozenset({"month", "category", "limit"})
JSON_INDENT = 2
STORAGE_ENCODING = "utf-8"


class StorageRepository(ABC):
    """Abstract persistence contract for expenses and monthly budgets."""

    @abstractmethod
    def load_expenses(self) -> list[Expense]:
        """Return all stored expenses."""

    @abstractmethod
    def save_expenses(self, expenses: list[Expense]) -> None:
        """Persist the full list of expenses."""

    @abstractmethod
    def load_budgets(self) -> list[Budget]:
        """Return all stored monthly budgets."""

    @abstractmethod
    def save_budgets(self, budgets: list[Budget]) -> None:
        """Persist the full list of monthly budgets."""


class InMemoryStorageRepository(StorageRepository):
    """In-memory repository used for unit tests and isolated runs."""

    def __init__(self) -> None:
        self._expenses: list[Expense] = []
        self._budgets: list[Budget] = []

    def load_expenses(self) -> list[Expense]:
        return list(self._expenses)

    def save_expenses(self, expenses: list[Expense]) -> None:
        self._expenses = list(expenses)

    def load_budgets(self) -> list[Budget]:
        return list(self._budgets)

    def save_budgets(self, budgets: list[Budget]) -> None:
        self._budgets = list(budgets)


class JsonStorageRepository(StorageRepository):
    """Local JSON file repository storing expenses and budgets together."""

    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    @property
    def path(self) -> Path:
        return self._path

    def load_expenses(self) -> list[Expense]:
        expenses, _ = self._read_store()
        return expenses

    def save_expenses(self, expenses: list[Expense]) -> None:
        _, existing_budgets = self._read_store()
        self._write_store(list(expenses), existing_budgets)

    def load_budgets(self) -> list[Budget]:
        _, budgets = self._read_store()
        return budgets

    def save_budgets(self, budgets: list[Budget]) -> None:
        existing_expenses, _ = self._read_store()
        self._write_store(existing_expenses, list(budgets))

    def _read_store(self) -> tuple[list[Expense], list[Budget]]:
        if not self._path.exists():
            return [], []
        try:
            raw_text = self._path.read_text(encoding=STORAGE_ENCODING)
        except UnicodeDecodeError as exc:
            raise ValidationError(
                f"Corrupted storage file '{self._path}': invalid UTF-8 encoding."
            ) from exc

        try:
            payload = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise ValidationError(
                f"Corrupted storage file '{self._path}': invalid JSON."
            ) from exc

        if not isinstance(payload, dict) or set(payload.keys()) != STORE_KEYS:
            raise ValidationError(
                f"Invalid storage structure in '{self._path}': expected 'expenses' and 'budgets' lists."
            )

        raw_expenses = payload[EXPENSES_KEY]
        raw_budgets = payload[BUDGETS_KEY]
        if not isinstance(raw_expenses, list) or not isinstance(raw_budgets, list):
            raise ValidationError(
                f"Invalid storage structure in '{self._path}': 'expenses' and 'budgets' must be lists."
            )

        expenses = self._deserialize_expenses(raw_expenses)
        budgets = self._deserialize_budgets(raw_budgets)
        return expenses, budgets

    def _deserialize_expenses(self, raw_expenses: list[object]) -> list[Expense]:
        expenses: list[Expense] = []
        seen_ids: set[int] = set()
        for index, item in enumerate(raw_expenses):
            if not isinstance(item, dict) or set(item.keys()) != EXPENSE_KEYS:
                raise ValidationError(
                    f"Invalid expense record at index {index} in '{self._path}'."
                )
            amount_raw = item["amount"]
            if not isinstance(amount_raw, str):
                raise ValidationError(
                    f"Invalid expense amount at index {index} in '{self._path}': expected string."
                )
            expense = Expense(
                id=item["id"],
                date=item["date"],
                category=item["category"],
                amount=parse_money(amount_raw, field_name="Amount"),
                description=item["description"],
            )
            if expense.id in seen_ids:
                raise ValidationError(
                    f"Duplicate expense id #{expense.id} in '{self._path}'."
                )
            seen_ids.add(expense.id)
            expenses.append(expense)
        return expenses

    def _deserialize_budgets(self, raw_budgets: list[object]) -> list[Budget]:
        budgets: list[Budget] = []
        seen_pairs: set[tuple[str, str]] = set()
        for index, item in enumerate(raw_budgets):
            if not isinstance(item, dict) or set(item.keys()) != BUDGET_KEYS:
                raise ValidationError(
                    f"Invalid budget record at index {index} in '{self._path}'."
                )
            limit_raw = item["limit"]
            if not isinstance(limit_raw, str):
                raise ValidationError(
                    f"Invalid budget limit at index {index} in '{self._path}': expected string."
                )
            budget = Budget(
                month=item["month"],
                category=item["category"],
                limit=parse_money(limit_raw, field_name="Limit"),
            )
            pair = (budget.month, budget.category)
            if pair in seen_pairs:
                raise ValidationError(
                    f"Duplicate budget for {budget.month} [{budget.category}] in '{self._path}'."
                )
            seen_pairs.add(pair)
            budgets.append(budget)
        return budgets

    def _write_store(
        self,
        expenses: list[Expense],
        budgets: list[Budget],
    ) -> None:
        payload = {
            EXPENSES_KEY: [
                {
                    "id": expense.id,
                    "date": expense.date,
                    "category": expense.category,
                    "amount": f"{expense.amount:.2f}",
                    "description": expense.description,
                }
                for expense in expenses
            ],
            BUDGETS_KEY: [
                {
                    "month": budget.month,
                    "category": budget.category,
                    "limit": f"{budget.limit:.2f}",
                }
                for budget in budgets
            ],
        }
        serialized = json.dumps(payload, indent=JSON_INDENT, ensure_ascii=False) + "\n"
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self._path.with_name(f".{self._path.name}.tmp")
        try:
            temp_path.write_text(serialized, encoding=STORAGE_ENCODING)
            temp_path.replace(self._path)
        except OSError:
            if temp_path.exists():
                temp_path.unlink()
            raise
