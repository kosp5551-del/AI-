"""Load and check the data used by the analysis scripts.

This file uses only the Python standard library. Error messages give file names,
message IDs, and counts. They never show message text or label values, so they
cannot reveal one annotator's labels to another.
"""

import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ("dev", "final")
ANNOTATORS = ("A", "B", "C")
GOLD_LABELS = ("scam", "legit")
CORPUS_COLUMNS = ["id", "text", "source", "gold_label", "subtype"]

# These patterns cannot find names, street addresses, or every type of number.
PERSONAL_DATA = {
    "email address": re.compile(r"[\w.+-]+@[\w-]+\.\w"),
    "phone-like number": re.compile(r"(?<![\w.])\+?\(?\d(?:[\s().-]*\d){8,}(?!\w)"),
    "web address": re.compile(
        r"https?://|\bwww\.|\b[\w-]+\."
        r"(?:com|net|org|info|co|uk|us|gov|ly|me|io|top|xyz|site|online|app)\b",
        re.IGNORECASE,
    ),
}


class DataError(Exception):
    """A problem that the team can fix, with a readable message."""


# --- Paths -------------------------------------------------------------------


def check_version(version):
    if not re.fullmatch(r"v[1-9][0-9]*", version):
        raise DataError(f'"{version}" is not a valid version. Use a name like v1.')
    return version


def corpus_path(root, dataset):
    return root / "data" / ("corpus.csv" if dataset == "dev" else "final_corpus.csv")


def labels_path(root, dataset, annotator):
    prefix = "" if dataset == "dev" else "final_"
    return root / "data" / "labels" / f"{prefix}annotator_{annotator}.csv"


def output_path(root, kind, version, dataset, extension="json"):
    suffix = "" if dataset == "dev" else "_final"
    return root / "outputs" / f"{kind}_{version}{suffix}.{extension}"


# --- Files -------------------------------------------------------------------


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise DataError(f"{path.name} was not found.") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise DataError(f"{path.name} is not a valid JSON file.") from None


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as file:
        file.write(text)


def write_json(path, value):
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def read_csv(path, columns):
    """Return one dictionary per record. Excel's UTF-8 files are accepted."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as file:
            rows = [row for row in csv.reader(file, strict=True) if any(row)]
    except FileNotFoundError:
        raise DataError(f"{path.name} was not found.") from None
    except UnicodeDecodeError:
        raise DataError(
            f'{path.name} is not saved as UTF-8. In Excel, choose "CSV UTF-8".'
        ) from None
    except csv.Error:
        raise DataError(
            f"{path.name} is not a valid CSV file. Check its quotation marks."
        ) from None

    if not rows or rows[0] != columns:
        raise DataError(f"{path.name} must have these columns: {', '.join(columns)}.")
    for number, row in enumerate(rows[1:], start=1):
        if len(row) != len(columns):
            raise DataError(f"{path.name}: record {number} must have {len(columns)} columns.")
    return [dict(zip(columns, row)) for row in rows[1:]]


# --- Fingerprints: detect changes after results were saved -------------------


def digest(value):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def digest_files(paths):
    """Hash files in order. Windows and Mac line endings give the same result."""
    result = hashlib.sha256()
    for path in paths:
        try:
            content = path.read_bytes().replace(b"\r\n", b"\n")
        except FileNotFoundError:
            raise DataError(f"{path.name} was not found.") from None
        result.update(hashlib.sha256(content).digest())
    return result.hexdigest()


def messages_digest(messages):
    return digest({row["id"]: row["text"] for row in messages})


def input_hashes(root, ruleset, messages):
    return {
        "rules_sha256": digest(ruleset),
        "engine_sha256": digest_files(
            [root / "web" / "engine.js", root / "web" / "vendor" / "compromise.js"]
        ),
        "messages_sha256": messages_digest(messages),
    }


# --- Prompts, rules, corpus, and labels --------------------------------------


def load_prompt(root, version):
    check_version(version)
    path = root / "prompts" / f"{version}.md"
    try:
        prompt = path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        raise DataError(f"prompts/{path.name} was not found.") from None
    except UnicodeDecodeError:
        raise DataError(f"prompts/{path.name} is not saved as UTF-8.") from None
    if not prompt:
        raise DataError(f"prompts/{path.name} is empty.")
    return prompt


def load_ruleset(root, version):
    check_version(version)
    ruleset = read_json(root / "rules" / f"rules_{version}.json")
    if not isinstance(ruleset, dict) or ruleset.get("version") != version:
        raise DataError(f'rules_{version}.json must have "version": "{version}".')
    if not isinstance(ruleset.get("labels"), dict) or not ruleset["labels"]:
        raise DataError(f"rules_{version}.json has no labels.")
    return ruleset


def label_names(root):
    """Return the labels used by the website's rule version, in order."""
    version = read_json(root / "web" / "config.json")["rules_version"]
    return list(load_ruleset(root, version)["labels"])


