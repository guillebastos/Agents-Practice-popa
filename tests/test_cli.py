"""CLI and end-to-end acceptance tests (R1-R8, A1-A4)."""

from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from expense_tracker.cli import (
    DEFAULT_STORAGE_PATH,
    STORAGE_ENV_VAR,
    main,
    resolve_storage_path,
)
from expense_tracker.models import ValidationError


def run_cli(argv: list[str]) -> tuple[int, str, str]:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
        code = main(argv)
    return code, stdout_buf.getvalue(), stderr_buf.getvalue()


class TestStoragePathResolution(unittest.TestCase):
    def test_precedence_cli_over_env_over_default(self) -> None:
        with mock.patch.dict(os.environ, {STORAGE_ENV_VAR: "/env/store.json"}, clear=False):
            self.assertEqual(resolve_storage_path("cli.json"), Path("cli.json"))
            self.assertEqual(resolve_storage_path(None), Path("/env/store.json"))

        with mock.patch.dict(os.environ, {STORAGE_ENV_VAR: "   "}, clear=False):
            self.assertEqual(resolve_storage_path(None), DEFAULT_STORAGE_PATH)

        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(resolve_storage_path(None), DEFAULT_STORAGE_PATH)

    def test_empty_cli_storage_raises_validation_error(self) -> None:
        with self.assertRaises(ValidationError):
            resolve_storage_path("   ")


