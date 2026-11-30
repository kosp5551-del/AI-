"""Evaluate saved rule results and write the reports.

    python analysis/evaluate.py v1
    python analysis/evaluate.py v2 --compare v1
    python analysis/evaluate.py v2 --compare v1 --llm v1
    python analysis/evaluate.py v2 --set final

Run analysis/run_rules.py first. For rule version vX, this script writes:
- outputs/metrics_vX.json  all metrics, without message text
- outputs/report_vX.md     the same metrics as tables
- outputs/counts_vX.md     totals for calculating the metrics by hand
- outputs/answers_vX.md    the script's values, to compare after that calculation
- outputs/errors_vX.md     each error, with its text and the rules that fired

The counts and answers files never include message text, IDs, subtypes, or results
for single messages. Do not share or push any output until the person checking the
metrics has sent their own values. Files for the final set end in "_final". The final
metrics, report, counts, and answers contain totals only. The final errors file shows
messages, so do not use it to change the rules.
"""

import argparse
import re
import sys

from common import (
    DATASETS,
    GOLD_LABELS,
    ROOT,
    DataError,
    digest,
    input_hashes,
    load_corpus,
    load_labels,
    load_prompt,
    load_ruleset,
    messages_digest,
    output_path,
    read_json,
    write_json,
    write_text,
)
from metrics import (
    LEVEL_TO_PREDICTION,
    PREDICTIONS,
    agreement,
    by_subtype,
    classification,
    compare_predictions,
)

METRIC_NAMES = {
    "accuracy": "Accuracy",
    "precision": "Precision",
    "recall": "Recall",
    "uncertain_rate": "Uncertain rate",
}
DATASET_NAMES = {"dev": "development set", "final": "final set"}
GROUP_NAMES = {"human": "Human-human", "Rules": "Human-rules", "LLM": "Human-LLM"}
LLM_DETAILS = ("model", "date", "method", "format_retries")


# --- Load saved results ------------------------------------------------------


def load_results(root, version, dataset, messages, check_engine=False):
    """Return (saved file, rules). Stop if the rules or messages have changed.

    check_engine also stops if the engine has changed. It is off for the earlier
    version in a comparison and for final results, which are kept as they were.
    """
    ruleset = load_ruleset(root, version)
    path = output_path(root, "rules", version, dataset)
    if not path.exists():
        raise DataError(f"outputs/{path.name} was not found. Run run_rules.py first.")
    saved = read_json(path)
    current = input_hashes(root, ruleset, messages)
    checks = [("rules_sha256", "rules"), ("messages_sha256", "messages")]
    if check_engine:
        checks.append(("engine_sha256", "engine"))
    for key, name in checks:
        if saved["inputs"][key] != current[key]:
            raise DataError(
                f"The {name} changed after outputs/{path.name} was saved. "
                "Run run_rules.py for details."
            )
    return saved, ruleset


def load_llm(root, version, dataset, messages, labels):
    """Load the file saved by llm_label.py. Stop if its inputs have changed."""
    prompt = load_prompt(root, version)
    path = output_path(root, "llm", version, dataset)
    saved = read_json(path)
    ratings = saved.get("labels") if isinstance(saved, dict) else None
    expected = {row["id"] for row in messages}
    valid = (
        isinstance(ratings, dict)
        and set(ratings) == expected
        and all(
            isinstance(row, dict)
            and set(row) == set(labels)
            and all(type(value) is int and value in (0, 1) for value in row.values())
            for row in ratings.values()
        )
    )
    if not valid:
        raise DataError(f"{path.name} must have a 0 or 1 for every message and label.")
    if saved.get("messages_sha256") != messages_digest(messages):
        raise DataError(f"The messages changed after {path.name} was saved.")
    if saved.get("prompt_sha256") != digest(prompt):
        raise DataError(
            f"prompts/{version}.md changed after {path.name} was saved. Restore it, and "
            "save your changes as a new version."
        )
    if any(key not in saved for key in LLM_DETAILS):
        raise DataError(f"{path.name} must include: {', '.join(LLM_DETAILS)}.")
    return saved


def predictions_from(saved):
    return {
        message_id: LEVEL_TO_PREDICTION[result["level"]]
        for message_id, result in saved["results"].items()
    }


# --- Markdown ----------------------------------------------------------------


def number(value):
    return "n/a" if value is None else f"{value:.3f}"


def with_counts(metric):
    return f"{number(metric['value'])} ({metric['numerator']}/{metric['denominator']})"


def cell(value):
    return " ".join(str(value).split()).replace("|", "\\|")


def table(headers, rows):
    lines = [headers, ["---"] * len(headers), *rows]
    return "\n".join("| " + " | ".join(cell(value) for value in line) + " |" for line in lines)


