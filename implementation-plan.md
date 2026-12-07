# Expense Tracker Implementation Plan (v1.0.0)

## 1. Module Responsibilities, Interfaces, and Dependencies

The codebase is organized as a single Python package (`expense_tracker/`) with unit tests under `tests/`. All dependencies point inward toward domain types and abstract interfaces.

| Module | Responsibility | Public Interface | Dependencies |
| :--- | :--- | :--- | :--- |
| `expense_tracker/__init__.py` | Package version metadata | `__version__ = "1.0.0"` | Standard library only |
| `expense_tracker/models.py` | Constants, input validation, immutable domain records | `ValidationError`, `parse_date`, `parse_month`, `parse_category`, `parse_money`, `parse_description`, `Expense`, `Budget`, `CategorySummary`, `MonthlySummary` | `dataclasses`, `datetime`, `decimal` |
| `expense_tracker/storage.py` | Abstract persistence contract plus JSON and in-memory backends | `StorageRepository(ABC)` (`load_expenses`, `save_expenses`, `load_budgets`, `save_budgets`), `JsonStorageRepository(path: Path)`, `InMemoryStorageRepository()` | `abc`, `json`, `pathlib`, `models` |
| `expense_tracker/filters.py` | Composable expense filter criteria | `ExpenseFilter(ABC)` (`matches(expense: Expense) -> bool`), `MonthFilter(month: str)`, `CategoryFilter(category: str)`, `MinAmountFilter(min_amount: str \| Decimal)`, `CompositeFilter(filters: tuple[ExpenseFilter, ...])` | `abc`, `decimal`, `models` |
| `expense_tracker/csv_io.py` | Pure CSV reading and writing functions | `read_expenses_csv(path: Path) -> list[tuple[str, str, Decimal, str]]`, `write_expenses_csv(path: Path, expenses: list[Expense]) -> int` | `csv`, `decimal`, `pathlib`, `models` |
| `expense_tracker/service.py` | Application use cases and monthly summary calculation | `ExpenseService(repository: StorageRepository)` (`add_expense`, `set_budget`, `list_expenses`, `get_monthly_summary`, `export_csv`, `import_csv`) | `decimal`, `pathlib`, `models`, `storage`, `filters`, `csv_io` |
| `expense_tracker/cli.py` | Argument parsing, storage path resolution, text formatting | `resolve_storage_path(cli_storage: str | None) -> Path`, `build_parser() -> argparse.ArgumentParser`, `main(argv: list[str] | None = None) -> int` | `argparse`, `os`, `pathlib`, `sys`, `models`, `storage`, `filters`, `service` |
| `expense_tracker/__main__.py` | Module entrypoint (`python -m expense_tracker`) | `raise SystemExit(main())` | `cli` |

### Key Interface Contracts

1. `StorageRepository(ABC)` in `expense_tracker/storage.py`:
   - `load_expenses(self) -> list[Expense]`
   - `save_expenses(self, expenses: list[Expense]) -> None`
   - `load_budgets(self) -> list[Budget]`
   - `save_budgets(self, budgets: list[Budget]) -> None`
2. `ExpenseFilter(ABC)` in `expense_tracker/filters.py`:
   - `matches(self, expense: Expense) -> bool`
3. `ExpenseService` in `expense_tracker/service.py`:
   - Receives `StorageRepository` through `__init__(self, repository: StorageRepository)`.
   - Never prints to `stdout` or `stderr`, and never parses CLI flags.

## 2. Course Principles (3.1 SOLID and Clean Code)

### SOLID Principles