class TestAcceptanceScenarios(unittest.TestCase):
    def setUp(self) -> None:
        self._temp_dir = tempfile.TemporaryDirectory()
        self.base_path = Path(self._temp_dir.name)
        self.store_a1 = str(self.base_path / "tmp_a1.json")

    def tearDown(self) -> None:
        self._temp_dir.cleanup()

    def _seed_a1_data(self) -> None:
        commands = [
            (
                [
                    "--storage",
                    self.store_a1,
                    "add",
                    "--date",
                    "2026-03-05",
                    "--category",
                    "Food",
                    "--amount",
                    "120.00",
                    "--description",
                    "Monthly groceries",
                ],
                "Added expense #1: 2026-03-05 | food | 120.00 | Monthly groceries\n",
            ),
            (
                [
                    "--storage",
                    self.store_a1,
                    "add",
                    "--date",
                    "2026-03-12",
                    "--category",
                    "food",
                    "--amount",
                    "45.50",
                    "--description",
                    "Dinner out",
                ],
                "Added expense #2: 2026-03-12 | food | 45.50 | Dinner out\n",
            ),
            (
                [
                    "add",
                    "--date",
                    "2026-03-15",
                    "--category",
                    "Transport",
                    "--amount",
                    "18.00",
                    "--description",
                    "Bus pass",
                    "--storage",
                    self.store_a1,
                ],
                "Added expense #3: 2026-03-15 | transport | 18.00 | Bus pass\n",
            ),
            (
                [
                    "--storage",
                    self.store_a1,
                    "budget",
                    "--month",
                    "2026-03",
                    "--category",
                    "food",
                    "--limit",
                    "150.00",
                ],
                "Set budget for 2026-03 [food]: 150.00\n",
            ),
            (
                [
                    "budget",
                    "--month",
                    "2026-03",
                    "--category",
                    "books",
                    "--limit",
                    "40.00",
                    "--storage",
                    self.store_a1,
                ],
                "Set budget for 2026-03 [books]: 40.00\n",
            ),
        ]
        for argv, expected_out in commands:
            code, out, err = run_cli(argv)
            self.assertEqual(code, 0)
            self.assertEqual(out, expected_out)
            self.assertEqual(err, "")

    def test_a1_record_expenses_budgets_and_monthly_summary(self) -> None:
        self._seed_a1_data()

        code, out, err = run_cli(
            ["--storage", self.store_a1, "summary", "--month", "2026-03"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(
            out,
            "Month: 2026-03\n"
            "Category | Spent | Budget | Remaining\n"
            "books | 0.00 | 40.00 | 40.00\n"
            "food | 165.50 | 150.00 | -15.50\n"
            "transport | 18.00 | N/A | N/A\n"
            "Total spent: 183.50\n",
        )

    def test_a2_filter_expense_list_by_month_and_category(self) -> None:
        self._seed_a1_data()

        code, out, err = run_cli(
            [
                "--storage",
                self.store_a1,
                "list",
                "--month",
                "2026-03",
                "--category",
                "FOOD",
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(
            out,
            "ID | Date | Category | Amount | Description\n"
            "1 | 2026-03-05 | food | 120.00 | Monthly groceries\n"
            "2 | 2026-03-12 | food | 45.50 | Dinner out\n"
            "Total: 165.50\n",
        )

    def test_a3_reject_invalid_inputs_without_corrupting_store(self) -> None:
        self._seed_a1_data()

        cases = [
            (
                [
                    "--storage",
                    self.store_a1,
                    "add",
                    "--date",
                    "2026-02-30",
                    "--category",
                    "food",
                    "--amount",
                    "10",
                    "--description",
                    "Bad date",
                ],
                "Error: Invalid date '2026-02-30'. Expected YYYY-MM-DD.\n",
            ),
            (
                [
                    "--storage",
                    self.store_a1,
                    "add",
                    "--date",
                    "2026-03-20",
                    "--category",
                    "food",
                    "--amount",
                    "-5",
                    "--description",
                    "Negative",
                ],
                "Error: Amount must be greater than 0.\n",
            ),
            (
                [
                    "--storage",
                    self.store_a1,
                    "add",
                    "--date",
                    "2026-03-20",
                    "--category",
                    "food",
                    "--amount",
                    "1.234",
                    "--description",
                    "Too precise",
                ],
                "Error: Amount must have at most 2 decimal places.\n",
            ),
        ]
        for argv, expected_err in cases:
            code, out, err = run_cli(argv)
            self.assertEqual(code, 1)
            self.assertEqual(out, "")
            self.assertEqual(err, expected_err)

        code, out, err = run_cli(["list", "--storage", self.store_a1])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("1 | 2026-03-05 | food | 120.00 | Monthly groceries", out)
        self.assertIn("2 | 2026-03-12 | food | 45.50 | Dinner out", out)
        self.assertIn("3 | 2026-03-15 | transport | 18.00 | Bus pass", out)
        self.assertNotIn("4 |", out)

    def test_a4_export_import_and_atomic_rejection(self) -> None:
        self._seed_a1_data()
        out_csv = str(self.base_path / "out.csv")
        store_a4 = str(self.base_path / "tmp_a4.json")

        code, out, err = run_cli(
            [
                "--storage",
                self.store_a1,
                "export-csv",
                "--file",
                out_csv,
                "--month",
                "2026-03",
                "--category",
                "food",
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, f"Exported 2 expense(s) to {out_csv}\n")

        code, out, err = run_cli(
            ["--storage", store_a4, "import-csv", "--file", out_csv]
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, f"Imported 2 expense(s) from {out_csv}\n")

        bad_csv = self.base_path / "bad.csv"
        bad_csv.write_text(
            "date,category,amount,description\n"
            "2026-03-01,food,12.50,Lunch\n"
            "2026-03-02,food,-3.00,Invalid row\n",
            encoding="utf-8",
        )

        code, out, err = run_cli(
            ["--storage", store_a4, "import-csv", "--file", str(bad_csv)]
        )
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: Line 3: Amount must be greater than 0.\n")

        code, out, err = run_cli(["list", "--storage", store_a4])
        self.assertEqual(code, 0)
        self.assertEqual(
            out,
            "ID | Date | Category | Amount | Description\n"
            "1 | 2026-03-05 | food | 120.00 | Monthly groceries\n"
            "2 | 2026-03-12 | food | 45.50 | Dinner out\n"
            "Total: 165.50\n",
        )

    def test_a6_min_amount_filter_on_list_and_export_csv(self) -> None:
        self._seed_a1_data()

        code, out, err = run_cli(
            [
                "--storage",
                self.store_a1,
                "list",
                "--month",
                "2026-03",
                "--min-amount",
                "45.50",
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(
            out,
            "ID | Date | Category | Amount | Description\n"
            "1 | 2026-03-05 | food | 120.00 | Monthly groceries\n"
            "2 | 2026-03-12 | food | 45.50 | Dinner out\n"
            "Total: 165.50\n",
        )

        code, out, err = run_cli(
            [
                "--storage",
                self.store_a1,
                "list",
                "--month",
                "2026-03",
                "--category",
                "food",
                "--min-amount",
                "100",
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(
            out,
            "ID | Date | Category | Amount | Description\n"
            "1 | 2026-03-05 | food | 120.00 | Monthly groceries\n"
            "Total: 120.00\n",
        )

        high_csv = self.base_path / "high.csv"
        code, out, err = run_cli(
            [
                "--storage",
                self.store_a1,
                "export-csv",
                "--file",
                str(high_csv),
                "--month",
                "2026-03",
                "--min-amount",
                "45.50",
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, f"Exported 2 expense(s) to {high_csv}\n")
        self.assertEqual(
            high_csv.read_text(encoding="utf-8"),
            "date,category,amount,description\n"
            "2026-03-05,food,120.00,Monthly groceries\n"
            "2026-03-12,food,45.50,Dinner out\n",
        )

        for invalid_argv, expected_err in (
            (
                ["--storage", self.store_a1, "list", "--min-amount", "0"],
                "Error: Amount must be greater than 0.\n",
            ),
            (
                [
                    "--storage",
                    self.store_a1,
                    "export-csv",
                    "--file",
                    str(self.base_path / "unused.csv"),
                    "--min-amount",
                    "1.234",
                ],
                "Error: Amount must have at most 2 decimal places.\n",
            ),
        ):
            code, out, err = run_cli(invalid_argv)
            self.assertEqual(code, 1)
            self.assertEqual(out, "")
            self.assertEqual(err, expected_err)


class TestCliEdgeCasesAndSubprocess(unittest.TestCase):
    def setUp(self) -> None:
        self._temp_dir = tempfile.TemporaryDirectory()
        self.base_path = Path(self._temp_dir.name)

    def tearDown(self) -> None:
        self._temp_dir.cleanup()

    def test_read_commands_on_missing_store_do_not_create_file(self) -> None:
        missing_store = self.base_path / "missing" / "store.json"

        code, out, err = run_cli(["list", "--storage", str(missing_store)])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, "No expenses found.\nTotal: 0.00\n")
        self.assertFalse(missing_store.exists())

        code, out, err = run_cli(
            ["--storage", str(missing_store), "summary", "--month", "2026-03"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(
            out,
            "Month: 2026-03\n"
            "No records for this period.\n"
            "Total spent: 0.00\n",
        )
        self.assertFalse(missing_store.exists())

    def test_corrupted_store_returns_exit_code_1_without_traceback(self) -> None:
        corrupt_store = self.base_path / "corrupt.json"
        corrupt_store.write_text("{bad json", encoding="utf-8")

        code, out, err = run_cli(["list", "--storage", str(corrupt_store)])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith("Error: "))
        self.assertNotIn("Traceback", err)

    def test_cli_syntax_errors_return_exit_code_2(self) -> None:
        code, out, err = run_cli(["unknown-subcommand"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("usage:", err)

        code, out, err = run_cli(["add", "--date", "2026-03-05"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("usage:", err)

    def test_module_entrypoint_persists_across_subprocesses(self) -> None:
        store_path = str(self.base_path / "subproc_store.json")
        env = dict(os.environ)
        env[STORAGE_ENV_VAR] = store_path

        add_proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "expense_tracker",
                "add",
                "--date",
                "2026-03-10",
                "--category",
                "food",
                "--amount",
                "25.00",
                "--description",
                "Supermarket",
            ],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(add_proc.returncode, 0)
        self.assertEqual(
            add_proc.stdout,
            "Added expense #1: 2026-03-10 | food | 25.00 | Supermarket\n",
        )

        list_proc = subprocess.run(
            [sys.executable, "-m", "expense_tracker", "list"],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(list_proc.returncode, 0)
        self.assertIn("1 | 2026-03-10 | food | 25.00 | Supermarket", list_proc.stdout)
        self.assertIn("Total: 25.00", list_proc.stdout)


if __name__ == "__main__":
    unittest.main()
