"use strict";

/*
 * Build web/examples.json: corpus messages with precomputed results for the demo.
 *
 *   npm run build:examples -- --labeling-complete --ids ID1,ID2
 *
 * This runs the rules on the development corpus. All three annotators must finish
 * labeling first, so the script stops if there is real data and
 * --labeling-complete is missing. Without --ids, it includes every message.
 *
 * The output leaves out source, gold_label, and subtype, because they could
 * reveal the answer during the user test.
 */

const fs = require("node:fs");
const path = require("node:path");

const { createEngine } = require("../web/engine.js");
const nlp = require("../web/vendor/compromise.js");

const ROOT = path.join(__dirname, "..");
const COLUMNS = ["id", "text", "source", "gold_label", "subtype"];

/** Parse CSV text, including quoted commas, quotes, and line breaks. */
function parseCsv(content) {
  const rows = [];
  let row = [];
  let field = "";
  let quoted = false;
  const text = content.replace(/^﻿/, ""); // Excel can add this mark.

  const endField = () => {
    row.push(field);
    field = "";
  };
  const endRow = () => {
    endField();
    if (row.some((value) => value !== "")) rows.push(row);
    row = [];
  };

  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (quoted) {
      if (char !== '"') field += char;
      else if (text[i + 1] === '"') {
        field += '"';
        i += 1;
      } else quoted = false;
    } else if (char === '"' && field === "") quoted = true;
    else if (char === ",") endField();
    else if (char === "\n") endRow();
    else if (char !== "\r" || text[i + 1] !== "\n") field += char;
  }
  if (quoted) throw new Error("The CSV file has a quotation mark that is never closed.");
  endRow();
  return rows;
}

function readCorpus(content) {
  const [header = [], ...rows] = parseCsv(content);
  if (header.join(",") !== COLUMNS.join(",")) {
    throw new Error(`The corpus columns must be: ${COLUMNS.join(", ")}.`);
  }
  const seen = new Set();
  return rows
    .map((row, i) => {
      if (row.length !== COLUMNS.length) {
        throw new Error(`Corpus record ${i + 1} must have ${COLUMNS.length} columns.`);
      }
      return Object.fromEntries(COLUMNS.map((column, j) => [column, row[j]]));
    })
    .filter(({ id, text }) => !id.startsWith("PLACEHOLDER") && !text.startsWith("PLACEHOLDER"))
    .map((message) => {
      if (!message.id.trim() || !message.text.trim()) {
        throw new Error("Every message needs an id and text.");
      }
      if (seen.has(message.id)) throw new Error(`The id "${message.id}" is used more than once.`);
      seen.add(message.id);
      return message;
    });
}

function buildExamples(messages, ruleset, { ids = null, labelingComplete = false } = {}) {
  if (messages.length && !labelingComplete) {
    throw new Error(
      "The corpus has real messages. Run this only after all three annotators have " +
        "finished labeling, and add --labeling-complete."
    );
  }
  let selected = messages;
  if (ids) {
    const byId = new Map(messages.map((message) => [message.id, message]));
    const unknown = ids.filter((id) => !byId.has(id));
    if (unknown.length) throw new Error(`Unknown message id: ${unknown.join(", ")}.`);
    selected = [...new Set(ids)].map((id) => byId.get(id));
  }
  const engine = createEngine(ruleset, nlp);
  return {
    rules_version: ruleset.version,
    examples: selected.map(({ id, text }) => ({ id, text, result: engine.analyze(text) })),
  };
}

function parseArguments(args) {
  const options = { ids: null, labelingComplete: false };
  for (let i = 0; i < args.length; i += 1) {
    if (args[i] === "--labeling-complete") options.labelingComplete = true;
    else if (args[i] === "--ids" && args[i + 1] && !args[i + 1].startsWith("--")) {
      i += 1;
      options.ids = args[i].split(",").map((id) => id.trim()).filter(Boolean);
    } else throw new Error(`Unknown or incomplete option: ${args[i]}`);
  }
  return options;
}

function main() {
  const readText = (...parts) => fs.readFileSync(path.join(ROOT, ...parts), "utf8");
  const options = parseArguments(process.argv.slice(2));
  const { rules_version: version } = JSON.parse(readText("web", "config.json"));
  const ruleset = JSON.parse(readText("rules", `rules_${version}.json`));
  const output = buildExamples(readCorpus(readText("data", "corpus.csv")), ruleset, options);
  fs.writeFileSync(
    path.join(ROOT, "web", "examples.json"),
    `${JSON.stringify(output, null, 2)}\n`
  );
  // Print a count only, so message text does not appear in logs.
  console.log(`Saved ${output.examples.length} example(s) with rules ${version}.`);
}

if (require.main === module) {
  try {
    main();
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}

module.exports = { parseCsv, readCorpus, buildExamples, parseArguments };
