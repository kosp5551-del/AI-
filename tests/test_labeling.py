"""Tests for blind labeling sheets.

They use short neutral phrases in temporary folders. They never read the team's
corpus or labels.
"""

import ast
import csv
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "analysis"))
sys.path.insert(0, str(PROJECT / "tests"))

import test_analysis  # noqa: E402
from common import CORPUS_COLUMNS, load_corpus, load_labels  # noqa: E402
from evaluate import evaluate  # noqa: E402
from labeling import check, combine, make, temporary_ids  # noqa: E402
from run_rules import run_rules  # noqa: E402

PLACEHOLDER = ["PLACEHOLDER_1", "PLACEHOLDER - replace", "P", "P", "P"]


class OfflineTest(unittest.TestCase):
    def test_script_imports_only_offline_modules(self):
        source = (PROJECT / "analysis" / "labeling.py").read_text(encoding="utf-8")
        imported = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                imported |= {name.name for name in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module)
        self.assertEqual(
            imported, {"argparse", "csv", "hashlib", "re", "sys", "pathlib", "common"}
        )


class LabelingCase(test_analysis.ProjectCase):
    # The corpus IDs and order both give away the answer. The sheets must hide them.
    ROWS = [
        [f"{'SCAM' if n <= 6 else 'LEGIT'}{n:03d}", f"neutral phrase {n:02d}", "SOURCE_X"]
        + ["scam" if n <= 6 else "legit", "SUB_X"]
        for n in range(1, 13)
    ]

    def setUp(self):
        super().setUp()
        self.save_corpus([PLACEHOLDER])
        self.save_all_labels([])
        self.save_codebook("Confirmed codebook")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.save_outside(self.ROWS)

    def save_codebook(self, text):
        path = self.root / "docs" / "codebook.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def save_outside(self, rows):
        with (self.folder / "corpus.csv").open("w", encoding="utf-8", newline="") as file:
            csv.writer(file).writerows([CORPUS_COLUMNS, *rows])

    def make(self, **options):
        return make(self.root, self.folder, **options)

    def combine(self, **options):
        return combine(self.root, self.folder, **options)

    def sheet(self, annotator):
        return self.folder / f"labeling_{annotator}.csv"

    def read_sheet(self, annotator):
        with self.sheet(annotator).open(encoding="utf-8-sig", newline="") as file:
            return list(csv.DictReader(file))

    def write_sheet(self, annotator, rows, encoding="utf-8-sig"):
        with self.sheet(annotator).open("w", encoding=encoding, newline="") as file:
            writer = csv.DictWriter(file, ["id", "text", *self.labels])
            writer.writeheader()
            writer.writerows(rows)

    def answer(self, annotator, message_id, label):
        """Give each person and message a different pattern, so mix-ups are found."""
        number = int(message_id[-3:]) + 13 * "ABC".index(annotator)
        return (number >> self.labels.index(label)) & 1

    def fill(self, annotator, rows=None):
        messages = [dict(zip(CORPUS_COLUMNS, row)) for row in rows or self.ROWS]
        items = temporary_ids(annotator, messages)
        sheet = self.read_sheet(annotator)
        for row in sheet:
            message_id = items[row["id"]]["id"]
            for label in self.labels:
                row[label] = self.answer(annotator, message_id, label)
        # People may sort their sheet, so the row order must not matter.
        self.write_sheet(annotator, sorted(sheet, key=lambda row: row["text"]))

    def fill_all(self, rows=None):
        for annotator in "ABC":
            self.fill(annotator, rows)

    def repository_data(self):
        return {
            path.relative_to(self.root).as_posix(): path.read_bytes()
            for path in (self.root / "data").rglob("*.csv")
        }


