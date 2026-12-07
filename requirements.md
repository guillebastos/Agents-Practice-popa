# Expense Tracker Requirements (v1.0.0)

## 1. Overview and Intended User

This application lets an individual user, such as a university student, track daily expenses and monthly category budgets from a terminal without external services.

## 2. Technical Environment and Execution

- **Language and runtime**: Python 3.13 using the Python standard library only (`argparse`, `csv`, `dataclasses`, `datetime`, `decimal`, `json`, `os`, `pathlib`, `sys`, `abc`, `unittest`). Zero third-party packages are allowed.
- **Interface**: Command-line application invoked with `python -m expense_tracker <subcommand> [options]`.
- **Actual test command**: `python -m unittest discover -s tests -v`

## 3. Storage and Persistence Configuration

All expenses and monthly budgets are stored in a single local JSON file with this top-level shape:

```json
{
  "expenses": [],
  "budgets": []
}
```

The storage file path is resolved in this order:
1. `--storage <path>` CLI option. This option must work both before the subcommand and after subcommand arguments via a shared `argparse` parent parser.
2. `EXPENSE_TRACKER_STORAGE` environment variable.
3. Default path: `data/store.json`.

Behavior rules for storage:
- Write commands (`add`, `budget`, `import-csv`) create parent directories automatically when saving, and write changes only after full validation succeeds.
- Read commands (`list`, `summary`, `export-csv`) never create or alter the storage file. If the storage file does not exist yet on a read command, treat the store as empty.
- If the storage file exists on disk with invalid JSON or an invalid structure, stop with `Error: ...` on `stderr` and exit code `1`.

## 4. Numbered Functional Requirements

### R1. Record an expense

Command:
```text
python -m expense_tracker add --date YYYY-MM-DD --category <name> --amount <number> --description <text> [--storage <path>]
```

Behavior:
- Assigns a sequential integer `id`: `1` when no expenses exist, or `max(existing_id) + 1` otherwise.
- Normalizes `category` by stripping outer whitespace and converting to lowercase.
- Strips outer whitespace from `description`.
- Stores `amount` rounded/represented to 2 decimal places as a `Decimal` (serialized as a 2-decimal string in JSON).
- Prints to `stdout`:
  `Added expense #<id>: <date> | <category> | <amount_2dp> | <description>`

### R2. Set a monthly category budget

Command:
```text
python -m expense_tracker budget --month YYYY-MM --category <name> --limit <number> [--storage <path>]
```

Behavior:
- Normalizes `category` by stripping outer whitespace and converting to lowercase.
- Creates a new monthly budget or overwrites the existing budget for the `(month, category)` pair.
- Stores `limit` as a 2-decimal `Decimal` (serialized as a 2-decimal string in JSON).
- Prints to `stdout`:
  `Set budget for <month> [<category>]: <limit_2dp>`

### R3. List and filter expenses

Command:
```text
python -m expense_tracker list [--month YYYY-MM] [--category <name>] [--min-amount <number>] [--storage <path>]
```

Behavior:
- Filters stored expenses by optional `--month` (`expense.date[:7] == month`), optional `--category` (case-insensitive after stripping whitespace and converting to lowercase), and optional `--min-amount` (`expense.amount >= min_amount`, see `R9`).
- Sorts matching expenses by `(date, id)` ascending.
- When at least one expense matches, prints:
  ```text
  ID | Date | Category | Amount | Description
  1 | 2026-03-10 | food | 24.50 | Groceries
  Total: 24.50
  ```
- When no expenses match, prints:
  ```text
  No expenses found.
  Total: 0.00
  ```

### R4. Monthly summary and remaining budget

Command:
```text
python -m expense_tracker summary --month YYYY-MM [--category <name>] [--storage <path>]
```

Behavior:
- Aggregates spending by category for the requested `month`, restricted to `--category` if provided.
- Includes every category that has at least one expense in that month or a budget set for that month, sorted alphabetically by `category`.
- For categories with a budget in that month, prints `Budget` (`2dp`) and `Remaining` (`limit - spent`, formatted to `2dp`, negative when overspent, such as `-15.00`).
- For categories without a budget in that month, prints `N/A` for both `Budget` and `Remaining`.
- When at least one category has expenses or a budget in that period, prints:
  ```text
  Month: 2026-03
  Category | Spent | Budget | Remaining
  food | 39.50 | 150.00 | 110.50
  transport | 18.00 | N/A | N/A
  Total spent: 57.50
  ```
- When neither expenses nor budgets exist for the requested period, prints:
  ```text
  Month: 2026-03
  No records for this period.
  Total spent: 0.00
  ```

### R5. Local JSON persistence

