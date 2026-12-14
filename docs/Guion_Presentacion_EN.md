# Definitive Presentation Script (English — max 7 min, target: 5 min 55 s)

Authors: **Guillermo Bastos, Pablo Casado, and Lucas Stresen-Reuter**  
Aligned with Professor José Juan's exact structure:
1. Very brief look at the app (Slides 1–2, ~50 s)
2. Action plan, patterns, agent workflow & where we intervened (Slides 3–4, ~1 min 50 s)
3. Brief GitFlow & Docker verification (Slides 5–6, ~1 min 10 s)
4. Development problems / agent failures & conclusions (Slides 7–9, ~2 min 05 s)

---

## SPEAKER 1 — Slides 1, 2, and 3 (~1 min 55 s)

### Slide 1 — Cover (15 s)
> "Good morning. We are Guillermo, Pablo, and Lucas. For Agents Practice we chose the **Expense Tracker**, implemented in Python 3.13 with the standard library only, packaged in Docker, and built 100% through **Antigravity CLI** using **Gemini 4 Neon High** — with zero manual code edits by us."

### Slide 2 — Application Overview (35 s) *(keep it brief — professor asked for just a quick look)*
> "Very briefly, what the built application does: it's a CLI (`python -m expense_tracker`) with six commands to add expenses, set monthly category budgets, list with filters, check monthly summaries, and export or import CSV files atomically.  
> We chose Expense Tracker specifically because it requires local JSON persistence — letting us test Docker volumes — and strict `Decimal` math instead of `float`. On the right is the real output of scenario A1, showing unused budgets (`books`), negative overspending (`food: -15.50`), and unbudgeted categories (`transport: N/A`)."

### Slide 3 — Action Plan: Architecture, SOLID, and 3.3 Patterns (1 min 05 s) *(point at the diagram)*
> *(Pointing top-to-bottom at the diagram)* "Our core strategy was writing a tight blueprint upfront in `implementation-plan.md` before running the agent. We split the code into six single-purpose modules (**SRP**): `cli.py` only parses flags and formats text; it delegates to `ExpenseService` in `service.py`, which coordinates business rules across `filters.py`, `storage.py`, and `csv_io.py`, all backed by immutable `frozen` dataclasses and validators in `models.py` so invalid states are impossible.  
> For **DIP, LSP, and ISP**, `ExpenseService` receives a narrow four-method `StorageRepository` interface in its constructor — JSON on disk in production, and in-memory for fast isolated tests.  
> From Unit 3.3, we required two proportional patterns: **Strategy** (`ExpenseFilter` with `Month`, `Category`, and later `MinAmount`) and **Composite** (`CompositeFilter` combining rules with logical AND so the service always takes one object). Equally important, we explicitly forbade **Singleton** (breaks DIP), **Factory** (only CSV exists), and **Builder** (simple records) to prevent agent over-engineering (**KISS**)."

---

## SPEAKER 2 — Slides 4, 5, and 6 (~1 min 55 s)

### Slide 4 — Agent Workflow and Human Interventions (45 s)
> "We started with a human commit on `main` (`8678fa4`) containing only `requirements.md` and `implementation-plan.md`.  
> Our first intervention was asking `agy` to audit both files for ambiguities without touching code (`evidence/01`). Here the agent actually helped us: it caught our own wording clash in R1 between rounding amounts and rejecting over two decimals, spotted the `argparse` parent-parser bug on `--storage` and proposed `argparse.SUPPRESS`, and separated `Limit` versus `Amount` error messages.  
> During coding, `agy` ran in `auto` mode one branch at a time, with mandatory review gates: it had to stop before every merge so we could inspect `git diff` and test results."

### Slide 5 — Actual GitFlow History (`v1.0.0` vs. `v1.1.0`) (35 s) *(brief, point at the graph)*
> *(Pointing at the 4 lanes)* "The agent followed GitFlow cleanly: zero direct code commits to `main`, and `--no-ff` on every merge.  
> Comparing both releases: `release/1.0.0` needed no extra commit so its back-merge to `develop` was a no-op, whereas `release/1.1.0` bumped the version in `1e617c6`, producing the real back-merge `159d6aa`. We used no `hotfix/*` branch because `v1.0.0` had no blocking released defect — our post-release change `R9` (`--min-amount`) was a new feature, and it proved **OCP** in practice: 16 new lines in `filters.py` and **zero lines touched in `service.py`**."

### Slide 6 — Independent Verification and Docker Volume Persistence (35 s)
> "All 58 agent-generated tests pass locally (0.89 s) and inside Docker (0.97 s).  
> Because agent tests alone don't establish correctness, we ran our own checks in PowerShell (`evidence/04`) and tested container replacement (`evidence/05`): we mounted a named Docker volume `expense-data` at `/data`, wrote expenses and budgets in `tracker-v1`, `v2`, and `v3`, deleted each container with `docker rm`, and verified that fresh containers `tracker-v4` and `v5` read the persisted 37.00 summary intact."

---

## SPEAKER 3 — Slides 7, 8, and 9 (~2 min 05 s)

### Slide 7 — Development Problem 1: Misplaced Responsibility (`2006ebe`) (50 s) *(key intervention)*
> "Here is where we had to intervene during development. Our plan explicitly required `ExpenseService.list_expenses` to return `(expenses, total)` so math stays in the service layer.  
> Because we bundled Steps 3, 4, and 5 into a single prompt, the agent drifted: it returned only `list[Expense]` from `service.py` and summed the total inside `cli.py`, violating SRP. Yet all 56 unit tests passed, because the agent wrote tests matching its own shortcut.  
> We caught this by reading the diff at the pre-merge gate, rejected the merge, and instructed `agy` to fix it — producing commit `2006ebe` with zero manual code edits."

### Slide 8 — Development Problem 2 and System Limits (40 s)
> "Our second finding only appeared during independent testing on Windows PowerShell 5.1 (`evidence/04`): `Set-Content -Encoding UTF8` — like Excel — writes a leading UTF-8 BOM (`U+FEFF`). Because `csv_io.py` opens files with `utf-8` instead of `utf-8-sig`, valid BOM files fail on Line 1, even though all 58 Python-generated tests passed. Following the rubric, we left it unpatched as a documented limitation rather than inventing a fake release.  
> We also noted three minor limits: unstripped `--file` text in `stdout`, a fixed `.store.json.tmp` file without locking (unsafe for concurrent containers), and duplicate money validation when loading JSON."

### Slide 9 — Conclusions and What We Would Change (35 s)
> "In conclusion, four concrete improvements for next time: specify `utf-8-sig` in `requirements.md` for Windows and Excel CSVs; keep agent turns to one step per turn to prevent signature drift; explicitly require deleting merged local branches in GitFlow; and use SQLite or file locking if multi-container concurrency is needed.  
> Overall, upfront design and review gates prevented major architecture decay, **but human diff inspection and independent environment testing are irreplaceable** because an agent's own tests share its blind spots. Thank you."