class MakeTest(LabelingCase):
    def test_sheets_hide_everything_that_could_give_away_the_answer(self):
        before = self.repository_data()
        self.assertIn("12 message(s)", self.make())
        for annotator in "ABC":
            rows = self.read_sheet(annotator)
            self.assertEqual(list(rows[0]), ["id", "text", *self.labels])
            self.assertEqual(
                sorted(row["text"] for row in rows), sorted(row[1] for row in self.ROWS)
            )
            for row in rows:
                self.assertRegex(row["id"], rf"^{annotator}-[0-9a-f]{{12}}$")
                self.assertEqual({row[label] for label in self.labels}, {""})
            content = self.sheet(annotator).read_text(encoding="utf-8-sig").lower()
            for hidden in ("scam", "legit", "source", "sub_x", "gold", "subtype"):
                self.assertNotIn(hidden, content)
        self.assertEqual(self.repository_data(), before)

    def test_each_person_has_a_different_order_that_ignores_the_answers(self):
        self.make()
        orders = {a: [row["text"] for row in self.read_sheet(a)] for a in "ABC"}
        corpus_order = [row[1] for row in self.ROWS]
        self.assertEqual(len({tuple(order) for order in orders.values()}), 3)
        self.assertNotIn(corpus_order, orders.values())

        # Other answers, sources, subtypes, and corpus order give the same sheets.
        before = {a: self.sheet(a).read_bytes() for a in "ABC"}
        for annotator in "ABC":
            self.sheet(annotator).unlink()
        swap = {"scam": "legit", "legit": "scam"}
        self.save_outside([[r[0], r[1], "OTHER", swap[r[3]], "OTHER"] for r in self.ROWS[::-1]])
        self.make()
        self.assertEqual({a: self.sheet(a).read_bytes() for a in "ABC"}, before)

    def test_sheets_open_safely_in_excel(self):
        texts = ["=1+1", " +phrase", "-phrase", "@phrase", "café, 한글\nline"]
        rows = [[f"M{n:03d}", text, "s", "legit", "t"] for n, text in enumerate(texts)]
        self.save_outside(rows)
        self.make()
        self.assertTrue(self.sheet("A").read_bytes().startswith(b"\xef\xbb\xbf"))
        shown = {row["text"] for row in self.read_sheet("A")}
        self.assertEqual(
            shown, {"'=1+1", "' +phrase", "'-phrase", "'@phrase", "café, 한글\nline"}
        )
        # The added mark is only in the sheet. The corpus keeps the original text.
        self.fill_all(rows)
        self.combine()
        self.assertEqual([row["text"] for row in load_corpus(self.root, "dev")], texts)

    def test_sheets_are_not_made_until_everything_is_ready(self):
        inside = self.root / "data"
        self.assert_error("outside this repository", make, self.root, inside)
        self.assert_error("outside this repository", make, self.root, self.root)
        self.assert_error("folder was not found", make, self.root, self.folder / "none")
        self.save_codebook("- Confirmed by A: TODO (date)")
        self.assert_error("still has a TODO", self.make)
        (self.root / "docs" / "codebook.md").unlink()
        self.assert_error("codebook.md is missing", self.make)
        self.save_codebook("Confirmed codebook")
        self.save_outside([PLACEHOLDER])
        self.assert_error("no real messages yet", self.make)
        # This is a reserved example address.
        self.save_outside([["M001", "see https://example.com/a", "s", "legit", "t"]])
        message = self.assert_error("M001: web address", self.make)
        self.assertNotIn("example.com", message)
        self.assertEqual([path.name for path in self.folder.iterdir()], ["corpus.csv"])
        self.assertIn("1 message(s)", self.make(checked_by_hand=True))

    def test_existing_sheets_are_never_replaced(self):
        self.make()
        self.fill("B")
        self.sheet("A").unlink()
        self.sheet("C").unlink()
        before = self.sheet("B").read_bytes()
        self.assert_error("not replaced: labeling_B.csv", self.make)
        self.assertEqual(self.sheet("B").read_bytes(), before)
        self.assertFalse(self.sheet("A").exists())


class CheckTest(LabelingCase):
    def test_problems_are_counted_without_showing_labels_or_text(self):
        self.make()
        self.assert_error(r"12 message\(s\) have an empty label", check, self.root, self.sheet("B"))
        self.fill("B")
        self.assertIn("complete: 12 message(s)", check(self.root, self.sheet("B")))

        rows = self.read_sheet("B")
        rows[0]["fear"] = "maybe"
        rows[1]["fear"] = " "
        self.write_sheet("B", [*rows, rows[2]])
        message = self.assert_error("not finished", check, self.root, self.sheet("B"))
        for problem in ("more than once", "1 message(s) have an empty", "1 message(s) have a value"):
            self.assertIn(problem, message)
        for hidden in ("maybe", "fear", "neutral phrase"):
            self.assertNotIn(hidden, message)

        self.write_sheet("B", [])
        self.assert_error("there are no messages", check, self.root, self.sheet("B"))
        self.write_sheet("B", rows, encoding="utf-16")
        self.assert_error("not saved as UTF-8", check, self.root, self.sheet("B"))


