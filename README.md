# Expense Tracker (v1.0.0)

Command-line application for tracking daily expenses and monthly category budgets in a local JSON file using Python 3.13 and the standard library only.

## Local Usage

Requires Python 3.13+. No third-party dependencies are needed.

### Storage Path Resolution

The JSON storage path is resolved in this order:
1. `--storage <path>` (works before or after the subcommand)
2. `EXPENSE_TRACKER_STORAGE` environment variable
3. Default: `data/store.json`

### Commands

Record an expense:
```bash
python -m expense_tracker add --date 2026-03-05 --category Food --amount 120.00 --description "Monthly groceries"
```

Set or overwrite a monthly category budget:
```bash
python -m expense_tracker budget --month 2026-03 --category food --limit 150.00
```

List and filter expenses (optional `--month`, `--category`, and `--min-amount` combined via AND):
```bash
python -m expense_tracker list --month 2026-03 --category food --min-amount 45.50
```

View a monthly summary with remaining budgets:
```bash
python -m expense_tracker summary --month 2026-03
```

Export expenses to CSV (supports the same optional `--month`, `--category`, and `--min-amount` filters):
```bash
python -m expense_tracker export-csv --file out.csv --month 2026-03 --category food --min-amount 45.50
```

Import expenses atomically from CSV:
```bash
python -m expense_tracker import-csv --file out.csv
```

Override the storage file path (before or after the subcommand):
```bash
python -m expense_tracker --storage tmp.json list
python -m expense_tracker list --storage tmp.json
```

### Run Unit Tests Locally

```bash
python -m unittest discover -s tests -v
```

## Docker Usage

### Build the Image

```bash
docker build -t expense-tracker:1.0.0 .
```

### Run Unit Tests Inside Docker

```bash
docker run --rm --entrypoint python expense-tracker:1.0.0 -m unittest discover -s tests -v
```

### Persist Data Across Container Replacement

The image sets `EXPENSE_TRACKER_STORAGE=/data/store.json` and declares `/data` as a volume. Mount a named Docker volume to `/data` so expenses and budgets survive across separate `docker run --rm` invocations:

```bash
docker volume create expense-data
docker run --rm -v expense-data:/data expense-tracker:1.0.0 add --date 2026-03-10 --category food --amount 25.00 --description "Supermarket"
docker run --rm -v expense-data:/data expense-tracker:1.0.0 budget --month 2026-03 --category food --limit 100.00
docker run --rm -v expense-data:/data expense-tracker:1.0.0 summary --month 2026-03
```

Expected output of the third container:
```text
Month: 2026-03
Category | Spent | Budget | Remaining
food | 25.00 | 100.00 | 75.00
Total spent: 25.00
```

To clean up the test volume afterward:
```bash
docker volume rm expense-data
```