- **SRP (Single Responsibility Principle)**: Input parsing and domain types live in `models.py`, JSON file serialization lives in `storage.py`, CSV parsing lives in `csv_io.py`, filtering lives in `filters.py`, business rules live in `service.py`, and text I/O lives in `cli.py`.
- **OCP (Open/Closed Principle)**: Adding a new filter criterion only requires writing a new class implementing `ExpenseFilter`. Adding `MinAmountFilter` for `R9` extends `filters.py` without modifying `MonthFilter`, `CategoryFilter`, `CompositeFilter`, or `ExpenseService` (`list_expenses` and `export_csv` stay closed to modification).
- **LSP (Liskov Substitution Principle)**: `JsonStorageRepository` and `InMemoryStorageRepository` honor the exact contract of `StorageRepository`, returning empty lists when uninitialized and preserving all saved records. `MonthFilter`, `CategoryFilter`, `MinAmountFilter`, and `CompositeFilter` all behave consistently as `ExpenseFilter`.
- **ISP (Interface Segregation Principle)**: `StorageRepository` contains only expense and budget persistence operations. CSV import/export stays outside `StorageRepository` so `InMemoryStorageRepository` does not have to stub unrelated file export methods.
- **DIP (Dependency Inversion Principle)**: `ExpenseService` depends on the `StorageRepository` abstraction passed into its constructor rather than instantiating `JsonStorageRepository` internally.

### Clean Code Practices (3.1)