def code_block(text):
    """Show text exactly. Web addresses inside a code block are not clickable."""
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}text\n{text}\n{fence}"


def inline_code(text):
    return "`" + " ".join(text.split()).replace("`", "'") + "`"


def id_list(ids):
    return ", ".join(inline_code(message_id) for message_id in ids) or "none"


def metrics_table(result):
    return table(
        ["Metric", "Value"],
        [[name, with_counts(result[key])] for key, name in METRIC_NAMES.items()],
    )


def confusion_table(result):
    return table(
        ["Gold label", *(f"Predicted {name}" for name in PREDICTIONS)],
        [
            [label, *(result["confusion_matrix"][label][name] for name in PREDICTIONS)]
            for label in GOLD_LABELS
        ],
    )


def agreement_tables(results, counts_total):
    first = next(iter(results.values()))
    raters = list(first["positives"])
    groups = list(first["groups"])

    def summary(group):
        pairs = len(group["pairs"])
        text = number(group["mean_kappa"])
        if group["defined_pairs"] < pairs:
            text += f" ({group['defined_pairs']} of {pairs} pairs)"
        return text

    pair_columns = [(group, pair) for group in groups for pair in first["groups"][group]["pairs"]]
    return [
        "## Label frequency",
        f"Number of messages with each label, out of {counts_total}.",
        table(
            ["Label", *raters],
            [
                [label, *(result["positives"][rater] for rater in raters)]
                for label, result in results.items()
            ],
        ),
        "## Mean Cohen's kappa",
        table(
            ["Label", *(GROUP_NAMES[group] for group in groups)],
            [
                [label, *(summary(result["groups"][group]) for group in groups)]
                for label, result in results.items()
            ],
        ),
        "Each value is the mean of three pairs. `n/a` means that kappa is undefined, "
        "which happens when both raters give every message the same label. Undefined "
        "pairs are left out of the mean. Kappa can be unstable for rare labels, so "
        "read it together with label frequency and percent agreement.",
        "## Mean percent agreement",
        table(
            ["Label", *(GROUP_NAMES[group] for group in groups)],
            [
                [label, *(number(result["groups"][group]["mean_agreement"]) for group in groups)]
                for label, result in results.items()
            ],
        ),
        "## Cohen's kappa for each pair",
        table(
            ["Label", *(pair for _, pair in pair_columns)],
            [
                [
                    label,
                    *(
                        number(result["groups"][group]["pairs"][pair]["kappa"])
                        for group, pair in pair_columns
                    ),
                ]
                for label, result in results.items()
            ],
        ),
    ]


def comparison_section(comparison, current):
    before = comparison["before"]
    old, new = comparison["from_version"], comparison["to_version"]
    parts = [
        f"## Change from {old} to {new}",
        table(
            ["Metric", f"Before ({old})", f"After ({new})"],
            [
                [name, with_counts(before[key]), with_counts(current[key])]
                for key, name in METRIC_NAMES.items()
            ],
        ),
        f"Messages that became correct: {comparison['fixed_count']}. "
        f"Messages that stopped being correct: {comparison['newly_incorrect_count']}.",
    ]
    if "fixed" in comparison:
        parts.append(
            f"- Became correct: {id_list(comparison['fixed'])}\n"
            f"- Stopped being correct: {id_list(comparison['newly_incorrect'])}"
        )
    if comparison["engine_changed"]:
        parts.append(
            "**The engine or compromise.js also changed between these runs,** so the "
            "difference may not come from the rules alone."
        )
    return parts


def build_report(data):
    result = data["classification"]
    gold = data["gold_counts"]
    parts = [
        f"# Evaluation of rules {data['rules_version']} ({DATASET_NAMES[data['dataset']]})",
        f"{data['messages']} messages: {gold['scam']} scam and {gold['legit']} legit. "
        "This file was created by `analysis/evaluate.py`. Do not edit it by hand.",
        "## Scam or legit",
        metrics_table(result),
        "Low counts as legit. Medium and High count as scam. `Uncertain` counts as wrong "
        "for accuracy and as a miss for recall. It is not a scam prediction, so it is not "
        "part of precision.",
        "## Confusion matrix",
        confusion_table(result),
        "## Results by subtype",
        table(
            ["Gold label", "Subtype", "Total", "Correct", "Wrong", "Uncertain"],
            [list(row.values()) for row in data["by_subtype"]],
        ),
    ]
    if data["comparison"]:
        parts += comparison_section(data["comparison"], result)
    parts += agreement_tables(data["agreement"], data["messages"])
    if data["llm_version"]:
        llm = data["llm_details"]
        parts += [
            "## How the LLM labels were collected",
            table(
                ["Detail", "Value"],
                [
                    ["Prompt", data["llm_version"]],
                    ["Model", llm["model"]],
                    ["Date", llm["date"]],
                    ["Method", llm["method"]],
                    ["New chats because of a wrong format", llm["format_retries"]],
                ],
            ),
        ]
    return "\n\n".join(parts) + "\n"


