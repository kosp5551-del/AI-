"""Make blind labeling sheets, and combine them after everyone has finished.

    python analysis/labeling.py make "FOLDER"
    python analysis/labeling.py check "FOLDER/labeling_B.csv"
    python analysis/labeling.py combine "FOLDER"

FOLDER must be outside this repository. At first, it has only corpus.csv with all
five columns, and only annotator C has it. "make" writes one sheet for each
annotator. The sheets have temporary IDs, message text, and empty label columns.
They do not have corpus IDs, sources, gold labels, or subtypes.

After all three annotators have finished, put corpus.csv and the three finished
sheets in one folder. "combine" checks them and writes the files for evaluation.

Temporary IDs come from the annotator, corpus ID, and message text. This gives each
annotator a different order that does not depend on the gold labels. It also means
that sheets cannot be combined if a message changes after they are made.

Error messages never show message text or label values. This script does not use
the network.
"""

import argparse
import csv
import hashlib
import re
import sys
from pathlib import Path

from common import (
    ANNOTATORS,
    CORPUS_COLUMNS,
    DATASETS,
    ROOT,
    DataError,
    check_no_overlap,
    check_personal_data,
    corpus_path,
    label_names,
    labels_path,
    read_csv,
    read_messages,
)


# --- Shared steps ------------------------------------------------------------


def outside_folder(root, folder):
    folder = Path(folder).resolve()
    if folder.is_relative_to(root.resolve()):
        raise DataError(
            "Use a folder outside this repository, so the gold labels are not uploaded "
            "by mistake."
        )
    if not folder.is_dir():
        raise DataError("The folder was not found.")
    return folder


def load_outside_corpus(root, folder, dataset):
    messages = read_messages(folder / "corpus.csv")
    if not messages:
        raise DataError("corpus.csv has no real messages yet.")
    if dataset == "final":
        if not read_messages(corpus_path(root, "dev")):
            raise DataError(
                "This copy of the repository does not have the development set, so the "
                "two sets cannot be compared. Get the latest main branch first."
            )
        check_no_overlap(root, messages)
    return messages


def sheet_path(folder, annotator):
    return folder / f"labeling_{annotator}.csv"


def temporary_ids(annotator, messages):
    """Return {temporary id: message} in the order used for this annotator."""
    items = {}
    for row in messages:
        key = "\n".join([annotator, row["id"], row["text"]])
        # The letter at the start stops Excel from reading the ID as a number.
        items[f"{annotator}-{hashlib.sha256(key.encode('utf-8')).hexdigest()[:12]}"] = row
    if len(items) != len(messages):
        raise DataError("Two messages have the same temporary ID. Ask A to check the script.")
    return dict(sorted(items.items()))


def excel_safe(text):
    """Stop Excel from running a message as a formula."""
    return f"'{text}" if text.lstrip().startswith(("=", "+", "-", "@")) else text


def write_csv(path, rows, encoding="utf-8"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding=encoding, newline="") as file:
        csv.writer(file, lineterminator="\n").writerows(rows)


def find_problems(rows, labels):
    """Describe problems with counts only, so that no label values are shown."""
    problems = []
    ids = [row["id"] for row in rows]
    if len(set(ids)) != len(ids):
        problems.append("some IDs are used more than once")
    empty = sum(any(not row[label].strip() for label in labels) for row in rows)
    if empty:
        problems.append(f"{empty} message(s) have an empty label")
    invalid = sum(any(row[label].strip() not in ("", "0", "1") for label in labels) for row in rows)
    if invalid:
        problems.append(f"{invalid} message(s) have a value other than 0 or 1")
    return problems


# --- Commands ----------------------------------------------------------------


def make(root, folder, dataset="dev", frozen=False, checked_by_hand=False):
    if dataset == "final" and not frozen:
        raise DataError(
            "Add --frozen only after the team has frozen the rules, and the LLM prompt if "
            "you use one."
        )
    folder = outside_folder(root, folder)
    codebook = root / "docs" / "codebook.md"
    if not codebook.exists() or re.search(r"\bTODO\b", codebook.read_text(encoding="utf-8")):
        raise DataError(
            "docs/codebook.md is missing or still has a TODO. Confirm the codebook, and get "
            "the latest main branch, before labeling starts."
        )
    existing = [a for a in ANNOTATORS if sheet_path(folder, a).exists()]
    if existing:
        names = ", ".join(sheet_path(folder, a).name for a in existing)
        raise DataError(f"These sheets already exist and were not replaced: {names}.")
    messages = load_outside_corpus(root, folder, dataset)
    if not checked_by_hand:
        check_personal_data(messages)

    labels = label_names(root)
    sheets = {}
    for annotator in ANNOTATORS:
        rows = [["id", "text", *labels]]
        for item_id, row in temporary_ids(annotator, messages).items():
            rows.append([item_id, excel_safe(row["text"]), *[""] * len(labels)])
        sheets[annotator] = rows
    for annotator, rows in sheets.items():
        # The byte order mark helps Excel read the file as UTF-8.
        write_csv(sheet_path(folder, annotator), rows, encoding="utf-8-sig")
    return (
        f"Saved 3 labeling sheets with {len(messages)} message(s) each. Give each "
        "annotator only their own sheet. Do not share corpus.csv yet."
    )