- **Magic Numbers**: Replace literal sizes, precision values, and header lists with named constants in `models.py` (`DATE_LENGTH = 10`, `MONTH_LENGTH = 7`, `MAX_CATEGORY_LENGTH = 50`, `MAX_DESCRIPTION_LENGTH = 200`, `MONEY_QUANTUM = Decimal("0.01")`, `CSV_HEADERS = ("date", "category", "amount", "description")`).
- **Make Invalid States Impossible**: Use `@dataclass(frozen=True)` for `Expense`, `Budget`, `CategorySummary`, and `MonthlySummary`, and parse all external inputs through the validation helpers before constructing domain objects.
- **Avoid Side Effects**: `list_expenses` and `get_monthly_summary` compute results without mutating stored data or printing. `read_expenses_csv` validates every CSV row before `ExpenseService.import_csv` writes anything to `StorageRepository`.
- **DRY (Don't Repeat Yourself)**: `ExpenseService.add_expense` and `csv_io.read_expenses_csv` share the same validators in `models.py`. `list_expenses` and `export_csv` share the same `ExpenseFilter` matching and `(date, id)` sorting helper.
- **One Level of Abstraction**: `cli.py` handles flags, exit codes, and plain-text output; `service.py` coordinates use cases; low-level JSON and CSV serialization sit in `storage.py` and `csv_io.py`.

## 3. Programming Patterns (3.3) and Proportionality

### Pattern 1: Strategy (Behavioral)

- **Problem**: `list` and `export-csv` accept optional filter flags that can grow in future revisions. Putting conditional `if/elif` chains inside `ExpenseService` mixes filtering logic into core service workflows and forces changes to `ExpenseService` whenever a new criterion appears.
- **Participants**:
  - Strategy interface: `ExpenseFilter` (`filters.py`)
  - Concrete strategies: `MonthFilter`, `CategoryFilter`, and `MinAmountFilter` (`filters.py`)
  - Context: `ExpenseService` (`service.py`), using the filter inside `list_expenses` and `export_csv` without needing changes when new strategies are added
- **Benefit**: Keeps each filter rule small and independent (SRP) and allows adding new filters without touching `ExpenseService` (OCP).
- **Simpler alternative**: A single helper function `matches_filter(expense, month=None, category=None)` with plain `if` checks. If the filter set stayed permanently fixed at two flags, that helper would need fewer classes (KISS).

### Pattern 2: Composite (Structural)

- **Problem**: A user can pass zero filters, one filter (`--month` or `--category`), or several filters together. Handling `None`, a single filter, and a list of filters differently spreads branching checks across `cli.py` and `service.py`.
- **Participants**:
  - Component interface: `ExpenseFilter` (`filters.py`)
  - Leaf components: `MonthFilter`, `CategoryFilter`, `MinAmountFilter`
  - Composite: `CompositeFilter(filters: tuple[ExpenseFilter, ...])`, which implements `ExpenseFilter.matches` by returning `True` when all child filters match (`all(f.matches(expense) for f in self._filters)`).
- **Benefit**: `ExpenseService` always accepts a single `ExpenseFilter` instance (using an empty `CompositeFilter(())` when no flags are set), keeping service signatures uniform (LSP, One level of abstraction).
- **Simpler alternative**: Passing `list[ExpenseFilter]` directly to `ExpenseService` and evaluating `all(f.matches(e) for f in filters)` inside the service. Because filters only combine with logical AND, a plain list is simpler; `CompositeFilter` is kept here because it takes about ten lines of code and gives `ExpenseService` a uniform single-object parameter.

### Explicitly Rejected Complexity (Keep Proportional)

Do **not** introduce the following patterns in `v1.0.0`:
- **Singleton** for configuration or storage: global state hides dependencies and breaks test isolation (clashes with DIP).
- **Factory Method / Abstract Factory** for file formats: `v1.0.0` only exports and imports CSV. Adding exporter factories for one format creates dead code and violates KISS.
- **Builder** for `Expense` or `Budget`: each record has four required fields, so `@dataclass(frozen=True)` with validated inputs is clearer and avoids partial unvalidated objects.
- **Custom frameworks, metaprogramming, or external libraries**: stick to plain Python 3.13 standard library code.

## 4. Ordered Implementation Steps

Every step must pass its unit tests before moving to the next step.

### Step 1: Package setup, domain models, and validators
- **Branch**: `feature/domain-and-storage` (from `develop`)
- **Files**: `expense_tracker/__init__.py`, `expense_tracker/models.py`, `tests/__init__.py`, `tests/test_models.py`
- **Requirements covered**: `R1`, `R2`, `R8`
- **Verification**: `python -m unittest tests.test_models -v`

### Step 2: Storage abstraction and repositories
- **Branch**: `feature/domain-and-storage`
- **Files**: `expense_tracker/storage.py`, `tests/test_storage.py`
- **Requirements covered**: `R5`, `R8`
- **Details**: `JsonStorageRepository` must treat a missing file as empty on `load_*`, raise `ValidationError` on malformed JSON or wrong schema, create parent directories on `save_*`, and serialize `Decimal` amounts as 2-decimal strings (`"24.50"`).
- **Verification**: `python -m unittest tests.test_storage -v`
- **Review gate**: Run `python -m unittest discover -s tests -v`, pause, and wait for human approval before merging `feature/domain-and-storage` into `develop` with `--no-ff`.

### Step 3: Filter strategies and core application service
- **Branch**: `feature/service-csv-and-cli` (from `develop`)
- **Files**: `expense_tracker/filters.py`, `expense_tracker/service.py` (methods `add_expense`, `set_budget`, `list_expenses`, `get_monthly_summary`), `tests/test_service.py`
- **Requirements covered**: `R1`, `R2`, `R3`, `R4`, `R8`
- **Verification**: `python -m unittest tests.test_service -v`

### Step 4: CSV import and export plus service integration
- **Branch**: `feature/service-csv-and-cli`
- **Files**: `expense_tracker/csv_io.py`, `expense_tracker/service.py` (methods `export_csv`, `import_csv`), `tests/test_csv_io.py`
- **Requirements covered**: `R6`, `R7`, `R8`
- **Details**: `read_expenses_csv` must verify the exact header `date,category,amount,description` and validate all rows with `models.py` before returning data, reporting line numbers (`Line <N>: ...`) on failure so `import_csv` stays atomic.
- **Verification**: `python -m unittest tests.test_csv_io -v`

### Step 5: CLI interface, entrypoint, and acceptance tests
- **Branch**: `feature/service-csv-and-cli`
- **Files**: `expense_tracker/cli.py`, `expense_tracker/__main__.py`, `tests/test_cli.py`
- **Requirements covered**: `R1` through `R8`, acceptance scenarios `A1` through `A4`
- **Details**: Use a shared `argparse` parent parser so `--storage <path>` works both before and after subcommands. Catch `ValidationError` and `OSError` in `main()`, print `Error: <message>` to `stderr`, and return exit code `1`.
- **Verification**: `python -m unittest discover -s tests -v`
- **Review gate**: Pause and wait for human approval before merging `feature/service-csv-and-cli` into `develop` with `--no-ff`.

### Step 6: Docker packaging and documentation
- **Branch**: `feature/docker-and-docs` (from `develop`)
- **Files**: `Dockerfile`, `.dockerignore`, `README.md`
- **Requirements covered**: `R5`, Docker verification (`A5`)
- **Details**:
  - `Dockerfile` uses `FROM python:3.13-slim`, sets `WORKDIR /app`, sets `PYTHONDONTWRITEBYTECODE=1`, `PYTHONUNBUFFERED=1`, and `EXPENSE_TRACKER_STORAGE=/data/store.json`, copies `expense_tracker/` and `tests/`, declares `VOLUME ["/data"]`, and sets `ENTRYPOINT ["python", "-m", "expense_tracker"]`.
  - `.dockerignore` must ignore `__pycache__/`, `*.pyc`, `.git/`, `data/`, `evidence/`, `.venv/`, and temporary CSV files, while keeping `tests/` in the build context so tests can run inside Docker.
  - `README.md` documents exact `docker build`, `docker run` (including `--entrypoint python` for running unit tests inside the container), and volume persistence commands.
- **Verification**:
  1. `docker build -t expense-tracker:1.0.0 .`
  2. `docker run --rm --entrypoint python expense-tracker:1.0.0 -m unittest discover -s tests -v`
  3. Volume persistence check across container replacement (`A5`).
- **Review gate**: Pause and wait for human approval before merging `feature/docker-and-docs` into `develop` with `--no-ff`.

### Step 7 (Post-release `v1.1.0`): Minimum amount filter strategy (`R9`)
- **Branch**: `feature/min-amount-filter` (from `develop`)
- **Files**: `requirements.md`, `implementation-plan.md`, `expense_tracker/filters.py`, `expense_tracker/cli.py`, `README.md`, `tests/test_service.py`, `tests/test_cli.py`
- **Requirements covered**: `R9`, acceptance scenario `A6`
- **Details**:
  - Add `MinAmountFilter(min_amount: str | Decimal)` in `expense_tracker/filters.py` as a new concrete Strategy extending `ExpenseFilter` (validating via `parse_money` and matching `expense.amount >= self._min_amount`), leaving `MonthFilter`, `CategoryFilter`, `CompositeFilter`, and `ExpenseService` untouched (OCP).
  - Wire optional `--min-amount` in `expense_tracker/cli.py` for `list` and `export-csv`, composed via `CompositeFilter` alongside `--month` and `--category`.
  - Update `README.md` and add unit and CLI tests for `R9` and `A6`.
- **Verification**:
  1. `python -m unittest discover -s tests -v`
  2. `docker build -t expense-tracker:1.1.0 .`
  3. `docker run --rm --entrypoint python expense-tracker:1.1.0 -m unittest discover -s tests -v`
- **Review gate**: Pause and wait for human approval before merging `feature/min-amount-filter` into `develop` with `--no-ff`.

## 5. GitFlow Rules

1. Never commit implementation changes directly to `main`.
2. Create `develop` from `main`.
3. Create each `feature/<name>` branch from `develop`.
4. After passing all tests for a feature branch, report the summary and diff stats and wait for human review before running `git merge --no-ff`.
5. For the first release, create `release/1.0.0` from `develop`, run the full local and Docker checks, merge `release/1.0.0` into `main` with `--no-ff`, create an annotated tag `v1.0.0`, and merge `release/1.0.0` back into `develop` with `--no-ff`.
6. Any later requirement change must start from a new `feature/<name>` branch off `develop` after updating `requirements.md` and `implementation-plan.md`. Use `hotfix/*` only if a real defect is found in a released version on `main`.
