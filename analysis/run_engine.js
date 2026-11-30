"use strict";

/*
 * Run the website's rule engine for analysis/run_rules.py.
 *
 *   node analysis/run_engine.js v1
 *
 * Input (stdin):   [{"id": "...", "text": "..."}]
 * Output (stdout): {"<id>": <engine result>}
 *
 * Use run_rules.py instead of running this file directly. It checks that
 * labeling is complete before it runs the rules.
 */

const fs = require("node:fs");
const path = require("node:path");

const { createEngine } = require("../web/engine.js");
const nlp = require("../web/vendor/compromise.js");

try {
  const version = process.argv[2];
  if (!/^v[1-9]\d*$/.test(version || "")) throw new Error("Give a rule version like v1.");
  const rulesFile = path.join(__dirname, "..", "rules", `rules_${version}.json`);
  const engine = createEngine(JSON.parse(fs.readFileSync(rulesFile, "utf8")), nlp);
  const messages = JSON.parse(fs.readFileSync(0, "utf8"));
  const results = Object.fromEntries(messages.map(({ id, text }) => [id, engine.analyze(text)]));
  process.stdout.write(JSON.stringify(results));
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