Behavior:
- Valid expenses and budgets survive across separate process invocations.
- When the storage path points to a mounted Docker volume (for example `EXPENSE_TRACKER_STORAGE=/data/store.json`), removing a container and starting a new container mounted to the same volume preserves all saved expenses and budgets.
- Corrupted or unreadable JSON storage files report `Error: ...` to `stderr` with exit code `1`.

### R6. Export expenses to CSV

Command:
```text
python -m expense_tracker export-csv --file <csv_path> [--month YYYY-MM] [--category <name>] [--min-amount <number>] [--storage <path>]
```

Behavior:
- Applies the same optional `--month`, `--category`, and `--min-amount` filters and `(date, id)` ascending order as `R3` and `R9`.
- Creates parent directories for `<csv_path>` if needed.
- Writes a UTF-8 CSV file with exact header `date,category,amount,description` and 2-decimal amounts.
- Prints to `stdout`:
  `Exported <N> expense(s) to <csv_path>`

### R7. Import expenses from CSV

Command:
```text
python -m expense_tracker import-csv --file <csv_path> [--storage <path>]
```

Behavior:
- Reads a UTF-8 CSV file whose first row must match the exact header `date,category,amount,description`.
- Every data row must have exactly 4 columns and pass the same field validation rules as `R1`.
- Validates the entire file in memory before saving anything.
- If all rows pass, assigns sequential IDs starting after the current highest stored ID, saves storage once, and prints:
  `Imported <N> expense(s) from <csv_path>`
- If the file is missing, unreadable, has an invalid header, or fails validation on any row, reports the error and failing line number (header is line `1`, first data row is line `2`) to `stderr`, exits with code `1`, and leaves stored data untouched.

### R8. Validation and error reporting

Behavior:
- Domain, validation, JSON storage, and file I/O errors write `Error: <clear message>` to `stderr`, print no Python traceback, leave persisted data unchanged, and return exit code `1`.
- CLI syntax errors (unknown subcommands or missing required flags) handled by `argparse` write usage info to `stderr` and return exit code `2`.

### R9. Filter expenses by minimum amount

Commands:
```text
python -m expense_tracker list [--month YYYY-MM] [--category <name>] [--min-amount <number>] [--storage <path>]
python -m expense_tracker export-csv --file <csv_path> [--month YYYY-MM] [--category <name>] [--min-amount <number>] [--storage <path>]
```

Behavior:
- `list` and `export-csv` accept an optional `--min-amount <number>` flag validated with `parse_money` (finite positive decimal, at most 2 decimal places).
- Keeps only expenses where `expense.amount >= min_amount`.
- Combines via logical AND with optional `--month` and `--category` filters.
- Rejects invalid `--min-amount` values (e.g., `0`, `-5`, `1.234`, `abc`) with `Error: ...` on `stderr` and exit code `1`.

## 5. Valid and Invalid Inputs

| Field | Valid input | Invalid input (rejected with exit code 1) |
| :--- | :--- | :--- |
| `date` | Strict 10-character `YYYY-MM-DD` string representing a real calendar date (checked via `datetime.date.fromisoformat`) | Wrong length or separator (`2026-3-1`, `2026/03/01`), impossible dates (`2026-02-30`, `2026-13-01`), empty string |
| `month` | Strict 7-character `YYYY-MM` string with year `0001`..`9999` and month `01`..`12` | `2026-3`, `2026-00`, `2026-13`, full date `2026-03-10`, empty string |
| `category` | Non-empty after trimming, 1 to 50 characters, normalized to lowercase; no commas, newlines, or control characters | Empty or whitespace-only, over 50 chars, contains `,`, `\n`, `\r`, or control characters |
| `amount` / `limit` / `min-amount` | Finite decimal number strictly greater than `0`, at most 2 decimal places (`12`, `12.5`, `12.50`) | `0`, `-5.00`, `12.345`, `NaN`, `Infinity`, `-Infinity`, `abc`, empty string |
| `description` | Non-empty after trimming, 1 to 200 characters; no newlines or control characters | Empty or whitespace-only, over 200 chars, contains `\n`, `\r`, or control characters |
| CSV file | Existing UTF-8 file with exact header `date,category,amount,description` and valid 4-column rows | Missing file, wrong header, wrong column count on any row, invalid field on any row |

## 6. Acceptance Examples

### A1. Record expenses, set budgets, and view monthly summary (with overspend and no-budget category)