def build_counts(data):
    """Build the totals that someone else can use to calculate the metrics by hand.

    Use totals only here. Do not add message text, IDs, subtypes, the comparison
    section (it can list IDs), or any value that the checker should calculate.
    """
    version = data["rules_version"]
    results = data["agreement"]
    parts = [
        f"# Counts for checking rules {version} ({DATASET_NAMES[data['dataset']]})",
        f"{data['messages']} messages. This file was created by `analysis/evaluate.py`. "
        "Do not edit it by hand.",
        "This file has totals only. It does not include message text, message IDs, "
        "subtypes, or results for single messages. A 0 means that the count is zero.",
        "Calculate the values from parts 1 and 2, and send them to A. After that, A will "
        "send you the answers file (part 3), which has the script's values. Do not look "
        "at any other evaluation output before then.",
        f"## Part 1. Confusion matrix for rules {version}",
        confusion_table(data["classification"]),
        "- Accuracy = (scam predicted as scam + legit predicted as legit) / all messages\n"
        "- Precision = scam predicted as scam / all messages predicted as scam\n"
        "- Recall = scam predicted as scam / all scam messages, including uncertain\n"
        "- Uncertain rate = all uncertain messages / all messages",
    ]
    if data["llm_version"]:
        parts.append(
            f"The LLM (prompt {data['llm_version']}) gives linguistic labels only. It does "
            "not predict scam or legit, so it has no confusion matrix."
        )
    parts += [
        "## Part 2. Counts for Cohen's kappa",
        "The kappa type is Cohen's kappa, calculated separately for each label and each "
        "pair of raters. Fleiss' kappa is not used.",
        "The first digit is the label from the first rater in the pair, and the second "
        "digit is the label from the second rater. For the pair A-B, `01` means that A "
        "gave 0 and B gave 1.",
        "- n = `00` + `01` + `10` + `11`\n"
        "- Observed agreement = (`00` + `11`) / n\n"
        "- Expected agreement = ((`00` + `01`) x (`00` + `10`) + "
        "(`10` + `11`) x (`01` + `11`)) / (n x n)\n"
        "- Kappa = (observed - expected) / (1 - expected)\n"
        "- If expected agreement is 1, kappa is undefined (`n/a`). Leave it out of the "
        "mean.\n"
        "- For each label and comparison below, also calculate the mean of the defined "
        "kappa values, and write how many pairs it includes.\n"
        "- Round to three decimal places only at the end.",
    ]
    for group in next(iter(results.values()))["groups"]:
        rows = [
            [label, pair, *values["counts"].values()]
            for label, result in results.items()
            for pair, values in result["groups"][group]["pairs"].items()
        ]
        parts += [
            f"### {GROUP_NAMES[group]}",
            table(["Label", "Pair", "00", "01", "10", "11"], rows),
        ]
    return "\n\n".join(parts) + "\n"


def build_answers(data):
    """Build the script's values, for comparison after the hand calculation.

    Like the counts file, this file must have totals only.
    """
    version = data["rules_version"]
    parts = [
        f"# Answers for checking rules {version} ({DATASET_NAMES[data['dataset']]})",
        "**Do not open or share this file until the person checking the metrics has sent "
        "their own values and A has recorded them.**",
        f"{data['messages']} messages. This file was created by `analysis/evaluate.py`. "
        "Do not edit it by hand.",
        "This file has totals only. It does not include message text, message IDs, "
        "subtypes, or results for single messages.",
        "## Part 3. Values calculated by the script",
        "Compare these values with the hand calculation. Do not change the values that "
        "were sent first. Record the result in `logs/`, whether or not the values match. "
        "If any differ, find out why and record the reason.",
        metrics_table(data["classification"]),
        *agreement_tables(data["agreement"], data["messages"]),
    ]
    return "\n\n".join(parts) + "\n"


def describe_finding(finding):
    weight = f"{finding['weight']:+g}" if finding["weight"] else "0"
    phrases = ", ".join(inline_code(match["text"]) for match in finding["matches"])
    return f"- **{finding['rule_id']}** ({finding['label']}, {weight}): {phrases or 'whole message'}"


