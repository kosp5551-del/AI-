"use strict";

// These tests use short feature-level phrases only. They do not read the corpus.
// The last test checks web/examples.json, which is built only after labeling.

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const { createEngine } = require("../web/engine.js");
const { segmentText } = require("../web/annotate.js");
const nlp = require("../web/vendor/compromise.js");
const {
  parseCsv,
  readCorpus,
  buildExamples,
  parseArguments,
} = require("../analysis/build_examples.js");

const ROOT = path.join(__dirname, "..");
const WEB = path.join(ROOT, "web");
const readWeb = (file) => fs.readFileSync(path.join(WEB, file), "utf8");

const config = JSON.parse(readWeb("config.json"));
const ruleset = JSON.parse(
  fs.readFileSync(path.join(ROOT, "rules", `rules_${config.rules_version}.json`), "utf8")
);
const engine = createEngine(ruleset, nlp);

// --- Annotation --------------------------------------------------------------

const finding = (rule_id, ...ranges) => ({
  rule_id,
  category: "test",
  label: rule_id.toLowerCase(),
  matches: ranges.map(([start, end]) => ({ start, end })),
});

// Write segments as plain text, e.g. "[a [b]INNER]OUTER".
const bracketed = (text, findings) =>
  segmentText(text, findings)
    .map(
      (segment) =>
        "[".repeat(segment.opens.length) +
        segment.text +
        segment.closes.map((span) => `]${span.rule_id}`).join("")
    )
    .join("");

test("text without matches stays in one segment", () => {
  assert.equal(bracketed("alpha beta", []), "alpha beta");
  assert.deepEqual(segmentText("", []), []);
});

test("separate, adjacent, and repeated matches are bracketed", () => {
  assert.equal(bracketed("ab cd", [finding("X", [0, 2], [3, 5])]), "[ab]X [cd]X");
  assert.equal(bracketed("abcd", [finding("X", [0, 2]), finding("Y", [2, 4])]), "[ab]X[cd]Y");
});

test("nested matches close from the inside out", () => {
  assert.equal(
    bracketed("a b c", [finding("INNER", [2, 5]), finding("OUTER", [0, 5])]),
    "[a [b c]INNER]OUTER"
  );
  assert.equal(
    bracketed("a b c", [finding("OUTER", [0, 5]), finding("INNER", [0, 1])]),
    "[[a]INNER b c]OUTER"
  );
});

test("partly overlapping and identical matches keep all the text", () => {
  const overlap = [finding("X", [0, 3]), finding("Y", [2, 5])];
  assert.equal(bracketed("abcde", overlap), "[ab[c]Xde]Y");
  assert.deepEqual(
    segmentText("abcde", overlap).map((segment) => segment.covers.map((span) => span.rule_id)),
    [["X"], ["X", "Y"], ["Y"]]
  );
  assert.equal(bracketed("ab", [finding("X", [0, 2]), finding("Y", [0, 2])]), "[[ab]Y]X");
});

test("segments from real findings join back into the exact message", () => {
  for (const text of [
    "Your account has been suspended",
    "  it’s urgent 😀\r\nwithin 24 hours ",
    "<b>within 24 hours</b>",
  ]) {
    const { findings } = engine.analyze(text);
    const segments = segmentText(text, findings);
    const count = (key) => segments.reduce((sum, segment) => sum + segment[key].length, 0);
    const matches = findings.reduce((sum, item) => sum + item.matches.length, 0);
    assert.equal(segments.map((segment) => segment.text).join(""), text);
    assert.ok(matches > 0, text);
    assert.equal(count("opens"), matches);
    assert.equal(count("closes"), matches);
  }
});

// --- Page safety -------------------------------------------------------------

test("the page loads only local files and blocks other requests", () => {
  const html = readWeb("index.html");
  const policy = /http-equiv="Content-Security-Policy"\s+content="([^"]+)"/.exec(html)?.[1];
  assert.ok(policy, "the Content Security Policy is missing");
  for (const rule of [
    "default-src 'none'",
    "script-src 'self'",
    "connect-src 'self'",
    "form-action 'none'",
  ]) {
    assert.ok(policy.includes(rule), `the policy needs ${rule}`);
  }
  assert.doesNotMatch(policy, /unsafe|https?:|\*/);

  assert.doesNotMatch(html, /(?:https?:)?\/\/[a-z0-9]/i);
  assert.doesNotMatch(html, /<script(?![^>]*\ssrc=)|<style|\sstyle=|\son[a-z]+=/i);
  const files = [...html.matchAll(/\s(?:src|href)="([^"]+)"/g)]
    .map((match) => match[1])
    .filter((file) => !file.startsWith("data:"));
  assert.ok(files.length >= 5);
  for (const file of files) assert.ok(fs.existsSync(path.join(WEB, file)), `${file} is missing`);
  assert.doesNotMatch(readWeb("styles.css"), /@import|url\(/i);
});

