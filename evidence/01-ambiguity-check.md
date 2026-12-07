# Evidence 01: Pre-Implementation Ambiguity Check (Antigravity CLI)

- **Agent**: Antigravity CLI `1.5.25`
- **Model**: `Gemini 4 Neon (High)` (`auto` mode)
- **Environment**: Windows PowerShell 5.1, Python 3.13.7, Docker 29.10.1, Git 2.55.0
- **Base commit**: `8678fa4` (`Add initial requirements and implementation plan`)

## Prompt Sent to Agent

```text
Read requirements.md and implementation-plan.md carefully. Do NOT create or modify any files and do NOT run git commands yet. List any ambiguities, missing edge cases, or contradictions you find between both documents. If everything is clear enough to implement, state that explicitly and confirm the branch and step order you will follow.
```

## Agent Response (Verbatim)

Both `requirements.md` and `implementation-plan.md` are consistent and clear enough to implement as specified. Below are the minor discrepancies and edge cases I spotted, along with how I plan to handle them unless you want different behavior.

**Minor Contradictions / Wording Notes**
- **Amount rounding vs. rejection**: `requirements.md:47` (R1) says amounts are "rounded/represented to 2 decimal places", while Section 5 and A3 explicitly reject inputs with more than 2 decimal places (`1.234` -> exit code 1). I will reject >2 decimal places and quantize valid inputs (`12` -> `12.00`, `12.5` -> `12.50`).
- **Field count note in plan**: `implementation-plan.md:76` mentions "four required fields" for `Expense` and `Budget` in the Builder rationale; `Expense` actually has 5 (`id`, `date`, `category`, `amount`, `description`) and `Budget` has 3 (`month`, `category`, `limit`). Purely a doc typo, no impact on design.

**Ambiguities & Edge Cases**
- **`--limit` vs. `--amount` error wording**: `parse_money` is shared between `add` and `budget`. A3 expects `Error: Amount must be greater than 0.` and `Error: Amount must have at most 2 decimal places.`. I will parameterize the field label (`field_name: str = "Amount"`) so `budget` can report `Limit ...`.
- **Trailing zeros beyond 2 decimal places (`12.500`) and scientific notation (`1e2`)**: Checking `Decimal` exponent directly (`exponent < -2`) rejects `12.500`; I will also reject non-standard formats or scientific notation.
- **CSV edge cases**:
  - Header-only CSV (0 data rows): treated as valid (`Imported 0 expense(s) from <csv_path>`), without modifying storage.
  - Empty lines in CSV: `csv.reader` yields `[]` (0 columns), failing the 4-column check with its line number.
  - `export-csv` with 0 matches: writes the header-only CSV (`date,category,amount,description`), prints `Exported 0 expense(s) to <csv_path>`, and does not create the storage file if missing.
- **Filter validation on `list`, `summary`, `export-csv`**: Optional `--month` and `--category` flags will be validated with `parse_month` / `parse_category` so invalid values exit with code 1.
- **Shared `--storage` parent parser**: In `argparse`, a shared parent parser with `default=None` overwrites a pre-subcommand `--storage` when the subparser runs. I will use `default=argparse.SUPPRESS` on the parent parser so `--storage` works in both positions. If `EXPENSE_TRACKER_STORAGE` is empty/whitespace, fall back to `data/store.json`.
- **Corrupted JSON on `save_expenses` / `save_budgets`**: `JsonStorageRepository.save_*` reads the existing file first to preserve the other collection; if malformed, raises `ValidationError` instead of silently overwriting it.
- **Control characters**: Rejecting `ord(c) < 32 or ord(c) == 127` covers `\n`, `\r`, `\t`, and ASCII control characters for `category` and `description`.

**Readiness & Confirmed Plan**
Confirmed GitFlow sequence: `develop` from `main` -> `feature/domain-and-storage` (Steps 1-2) -> `feature/service-csv-and-cli` (Steps 3-5) -> `feature/docker-and-docs` (Step 6) -> `release/1.0.0` -> `main` + tag `v1.0.0` + back-merge into `develop`.

## Human Approval Decision
All proposed edge-case resolutions were explicitly confirmed in the next prompt before implementation started.
