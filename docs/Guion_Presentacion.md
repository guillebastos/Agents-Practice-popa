# Presentation Script (English — max 7 min, target: ~5 min 45 s)

Authors: **Guillermo Bastos, Pablo Casado, and Lucas Stresen-Reuter**  
Ready to speak word-for-word (~2 min per speaker).

---

## SPEAKER 1 — Slides 1, 2, and 3 (~1 min 50 s)

### Slide 1 — Cover (15 s)
> "Good morning. We are Guillermo, Pablo, and Lucas. For this practice we built an Expense Tracker in Python 3.13 using only the standard library, packaged in Docker, and implemented entirely by Antigravity CLI using Gemini 4 Neon High — with zero manual code edits from us."

### Slide 2 — Application Overview (30 s)
> "Briefly, the app is a command-line tool with six commands to add expenses, set monthly budgets per category, list and filter records, check monthly summaries, and import or export CSV files atomically.  
> We chose Expense Tracker because it needs local JSON persistence — so we could test Docker volumes — and exact `Decimal` math instead of floating-point numbers. On the right you can see a real monthly summary: it handles unused budgets, negative overspending in food, and categories with no budget."

### Slide 3 — Approved Design: Architecture, SOLID, and Patterns (1 min 05 s)
> "Before letting the agent code, we designed the architecture in our implementation plan, splitting responsibilities across six modules for SRP: the CLI only parses commands and formats text, delegating all business logic to the service layer, which uses separate modules for filtering, storage, and CSV handling — all built on immutable dataclasses and validators in `models.py` so invalid states are impossible.  
> For DIP, LSP, and ISP, the service receives a small four-method storage interface in its constructor: JSON on disk for real use, and an in-memory version for fast isolated tests.  
> For patterns, we used Strategy for interchangeable filters and Composite to combine them with logical AND so the service always takes a single filter object. Just as important, we explicitly forbade Singleton, Factory, and Builder to avoid over-engineering."

---

## SPEAKER 2 — Slides 4, 5, and 6 (~1 min 50 s)

### Slide 4 — Agent Workflow and Pre-Coding Check (40 s)
> "We started by committing our requirements and implementation plan on `main` before running the agent.  
> Before any coding, we asked the agent to review both documents for ambiguities without editing anything. That caught real issues upfront: it spotted a contradiction we wrote between rounding amounts and rejecting more than two decimal places, flagged a command-line parsing conflict with the `--storage` flag, and separated validation error messages for budgets versus expenses.  
> During development, the agent worked one feature branch at a time and had to pause before every merge so we could review the diffs and test results."

### Slide 5 — Actual GitFlow History (35 s)
> "The agent followed GitFlow cleanly: zero direct code commits to `main`, and every feature merged into `develop` with `--no-ff` after our review.  
> Comparing both releases: `release/1.0.0` needed no extra commits so its back-merge to `develop` was a no-op, whereas `release/1.1.0` bumped the version and created a real back-merge. We didn't use a `hotfix` branch because there was no released defect before adding our new feature.  
> Adding the minimum-amount filter in `v1.1.0` also proved OCP in practice: 16 new lines in `filters.py` and zero lines changed in `service.py`."

### Slide 6 — Independent Verification and Docker Persistence (35 s)
> "All 58 agent-generated unit tests pass locally and inside the Docker image.  
> Since agent tests alone don't prove correctness, we tested all commands and invalid inputs ourselves in PowerShell and verified container replacement in Docker. We mounted a named volume (`expense-data`) at `/data`, added expenses and a budget across three containers while deleting each one with `docker rm`, and confirmed that a fresh container still read the full 37.00 summary intact."

---

## SPEAKER 3 — Slides 7, 8, and 9 (~2 min 00 s)

### Slide 7 — Main Finding: Misplaced Responsibility (45 s)
> "Our main development finding shows why green tests are not enough. Our plan required the service layer to return both the filtered expenses and their total so calculations stay out of the CLI.  
> Because we asked the agent to build several steps in a single turn, it took a shortcut: it returned only the list from `service.py` and computed the total inside `cli.py`, breaking SRP. All 56 unit tests still passed because the agent wrote tests matching its own shortcut.  
> We caught this while reviewing the diff before merging, stopped the merge, and had the agent move the calculation back into `service.py`, with all 56 tests passing."

### Slide 8 — Second Finding and Remaining System Limits (40 s)
> "Our second finding only showed up during independent testing on Windows: PowerShell and Excel add an invisible UTF-8 BOM marker at the start of CSV files. Because `csv_io.py` opens files with plain `utf-8` instead of `utf-8-sig`, valid files fail on line 1 even though all 58 Python-only unit tests passed. Following the instructions, we documented it honestly instead of inventing an extra release.  
> We also found three minor limits: the CLI prints untrimmed file paths even though it trims them when saving, JSON writes use a fixed temporary file without locking so concurrent containers could collide, and loading JSON validates amounts twice."

### Slide 9 — Conclusions and What We Would Change (35 s)
> "To conclude, four concrete things we would change next time: specify `utf-8-sig` upfront so Windows and Excel CSVs work out of the box; give the agent smaller turns — one step per turn — to prevent silent shortcuts; explicitly require deleting merged local GitFlow branches; and switch to SQLite or file locking if concurrent containers are needed.  
> Overall, clear plans and pre-merge review gates keep a coding agent disciplined, but independent verification and human diff inspection remain essential because an agent's own tests share its blind spots. Thank you."