def _is_placeholder(row):
    return row["id"].startswith("PLACEHOLDER") or row["text"].startswith("PLACEHOLDER")


def _same_text_key(text):
    return " ".join(text.split()).casefold()


def read_messages(path):
    """Read and check a corpus file. Placeholder rows are skipped."""
    messages = []
    ids = set()
    texts = {}
    for number, row in enumerate(read_csv(path, CORPUS_COLUMNS), start=1):
        if _is_placeholder(row):
            continue
        # Git can change line endings, so use one kind for matching and hashes.
        row["text"] = row["text"].replace("\r\n", "\n")
        for column in CORPUS_COLUMNS:
            if not row[column].strip():
                raise DataError(f'{path.name}: record {number} has no "{column}".')
        message_id = row["id"]
        if message_id != message_id.strip():
            raise DataError(f"{path.name}: record {number} has a space around its id.")
        if message_id in ids:
            raise DataError(f"{path.name}: the id {message_id} is used more than once.")
        if row["gold_label"] not in GOLD_LABELS:
            raise DataError(f"{path.name}: gold_label for {message_id} must be scam or legit.")
        key = _same_text_key(row["text"])
        if key in texts:
            raise DataError(f"{path.name}: {texts[key]} and {message_id} have the same text.")
        ids.add(message_id)
        texts[key] = message_id
        messages.append(row)
    return messages


def check_no_overlap(root, messages):
    """Stop if final messages are also in the development set used to improve rules."""
    dev = read_messages(corpus_path(root, "dev"))
    dev_ids = {row["id"] for row in dev}
    dev_texts = {_same_text_key(row["text"]) for row in dev}
    shared = [
        row["id"]
        for row in messages
        if row["id"] in dev_ids or _same_text_key(row["text"]) in dev_texts
    ]
    if shared:
        raise DataError(
            "These final messages share an id or text with the development set: "
            + ", ".join(shared)
        )


def load_corpus(root, dataset):
    """Return the real messages in one dataset. Placeholder rows are skipped."""
    path = corpus_path(root, dataset)
    messages = read_messages(path)
    if not messages:
        raise DataError(f"{path.name} has no real messages yet.")
    if dataset == "final":
        check_no_overlap(root, messages)
    return messages


def check_personal_data(messages):
    problems = []
    for row in messages:
        found = [name for name, pattern in PERSONAL_DATA.items() if pattern.search(row["text"])]
        if found:
            problems.append(f"{row['id']}: {', '.join(found)}")
    if problems:
        raise DataError(
            "These messages may have personal data or a real link. Hide it, such as by "
            "using [link]. If every match is harmless, check each message yourself and "
            "add --checked-by-hand.\n- " + "\n- ".join(problems)
        )


def load_labels(root, dataset, messages, labels):
    """Return {annotator: {id: {label: 0 or 1}}}, or stop if labeling is incomplete."""
    expected = {row["id"] for row in messages}
    result = {}
    problems = []
    for annotator in ANNOTATORS:
        path = labels_path(root, dataset, annotator)
        rows = read_csv(path, ["id", *labels])
        ids = [row["id"] for row in rows]
        if len(set(ids)) != len(ids):
            problems.append(f"{path.name}: some ids are used more than once")
        if missing := len(expected - set(ids)):
            problems.append(f"{path.name}: {missing} message(s) have no labels")
        if unknown := len(set(ids) - expected):
            problems.append(f"{path.name}: {unknown} id(s) are not in the corpus")
        invalid = sum(
            any(row[label].strip() not in ("0", "1") for label in labels) for row in rows
        )
        if invalid:
            problems.append(f"{path.name}: {invalid} row(s) have a value other than 0 or 1")
        else:
            result[annotator] = {
                row["id"]: {label: int(row[label]) for label in labels} for row in rows
            }
    if problems:
        raise DataError(
            "Labeling is not complete. All three annotators must finish before rules, "
            "LLM results, or agreement can be checked.\n- " + "\n- ".join(problems)
        )
    return result