def build_error_report(version, dataset, messages, predicted, saved):
    sections = (
        (
            "False positives",
            "Legit messages predicted as scam.",
            lambda gold, prediction: gold == "legit" and prediction == "scam",
        ),
        (
            "False negatives",
            "Scam messages predicted as legit.",
            lambda gold, prediction: gold == "scam" and prediction == "legit",
        ),
        (
            "Uncertain",
            "Messages with conflicting signals. A scam message here also counts as a "
            "miss for recall.",
            lambda gold, prediction: prediction == "uncertain",
        ),
    )
    parts = [
        f"# Errors for rules {version} ({DATASET_NAMES[dataset]})",
        "This file was created by `analysis/evaluate.py`. Do not edit it by hand. "
        "Do not open any links shown in the messages.",
    ]
    if dataset == "final":
        parts.append("**Do not use this file to change the rules or the LLM prompt.**")

    for title, description, belongs in sections:
        rows = [row for row in messages if belongs(row["gold_label"], predicted[row["id"]])]
        parts += [f"## {title} ({len(rows)})", description]
        for row in rows:
            result = saved["results"][row["id"]]
            findings = "\n".join(describe_finding(item) for item in result["findings"])
            parts += [
                f"### {inline_code(row['id'])}",
                f"Gold label: {row['gold_label']}. Subtype: {inline_code(row['subtype'])}. "
                f"Level: {result['level']}. {result['level_reason']}",
                code_block(row["text"]),
                f"Rules that fired:\n\n{findings}" if findings else "Rules that fired: none.",
            ]
    return "\n\n".join(parts) + "\n"


# --- Evaluation --------------------------------------------------------------


def evaluate(root, version, dataset="dev", compare=None, llm=None):
    if compare == version:
        raise DataError("Choose two different rule versions to compare.")
    messages = load_corpus(root, dataset)
    saved, ruleset = load_results(
        root, version, dataset, messages, check_engine=dataset == "dev"
    )
    labels = list(ruleset["labels"])
    humans = load_labels(root, dataset, messages, labels)
    systems = {"Rules": {i: result["labels"] for i, result in saved["results"].items()}}
    llm_details = None
    if llm:
        llm_saved = load_llm(root, llm, dataset, messages, labels)
        systems["LLM"] = llm_saved["labels"]
        llm_details = {key: llm_saved[key] for key in LLM_DETAILS}

    gold = {row["id"]: row["gold_label"] for row in messages}
    predicted = predictions_from(saved)
    comparison = None
    if compare:
        old_saved, _ = load_results(root, compare, dataset, messages)
        old_predicted = predictions_from(old_saved)
        changes = compare_predictions(gold, old_predicted, predicted)
        comparison = {
            "from_version": compare,
            "to_version": version,
            "before": classification(gold, old_predicted),
            "engine_changed": (
                old_saved["inputs"]["engine_sha256"] != saved["inputs"]["engine_sha256"]
            ),
            "fixed_count": len(changes["fixed"]),
            "newly_incorrect_count": len(changes["newly_incorrect"]),
        }
        # Final results show totals only, not results for single messages.
        if dataset == "dev":
            comparison.update(changes)

    data = {
        "rules_version": version,
        "llm_version": llm,
        "llm_details": llm_details,
        "dataset": dataset,
        "inputs": saved["inputs"],
        "messages": len(messages),
        "gold_counts": {
            label: sum(value == label for value in gold.values()) for label in GOLD_LABELS
        },
        "classification": classification(gold, predicted),
        "by_subtype": by_subtype(messages, predicted),
        "comparison": comparison,
        "agreement": agreement(humans, systems, list(gold), labels),
    }
    write_json(output_path(root, "metrics", version, dataset), data)
    write_text(output_path(root, "report", version, dataset, "md"), build_report(data))
    write_text(output_path(root, "counts", version, dataset, "md"), build_counts(data))
    write_text(output_path(root, "answers", version, dataset, "md"), build_answers(data))
    write_text(
        output_path(root, "errors", version, dataset, "md"),
        build_error_report(version, dataset, messages, predicted, saved),
    )
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description="Evaluate saved rule results.")
    parser.add_argument("version", help="rule version, such as v1")
    parser.add_argument("--set", dest="dataset", choices=DATASETS, default="dev")
    parser.add_argument("--compare", metavar="VERSION", help="earlier rule version")
    parser.add_argument("--llm", metavar="VERSION", help="prompt version of saved LLM labels")
    args = parser.parse_args(argv)
    try:
        data = evaluate(ROOT, args.version, args.dataset, args.compare, args.llm)
    except DataError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    for key, name in METRIC_NAMES.items():
        print(f"{name}: {with_counts(data['classification'][key])}")
    for kind, extension in (
        ("metrics", "json"),
        ("report", "md"),
        ("counts", "md"),
        ("answers", "md"),
        ("errors", "md"),
    ):
        path = output_path(ROOT, kind, args.version, args.dataset, extension)
        print(f"Saved outputs/{path.name}")
    return 0


if __name__ == "__main__":
    # Message IDs may use characters that a Windows terminal cannot show.
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    sys.exit(main())