test("the page code does not store messages or insert them as HTML", () => {
  for (const file of ["app.js", "annotate.js", "engine.js"]) {
    assert.doesNotMatch(
      readWeb(file),
      /innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function|localStorage|sessionStorage|indexedDB|document\.cookie|sendBeacon|XMLHttpRequest|WebSocket/,
      file
    );
  }
  // The only request reads a local JSON file.
  assert.equal(readWeb("app.js").match(/fetch\(/g).length, 1);
  assert.match(readWeb("app.js"), /fetch\(path, \{ cache: "no-cache" \}\)/);
});

test("only the files the page needs are published", () => {
  const workflow = fs.readFileSync(path.join(ROOT, ".github/workflows/pages.yml"), "utf8");
  assert.deepEqual(workflow.match(/^ +cp .+$/gm).map((line) => line.trim()), [
    "cp index.html _site/",
    "cp -R web _site/",
    "cp rules/rules_v*.json _site/rules/",
    "cp models/model_v*.json _site/models/",
  ]);
  assert.match(workflow, /^ +path: _site$/m);
  // It uses no secrets, and it does not run in a private repository or on a paid runner.
  assert.doesNotMatch(workflow, /secrets\./);
  assert.match(workflow, /github\.event\.repository\.private == false/);
  assert.deepEqual(workflow.match(/runs-on: .+/g), ["runs-on: ubuntu-latest"]);
  for (const [, version] of workflow.matchAll(/uses: [^@\s]+@(\S+)/g)) {
    assert.match(version, /^[0-9a-f]{40}$/);
  }

  const start = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
  assert.match(start, /http-equiv="refresh" content="0; url=web\/"/);
  assert.doesNotMatch(start, /<script|(?:https?:)?\/\/[a-z0-9]/i);
  assert.ok(fs.existsSync(path.join(ROOT, `models/model_${config.model_version}.json`)));
});

test("every category in the rules has a color and underline style", () => {
  const css = readWeb("styles.css");
  const lines = Object.keys(ruleset.categories).map((category) => {
    const block = new RegExp(`\\[data-category="${category}"\\] \\{([^}]+)\\}`).exec(css)?.[1];
    assert.ok(block, `styles.css has no style for ${category}`);
    assert.match(block, /--category: #/);
    return /--category-line: (\w+)/.exec(block)[1];
  });
  assert.equal(new Set(lines).size, lines.length, "underline styles must be different");
});

// --- Example builder (neutral data) ------------------------------------------

const HEADER = "id,text,source,gold_label,subtype\n";

test("CSV parsing handles quotes, commas, line breaks, and Excel files", () => {
  assert.deepEqual(parseCsv('﻿a,b\r\n"x, ""y""","line 1\nline 2"\r\n\r\n'), [
    ["a", "b"],
    ['x, "y"', "line 1\nline 2"],
  ]);
  assert.deepEqual(parseCsv("a,\n,b"), [
    ["a", ""],
    ["", "b"],
  ]);
  assert.throws(() => parseCsv('a,"b'), /never closed/);
});

test("placeholder rows are skipped, and invalid rows are rejected", () => {
  const placeholder = "PLACEHOLDER_1,PLACEHOLDER - replace,P,P,P\n";
  assert.deepEqual(readCorpus(HEADER + placeholder), []);
  assert.equal(readCorpus(`${HEADER}${placeholder}T1,alpha,s,legit,t\n`).length, 1);
  assert.throws(() => readCorpus("id,text\n"), /columns must be/);
  assert.throws(() => readCorpus(`${HEADER}T1,alpha\n`), /must have 5 columns/);
  assert.throws(() => readCorpus(`${HEADER}T1,,s,legit,t\n`), /needs an id and text/);
  assert.throws(
    () => readCorpus(`${HEADER}T1,alpha,s,legit,t\nT1,beta,s,legit,t\n`),
    /"T1" is used more than once/
  );
});

test("real messages are not analyzed until labeling is complete", () => {
  const messages = readCorpus(`${HEADER}T1,alpha,s,legit,t\nT2,beta,s,legit,t\n`);
  assert.throws(() => buildExamples(messages, ruleset), /finished\s+labeling/);
  assert.throws(() => buildExamples(messages, ruleset, { ids: ["T1"] }), /finished\s+labeling/);
  assert.deepEqual(buildExamples([], ruleset), {
    rules_version: ruleset.version,
    examples: [],
  });
});

test("examples keep the chosen order and leave out the answers", () => {
  const messages = readCorpus(`${HEADER}T1,alpha,s,legit,t\nT2,beta,s,legit,t\n`);
  const options = { labelingComplete: true, ids: ["T2", "T1", "T2"] };
  const { examples } = buildExamples(messages, ruleset, options);
  assert.deepEqual(
    examples.map((example) => example.id),
    ["T2", "T1"]
  );
  for (const example of examples) {
    assert.deepEqual(Object.keys(example), ["id", "text", "result"]);
    assert.deepEqual(example.result, engine.analyze(example.text));
  }
  assert.throws(
    () => buildExamples(messages, ruleset, { labelingComplete: true, ids: ["T9"] }),
    /Unknown message id: T9/
  );
});

test("command options are checked", () => {
  assert.deepEqual(parseArguments(["--labeling-complete", "--ids", "T1, T2"]), {
    ids: ["T1", "T2"],
    labelingComplete: true,
  });
  assert.throws(() => parseArguments(["--ids"]), /incomplete option/);
  assert.throws(() => parseArguments(["--ids", "--labeling-complete"]), /incomplete option/);
  assert.throws(() => parseArguments(["--force"]), /Unknown/);
});

test("saved examples match the current rules and engine", () => {
  const saved = JSON.parse(readWeb("examples.json"));
  const help = "Rebuild the examples (see the README).";
  assert.equal(saved.rules_version, ruleset.version, help);
  for (const example of saved.examples) {
    // Compare without printing the message text when the check fails.
    const same = JSON.stringify(example.result) === JSON.stringify(engine.analyze(example.text));
    assert.ok(same, `Example ${example.id} is out of date. ${help}`);
  }
});
