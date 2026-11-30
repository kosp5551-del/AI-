"""Run one rule version on a dataset and save the results.

    python analysis/run_rules.py v1
    python analysis/run_rules.py v2 --set final --frozen

This uses the same JavaScript engine as the website. It stops if:
- any of the three annotators has not finished labeling,
- the rule file is still a draft, or
- the rule file has changed since its results were saved.
"""

import argparse
import json
import shutil
import subprocess
import sys

from common import (
    DATASETS,
    ROOT,
    DataError,
    input_hashes,
    load_corpus,
    load_labels,
    load_ruleset,
    output_path,
    read_json,
    write_json,
)


def run_engine(root, version, messages):
    node = shutil.which("node")
    if not node:
        raise DataError("Node.js was not found. Install Node 20 or later.")
    payload = json.dumps([{"id": row["id"], "text": row["text"]} for row in messages])
    process = subprocess.run(
        [node, str(root / "analysis" / "run_engine.js"), version],
        input=payload.encode("utf-8"),
        capture_output=True,
        check=False,
    )
    if process.returncode != 0:
        details = process.stderr.decode("utf-8", errors="replace").strip()
        raise DataError(f"The rule engine stopped:\n{details}")
    results = json.loads(process.stdout.decode("utf-8"))
    if set(results) != {row["id"] for row in messages}:
        raise DataError("The rule engine did not return one result for each message.")
    return results


def check_saved_results(path, version, dataset, inputs, rerun):
    """Return True if the saved results are current. Stop if they must not change."""
    if not path.exists():
        return False
    saved = read_json(path)["inputs"]
    if saved == inputs:
        return True
    if saved["rules_sha256"] != inputs["rules_sha256"]:
        raise DataError(
            f"rules_{version}.json changed after it was evaluated. Restore the evaluated "
            "file, and save your changes as a new version."
        )
    if dataset == "final":
        raise DataError(
            "The final messages or the engine changed after the final run. "
            "Final results cannot be replaced."
        )
    if not rerun:
        raise DataError(
            "The messages or the engine changed after these results were saved. "
            "Add --rerun to replace the development results."
        )
    return False


def run_rules(root, version, dataset="dev", frozen=False, rerun=False):
    if dataset == "final" and not frozen:
        raise DataError(
            "Add --frozen only after the team has frozen the rules and the LLM prompt."
        )
    if dataset == "final" and rerun:
        raise DataError("--rerun cannot be used with the final set.")

    ruleset = load_ruleset(root, version)
    if str(ruleset.get("status", "draft")).strip().lower().startswith("draft"):
        raise DataError(
            f"rules_{version}.json is still a draft. After annotator B approves it, change "
            '"status" to something like "approved by annotator B (YYYY-MM-DD)".'
        )
    messages = load_corpus(root, dataset)
    load_labels(root, dataset, messages, list(ruleset["labels"]))

    path = output_path(root, "rules", version, dataset)
    inputs = input_hashes(root, ruleset, messages)
    if check_saved_results(path, version, dataset, inputs, rerun):
        return f"{path.name} is already up to date."

    results = run_engine(root, version, messages)
    write_json(
        path,
        {
            "rules_version": version,
            "dataset": dataset,
            "inputs": inputs,
            "results": results,
        },
    )
    return f"Saved results for {len(results)} message(s) to outputs/{path.name}."


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run one rule version on a dataset.")
    parser.add_argument("version", help="rule version, such as v1")
    parser.add_argument("--set", dest="dataset", choices=DATASETS, default="dev")
    parser.add_argument(
        "--frozen",
        action="store_true",
        help="confirm that the rules and LLM prompt are frozen (final set only)",
    )
    parser.add_argument(
        "--rerun",
        action="store_true",
        help="replace development results after the messages or engine changed",
    )
    args = parser.parse_args(argv)
    try:
        print(run_rules(ROOT, args.version, args.dataset, args.frozen, args.rerun))
    except DataError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # Message IDs may use characters that a Windows terminal cannot show.
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    sys.exit(main())
