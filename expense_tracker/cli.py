"""Command-line interface, argument parsing, and plain-text formatting."""

import argparse
from decimal import Decimal
import os
from pathlib import Path
import sys

from expense_tracker.filters import (
    CategoryFilter,
    CompositeFilter,
    ExpenseFilter,
    MinAmountFilter,
    MonthFilter,
)
from expense_tracker.models import Expense, MonthlySummary, ValidationError
from expense_tracker.service import ExpenseService
from expense_tracker.storage import JsonStorageRepository

STORAGE_ENV_VAR = "EXPENSE_TRACKER_STORAGE"
DEFAULT_STORAGE_PATH = Path("data/store.json")
EXIT_OK = 0
EXIT_ERROR = 1
NOT_APPLICABLE = "N/A"


def resolve_storage_path(cli_storage: str | None) -> Path:
    """Resolve storage path: CLI flag > EXPENSE_TRACKER_STORAGE > default."""
    if cli_storage is not None:
        cleaned_cli = cli_storage.strip()
        if not cleaned_cli:
            raise ValidationError("Storage path cannot be empty.")
        return Path(cleaned_cli)

    env_storage = os.environ.get(STORAGE_ENV_VAR)
    if env_storage is not None and env_storage.strip():
        return Path(env_storage.strip())

    return DEFAULT_STORAGE_PATH


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser with a shared --storage parent parser."""
    storage_parent = argparse.ArgumentParser(add_help=False)
    storage_parent.add_argument(
        "--storage",
        dest="storage",
        default=argparse.SUPPRESS,
        help="Path to the local JSON storage file.",
    )

    parser = argparse.ArgumentParser(
        prog="expense_tracker",
        parents=[storage_parent],
        description="Track daily expenses and monthly category budgets.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser(
        "add",
        parents=[storage_parent],
        help="Record a new expense.",
    )
    add_parser.add_argument("--date", required=True, help="Expense date (YYYY-MM-DD).")
    add_parser.add_argument("--category", required=True, help="Expense category.")
    add_parser.add_argument("--amount", required=True, help="Positive amount (max 2 dp).")
    add_parser.add_argument("--description", required=True, help="Expense description.")

    budget_parser = subparsers.add_parser(
        "budget",
        parents=[storage_parent],
        help="Set or overwrite a monthly category budget.",
    )
    budget_parser.add_argument("--month", required=True, help="Target month (YYYY-MM).")
    budget_parser.add_argument("--category", required=True, help="Budget category.")
    budget_parser.add_argument("--limit", required=True, help="Positive limit (max 2 dp).")

    list_parser = subparsers.add_parser(
        "list",
        parents=[storage_parent],
        help="List stored expenses with optional filters.",
    )
    list_parser.add_argument("--month", default=None, help="Filter by month (YYYY-MM).")
    list_parser.add_argument("--category", default=None, help="Filter by category.")
    list_parser.add_argument(
        "--min-amount",
        dest="min_amount",
        default=None,
        help="Filter by minimum amount (inclusive, max 2 dp).",
    )

    summary_parser = subparsers.add_parser(
        "summary",
        parents=[storage_parent],
        help="Show monthly spending and remaining budgets.",
    )
    summary_parser.add_argument("--month", required=True, help="Target month (YYYY-MM).")
    summary_parser.add_argument("--category", default=None, help="Filter by category.")

    export_parser = subparsers.add_parser(
        "export-csv",
        parents=[storage_parent],
        help="Export expenses to a UTF-8 CSV file.",
    )
    export_parser.add_argument("--file", dest="file_path", required=True, help="Output CSV path.")
    export_parser.add_argument("--month", default=None, help="Filter by month (YYYY-MM).")
    export_parser.add_argument("--category", default=None, help="Filter by category.")
    export_parser.add_argument(
        "--min-amount",
        dest="min_amount",
        default=None,
        help="Filter by minimum amount (inclusive, max 2 dp).",
    )

    import_parser = subparsers.add_parser(
        "import-csv",
        parents=[storage_parent],
        help="Import expenses atomically from a UTF-8 CSV file.",
    )
    import_parser.add_argument("--file", dest="file_path", required=True, help="Input CSV path.")

    return parser


def _build_filter(
    month: str | None,
    category: str | None,
    min_amount: str | None = None,
) -> ExpenseFilter:
    filters: list[ExpenseFilter] = []
    if month is not None:
        filters.append(MonthFilter(month))
    if category is not None:
        filters.append(CategoryFilter(category))
    if min_amount is not None:
        filters.append(MinAmountFilter(min_amount))
    return CompositeFilter(tuple(filters))


def _require_file_path(raw_path: str) -> Path:
    cleaned = raw_path.strip()
    if not cleaned:
        raise ValidationError("File path cannot be empty.")
    return Path(cleaned)


def _format_expense_list(expenses: list[Expense], total: Decimal) -> str:
    if not expenses:
        return f"No expenses found.\nTotal: {total:.2f}"

    lines = ["ID | Date | Category | Amount | Description"]
    for expense in expenses:
        lines.append(
            f"{expense.id} | {expense.date} | {expense.category} | "
            f"{expense.amount:.2f} | {expense.description}"
        )
    lines.append(f"Total: {total:.2f}")
    return "\n".join(lines)


def _format_monthly_summary(summary: MonthlySummary) -> str:
    lines = [f"Month: {summary.month}"]
    if not summary.categories:
        lines.append("No records for this period.")
        lines.append("Total spent: 0.00")
        return "\n".join(lines)

    lines.append("Category | Spent | Budget | Remaining")
    for item in summary.categories:
        budget_text = (
            NOT_APPLICABLE if item.budget is None else f"{item.budget:.2f}"
        )
        remaining_text = (
            NOT_APPLICABLE if item.remaining is None else f"{item.remaining:.2f}"
        )
        lines.append(
            f"{item.category} | {item.spent:.2f} | {budget_text} | {remaining_text}"
        )
    lines.append(f"Total spent: {summary.total_spent:.2f}")
    return "\n".join(lines)


def _execute_command(args: argparse.Namespace, service: ExpenseService) -> str:
    if args.command == "add":
        expense = service.add_expense(
            date=args.date,
            category=args.category,
            amount=args.amount,
            description=args.description,
        )
        return (
            f"Added expense #{expense.id}: {expense.date} | "
            f"{expense.category} | {expense.amount:.2f} | {expense.description}"
        )

    if args.command == "budget":
        budget = service.set_budget(
            month=args.month,
            category=args.category,
            limit=args.limit,
        )
        return f"Set budget for {budget.month} [{budget.category}]: {budget.limit:.2f}"

    if args.command == "list":
        expense_filter = _build_filter(args.month, args.category, args.min_amount)
        expenses, total = service.list_expenses(expense_filter)
        return _format_expense_list(expenses, total)

    if args.command == "summary":
        summary = service.get_monthly_summary(
            month=args.month,
            category=args.category,
        )
        return _format_monthly_summary(summary)

    if args.command == "export-csv":
        csv_path = _require_file_path(args.file_path)
        expense_filter = _build_filter(args.month, args.category, args.min_amount)
        count = service.export_csv(csv_path, expense_filter)
        return f"Exported {count} expense(s) to {args.file_path}"

    if args.command == "import-csv":
        csv_path = _require_file_path(args.file_path)
        count = service.import_csv(csv_path)
        return f"Imported {count} expense(s) from {args.file_path}"

    raise ValidationError(f"Unknown command '{args.command}'.")


def main(argv: list[str] | None = None) -> int:
    """Parse CLI arguments, execute the requested command, and return an exit code."""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        if exc.code is None:
            return EXIT_OK
        if isinstance(exc.code, int):
            return exc.code
        print(f"Error: {exc.code}", file=sys.stderr)
        return EXIT_ERROR

    try:
        cli_storage = getattr(args, "storage", None)
        storage_path = resolve_storage_path(cli_storage)
        repository = JsonStorageRepository(storage_path)
        service = ExpenseService(repository)
        output = _execute_command(args, service)
    except (ValidationError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    print(output)
    return EXIT_OK
