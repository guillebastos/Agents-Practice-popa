"""Pure CSV reading and writing helpers for expenses."""

import csv
from decimal import Decimal
from pathlib import Path

from expense_tracker.models import (
    CSV_HEADERS,
    Expense,
    ValidationError,
    parse_category,
    parse_date,
    parse_description,
    parse_money,
)

CSV_ENCODING = "utf-8"
CSV_LINE_TERMINATOR = "\n"
HEADER_LINE_NUMBER = 1
FIRST_DATA_LINE_NUMBER = 2

ParsedExpenseRow = tuple[str, str, Decimal, str]


def read_expenses_csv(path: Path) -> list[ParsedExpenseRow]:
    """Read and validate all expense rows from a UTF-8 CSV file in memory."""
    csv_path = Path(path)
    if not csv_path.exists():
        raise ValidationError(f"CSV file not found: '{csv_path}'.")

    parsed_rows: list[ParsedExpenseRow] = []
    try:
        with csv_path.open(mode="r", encoding=CSV_ENCODING, newline="") as handle:
            reader = csv.reader(handle)
            header = next(reader, None)
            if header is None or tuple(header) != CSV_HEADERS:
                expected = ",".join(CSV_HEADERS)
                raise ValidationError(
                    f"Line {HEADER_LINE_NUMBER}: Invalid CSV header. Expected '{expected}'."
                )

            expected_columns = len(CSV_HEADERS)
            for line_number, row in enumerate(reader, start=FIRST_DATA_LINE_NUMBER):
                if len(row) != expected_columns:
                    raise ValidationError(
                        f"Line {line_number}: Expected {expected_columns} columns, got {len(row)}."
                    )
                raw_date, raw_category, raw_amount, raw_description = row
                try:
                    valid_date = parse_date(raw_date)
                    valid_category = parse_category(raw_category)
                    valid_amount = parse_money(raw_amount, field_name="Amount")
                    valid_description = parse_description(raw_description)
                except ValidationError as exc:
                    raise ValidationError(f"Line {line_number}: {exc}") from exc

                parsed_rows.append(
                    (valid_date, valid_category, valid_amount, valid_description)
                )
    except UnicodeDecodeError as exc:
        raise ValidationError(
            f"CSV file '{csv_path}' is not valid UTF-8."
        ) from exc
    except csv.Error as exc:
        raise ValidationError(f"Malformed CSV file '{csv_path}': {exc}") from exc

    return parsed_rows


def write_expenses_csv(path: Path, expenses: list[Expense]) -> int:
    """Write expenses to a UTF-8 CSV file, creating parent directories if needed."""
    csv_path = Path(path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open(mode="w", encoding=CSV_ENCODING, newline="") as handle:
        writer = csv.writer(handle, lineterminator=CSV_LINE_TERMINATOR)
        writer.writerow(CSV_HEADERS)
        for expense in expenses:
            writer.writerow(
                [
                    expense.date,
                    expense.category,
                    f"{expense.amount:.2f}",
                    expense.description,
                ]
            )
    return len(expenses)