def check(root, path):
    labels = label_names(root)
    path = Path(path)
    rows = read_csv(path, ["id", "text", *labels])
    problems = find_problems(rows, labels)
    if not rows:
        problems.append("there are no messages")
    if problems:
        raise DataError(f"{path.name} is not finished.\n- " + "\n- ".join(problems))
    return (
        f"{path.name} is complete: {len(rows)} message(s). Check that C gave you the same "
        "number."
    )


def check_not_replacing(root, dataset):
    """Stop if the repository already has real messages or labels for this dataset."""
    path = corpus_path(root, dataset)
    used = [path.name] if path.exists() and read_messages(path) else []
    for annotator in ANNOTATORS:
        path = labels_path(root, dataset, annotator)
        if path.exists() and len(path.read_text(encoding="utf-8-sig").splitlines()) > 1:
            used.append(path.name)
    if used:
        raise DataError(
            "The repository already has real data in these files, so nothing was changed: "
            + ", ".join(used)
        )


def combine(root, folder, dataset="dev"):
    folder = outside_folder(root, folder)
    check_not_replacing(root, dataset)
    messages = load_outside_corpus(root, folder, dataset)
    labels = label_names(root)

    finished = {}
    problems = []
    for annotator in ANNOTATORS:
        path = sheet_path(folder, annotator)
        if not path.exists():
            problems.append(f"{path.name}: the file was not found")
            continue
        rows = read_csv(path, ["id", "text", *labels])
        sheet_problems = find_problems(rows, labels)
        items = temporary_ids(annotator, messages)
        ids = {row["id"] for row in rows}
        if missing := len(items.keys() - ids):
            sheet_problems.append(f"{missing} message(s) are missing")
        if unknown := len(ids - items.keys()):
            sheet_problems.append(
                f"{unknown} ID(s) do not match. The sheet may be for someone else, or an ID "
                "or message may have changed"
            )
        problems += [f"{path.name}: {problem}" for problem in sheet_problems]
        finished[annotator] = {
            items[row["id"]]["id"]: row for row in rows if row["id"] in items
        }
    if problems:
        raise DataError("Nothing was changed.\n- " + "\n- ".join(problems))

    write_csv(
        corpus_path(root, dataset),
        [CORPUS_COLUMNS, *([row[column] for column in CORPUS_COLUMNS] for row in messages)],
    )
    for annotator, by_id in finished.items():
        rows = [["id", *labels]]
        for message in messages:
            answers = by_id[message["id"]]
            rows.append([message["id"], *(answers[label].strip() for label in labels)])
        write_csv(labels_path(root, dataset, annotator), rows)
    return f"Saved {len(messages)} message(s) and all three sets of labels to data/."


# --- Command line ------------------------------------------------------------


def main(argv=None):
    parser = argparse.ArgumentParser(description="Make and combine blind labeling sheets.")
    commands = parser.add_subparsers(dest="command", required=True)

    make_parser = commands.add_parser("make", help="make the sheets (annotator C)")
    make_parser.add_argument(
        "--frozen",
        action="store_true",
        help="confirm that the rules, and any LLM prompt, are frozen (final set only)",
    )
    make_parser.add_argument(
        "--checked-by-hand",
        action="store_true",
        help="confirm that possible personal data was checked and is harmless",
    )
    combine_parser = commands.add_parser("combine", help="combine the finished sheets")
    for command in (make_parser, combine_parser):
        command.add_argument("folder", help="folder outside this repository")
        command.add_argument("--set", dest="dataset", choices=DATASETS, default="dev")

    check_parser = commands.add_parser("check", help="check your own sheet")
    check_parser.add_argument("file", help="your finished sheet")

    args = parser.parse_args(argv)
    try:
        if args.command == "make":
            message = make(ROOT, args.folder, args.dataset, args.frozen, args.checked_by_hand)
        elif args.command == "check":
            message = check(ROOT, args.file)
        else:
            message = combine(ROOT, args.folder, args.dataset)
    except DataError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(message)
    return 0


if __name__ == "__main__":
    # Names and IDs may use characters that a Windows terminal cannot show.
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    sys.exit(main())