```text
$ python -m expense_tracker --storage tmp_a1.json add --date 2026-03-05 --category Food --amount 120.00 --description "Monthly groceries"
Added expense #1: 2026-03-05 | food | 120.00 | Monthly groceries

$ python -m expense_tracker --storage tmp_a1.json add --date 2026-03-12 --category food --amount 45.50 --description "Dinner out"
Added expense #2: 2026-03-12 | food | 45.50 | Dinner out

$ python -m expense_tracker --storage tmp_a1.json add --date 2026-03-15 --category Transport --amount 18.00 --description "Bus pass"
Added expense #3: 2026-03-15 | transport | 18.00 | Bus pass

$ python -m expense_tracker --storage tmp_a1.json budget --month 2026-03 --category food --limit 150.00
Set budget for 2026-03 [food]: 150.00

$ python -m expense_tracker --storage tmp_a1.json budget --month 2026-03 --category books --limit 40.00
Set budget for 2026-03 [books]: 40.00

$ python -m expense_tracker --storage tmp_a1.json summary --month 2026-03
Month: 2026-03
Category | Spent | Budget | Remaining
books | 0.00 | 40.00 | 40.00
food | 165.50 | 150.00 | -15.50
transport | 18.00 | N/A | N/A
Total spent: 183.50
```
Exit code: `0` for every command.

### A2. Filter expense list by month and category

```text
$ python -m expense_tracker --storage tmp_a1.json list --month 2026-03 --category FOOD
ID | Date | Category | Amount | Description
1 | 2026-03-05 | food | 120.00 | Monthly groceries
2 | 2026-03-12 | food | 45.50 | Dinner out
Total: 165.50
```
Exit code: `0`.

### A3. Reject invalid inputs without corrupting stored data

```text
$ python -m expense_tracker --storage tmp_a1.json add --date 2026-02-30 --category food --amount 10 --description "Bad date"
(stderr) Error: Invalid date '2026-02-30'. Expected YYYY-MM-DD.
(exit code 1)

$ python -m expense_tracker --storage tmp_a1.json add --date 2026-03-20 --category food --amount -5 --description "Negative"
(stderr) Error: Amount must be greater than 0.
(exit code 1)

$ python -m expense_tracker --storage tmp_a1.json add --date 2026-03-20 --category food --amount 1.234 --description "Too precise"
(stderr) Error: Amount must have at most 2 decimal places.
(exit code 1)
```
Running `list` afterward still shows only IDs 1, 2, and 3.

### A4. Export to CSV, import into a clean store, and reject malformed CSV atomically

```text
$ python -m expense_tracker --storage tmp_a1.json export-csv --file out.csv --month 2026-03 --category food
Exported 2 expense(s) to out.csv

$ python -m expense_tracker --storage tmp_a4.json import-csv --file out.csv
Imported 2 expense(s) from out.csv
```

Given `bad.csv`:
```csv
date,category,amount,description
2026-03-01,food,12.50,Lunch
2026-03-02,food,-3.00,Invalid row
```

```text
$ python -m expense_tracker --storage tmp_a4.json import-csv --file bad.csv
(stderr) Error: Line 3: Amount must be greater than 0.
(exit code 1)
```
Running `list --storage tmp_a4.json` afterward still shows only the 2 valid rows imported before `bad.csv`.

### A5. Data survives container replacement in Docker

```text
$ docker volume create expense-data
$ docker run --rm -v expense-data:/data expense-tracker:1.0.0 add --date 2026-03-10 --category food --amount 25.00 --description "Supermarket"
$ docker run --rm -v expense-data:/data expense-tracker:1.0.0 budget --month 2026-03 --category food --limit 100.00
$ docker run --rm -v expense-data:/data expense-tracker:1.0.0 summary --month 2026-03
Month: 2026-03
Category | Spent | Budget | Remaining
food | 25.00 | 100.00 | 75.00
Total spent: 25.00
```
Each `docker run --rm` starts a new container after the previous one is removed, and the third container reads the expense and budget saved by the first two containers.

### A6. Filter expenses by minimum amount on `list` and `export-csv` (R9)

Given the stored data from `A1` (`tmp_a1.json`):
```text
$ python -m expense_tracker --storage tmp_a1.json list --month 2026-03 --min-amount 45.50
ID | Date | Category | Amount | Description
1 | 2026-03-05 | food | 120.00 | Monthly groceries
2 | 2026-03-12 | food | 45.50 | Dinner out
Total: 165.50

$ python -m expense_tracker --storage tmp_a1.json list --month 2026-03 --category food --min-amount 100
ID | Date | Category | Amount | Description
1 | 2026-03-05 | food | 120.00 | Monthly groceries
Total: 120.00

$ python -m expense_tracker --storage tmp_a1.json export-csv --file high.csv --month 2026-03 --min-amount 45.50
Exported 2 expense(s) to high.csv

$ python -m expense_tracker --storage tmp_a1.json list --min-amount 0
(stderr) Error: Amount must be greater than 0.
(exit code 1)
```
Exit code: `0` for the first three commands, `1` for the invalid `--min-amount`.

## 7. Scope Exclusions

The `v1.0.0` release excludes:
- Multiple users, authentication, or user accounts.
- Multiple currencies or currency conversion.
- Editing or deleting individual stored expenses.
- Interactive shell menus, graphical interfaces, or HTTP servers.
- External databases or third-party Python dependencies.