class CombineTest(LabelingCase):
    def test_every_label_goes_to_the_right_message_and_person(self):
        self.make()
        self.fill_all()
        self.assertIn("12 message(s)", self.combine())
        messages = load_corpus(self.root, "dev")
        self.assertEqual([list(row.values()) for row in messages], self.ROWS)
        labels = load_labels(self.root, "dev", messages, self.labels)
        for annotator in "ABC":
            self.assertEqual(list(labels[annotator]), [row[0] for row in self.ROWS])
            for message_id, ratings in labels[annotator].items():
                for label, value in ratings.items():
                    self.assertEqual(value, self.answer(annotator, message_id, label))
            path = self.root / "data" / "labels" / f"annotator_{annotator}.csv"
            self.assertNotIn("neutral phrase", path.read_text(encoding="utf-8"))

        # The combined files work with the rest of the evaluation.
        run_rules(self.root, "v1")
        self.assertEqual(evaluate(self.root, "v1")["messages"], 12)

    def test_one_problem_stops_everything(self):
        before = self.repository_data()
        self.make()
        self.fill("A")
        self.fill("B")
        self.assert_error(r"labeling_C\.csv: 12 message\(s\) have an empty", self.combine)
        self.fill("C")
        good = self.read_sheet("C")

        self.sheet("C").unlink()
        self.assert_error(r"labeling_C\.csv: the file was not found", self.combine)
        self.write_sheet("C", good[1:])
        self.assert_error(r"labeling_C\.csv: 1 message\(s\) are missing", self.combine)
        self.write_sheet("C", [{**good[0], "fear": "2"}, *good[1:]])
        self.assert_error(r"labeling_C\.csv: 1 message\(s\) have a value", self.combine)
        self.write_sheet("C", self.read_sheet("B"))
        message = self.assert_error(r"labeling_C\.csv: 12 ID\(s\) do not match", self.combine)
        self.assertIn("Nothing was changed", message)
        self.assertNotIn("neutral phrase", message)
        self.assertNotIn("labeling_A.csv", message)
        self.assertEqual(self.repository_data(), before)

    def test_a_changed_message_is_found_but_answers_can_be_corrected(self):
        before = self.repository_data()
        self.make()
        self.fill_all()
        first = self.ROWS[0]
        self.save_outside([[first[0], "changed phrase", *first[2:]], *self.ROWS[1:]])
        message = self.assert_error("do not match", self.combine)
        for annotator in "ABC":
            self.assertIn(f"labeling_{annotator}.csv: 1 ID(s)", message)
        self.assertEqual(self.repository_data(), before)

        self.save_outside([[*first[:3], "legit", "NEW"], *self.ROWS[1:]])
        self.combine()
        saved = load_corpus(self.root, "dev")[0]
        self.assertEqual((saved["gold_label"], saved["subtype"]), ("legit", "NEW"))

    def test_line_endings_do_not_break_the_match(self):
        rows = [["M001", "line one\r\nline two", "s", "legit", "t"]]
        self.save_outside(rows)
        self.make()
        self.save_outside([["M001", "line one\nline two", "s", "legit", "t"]])
        self.fill_all([["M001", "line one\nline two", "s", "legit", "t"]])
        self.combine()
        self.assertEqual(load_corpus(self.root, "dev")[0]["text"], "line one\nline two")

    def test_real_data_in_the_repository_is_never_replaced(self):
        self.make()
        self.fill_all()
        self.save_labels("B", [["M900", *[0] * len(self.labels)]])
        before = self.repository_data()
        self.assert_error(r"nothing was changed: annotator_B\.csv", self.combine)
        self.assertEqual(self.repository_data(), before)

        self.save_labels("B", [])
        self.combine()
        before = self.repository_data()
        self.assert_error(r"corpus\.csv, annotator_A\.csv", self.combine)
        self.assertEqual(self.repository_data(), before)
        self.assert_error("outside this repository", combine, self.root, self.root / "data")


class FinalSetTest(LabelingCase):
    FINAL = [
        [f"F{n:03d}", f"another neutral phrase {n}", "SOURCE_X", "legit", "SUB_X"]
        for n in range(1, 4)
    ]

    def setUp(self):
        super().setUp()
        self.save_outside(self.FINAL)

    def test_final_sheets_need_confirmation_and_the_development_set(self):
        self.assert_error("--frozen", self.make, dataset="final")
        self.assert_error(
            "does not have the development set", self.make, dataset="final", frozen=True
        )
        self.save_corpus([["D001", self.FINAL[0][1].upper(), "s", "legit", "t"]])
        self.assert_error("development set: F001", self.make, dataset="final", frozen=True)
        self.assertEqual([path.name for path in self.folder.iterdir()], ["corpus.csv"])

    def test_final_files_are_separate_from_development_files(self):
        self.save_corpus([["D001", "development phrase", "s", "legit", "t"]])
        self.save_all_labels(["D001"])
        before = self.repository_data()
        self.make(dataset="final", frozen=True)
        self.fill_all(self.FINAL)
        self.assertIn("3 message(s)", self.combine(dataset="final"))
        messages = load_corpus(self.root, "final")
        self.assertEqual([row["id"] for row in messages], ["F001", "F002", "F003"])
        labels = load_labels(self.root, "final", messages, self.labels)
        self.assertEqual(labels["C"]["F003"]["directive"], self.answer("C", "F003", "directive"))
        after = self.repository_data()
        self.assertEqual({name: after[name] for name in before}, before)
        self.assert_error("nothing was changed", self.combine, dataset="final")


if __name__ == "__main__":
    unittest.main()
