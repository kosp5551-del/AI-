"use strict";

// These tests use short feature-level phrases only, never full scam messages.
// Scoring tests use neutral made-up words. No test reads the corpus.

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const { createEngine, validateRules, LEVELS } = require("../web/engine.js");
const nlp = require("../web/vendor/compromise.js");

const ROOT = path.join(__dirname, "..");
const RULES_DIR = path.join(ROOT, "rules");
const loadRules = (file) => JSON.parse(fs.readFileSync(path.join(RULES_DIR, file), "utf8"));
const ruleFiles = fs.readdirSync(RULES_DIR).filter((file) => /^rules_v\d+\.json$/.test(file));

const rulesV1 = loadRules("rules_v1.json");
const engine = createEngine(rulesV1, nlp);
const fired = (text) => engine.analyze(text).findings.map((finding) => finding.rule_id);
const matchesOf = (text, id) =>
  engine
    .analyze(text)
    .findings.find((finding) => finding.rule_id === id)
    ?.matches.map((match) => match.text) ?? [];

function assertFires(id, phrases) {
  for (const phrase of phrases) assert.ok(fired(phrase).includes(id), `${id} missed "${phrase}"`);
}

function assertDoesNotFire(id, phrases) {
  for (const phrase of phrases) {
    assert.ok(!fired(phrase).includes(id), `${id} wrongly matched "${phrase}"`);
  }
}

// --- Every rule file ---------------------------------------------------------

test("at least one rule file exists", () => {
  assert.ok(ruleFiles.length > 0);
});

for (const file of ruleFiles) {
  const ruleset = loadRules(file);

  test(`${file}: is valid and its version matches the file name`, () => {
    assert.deepEqual(validateRules(ruleset), []);
    assert.equal(file, `rules_${ruleset.version}.json`);
  });

  test(`${file}: labels match the annotation files`, () => {
    const header = fs
      .readFileSync(path.join(ROOT, "data", "labels", "annotator_A.csv"), "utf8")
      .split(/\r?\n/)[0]
      .split(",");
    assert.deepEqual(["id", ...Object.keys(ruleset.labels)], header);
    const used = new Set(ruleset.rules.map((rule) => rule.label));
    assert.deepEqual([...used].sort(), Object.keys(ruleset.labels).sort());
  });

  test(`${file}: examples match and counterexamples do not`, () => {
    const current = createEngine(ruleset, nlp);
    const ids = (text) => current.analyze(text).findings.map((finding) => finding.rule_id);
    for (const rule of ruleset.rules) {
      assert.ok(ids(rule.example).includes(rule.id), `${rule.id}: example did not match`);
      if (rule.counterexample) {
        assert.ok(
          !ids(rule.counterexample).includes(rule.id),
          `${rule.id}: counterexample matched`
        );
      }
    }
  });

  test(`${file}: examples stay short (12 words or fewer)`, () => {
    for (const rule of ruleset.rules) {
      for (const text of [rule.example, rule.counterexample].filter(Boolean)) {
        assert.ok(text.split(/\s+/).length <= 12, `${rule.id}: "${text}" is too long`);
      }
    }
  });
}

// --- Speech acts -------------------------------------------------------------

test("imperatives match at the start of a clause", () => {
  assertFires("SA_DIR_01", [
    "Verify your account",
    "Confirm your details",
    "Update your details",
    "Call us now",
    "Call 0800 000 000",
    "Please verify your account",
    "If this was not you, call us",
    "Please now confirm your details",
    "Log in now",
    "Respond now",
  ]);
});

test("verb complements correct imperatives that compromise.js tags as nouns", () => {
  assertFires("SA_DIR_01", [
    "Click [link]",
    "Tap the link",
    "Visit [link]",
    "Reply YES",
    "Call customer service",
    "Contact support",
    "Pay online",
  ]);
});

test("noun uses of action words are not imperatives", () => {
  assertDoesNotFire("SA_DIR_01", [
    "Update available",
    "Update: office hours",
    "Call charges may apply",
    "Contact details changed",
    "Review completed",
    "Text messages are free",
    "Claim approved",
    "Message received",
    "Download complete",
    "Pay day is Friday",
  ]);
});

test("verbs with a subject, modal, or negation are not imperatives", () => {
  assertDoesNotFire("SA_DIR_01", [
    "We will verify your details",
    "You can log in and update your details",
    "We will check, verify, and confirm your order",
    "Do not click the link",
    "Never click the link",
  ]);
});

test("coordinated imperatives are all found", () => {
  assert.deepEqual(matchesOf("Click here and confirm your details", "SA_DIR_01"), [
    "Click",
    "confirm",
  ]);
  assert.deepEqual(matchesOf("Click here, then confirm your details", "SA_DIR_01"), [
    "Click",
    "confirm",
  ]);
});

// analysis/build_rules_doc.py explains these steps in docs/rules.md. If this test
// fails after an engine change, update that explanation too.
test("the explanations in docs/rules.md match the engine", () => {
  const cases = [
    ["Please now verify your details", "SA_DIR_01", ["verify"]],
    ["To avoid this please verify", "SA_DIR_01", ["verify"]],
    ["Click here and confirm", "SA_DIR_01", ["Click", "confirm"]],
    ["We will verify", "SA_DIR_01", []],
    ["Do not click", "SA_DIR_01", []],
    ["Update: office hours", "SA_DIR_01", []],
    ["Click [link]", "SA_DIR_01", ["Click"]],
    ["Call 0800", "SA_DIR_01", ["Call"]],
    ["Update available", "SA_DIR_01", []],
    ["Call charges may apply", "SA_DIR_01", []],
    ["Respond quickly", "SA_DIR_01", ["Respond"]],
    ["FINAL NOTICE", "PER_URG_02", ["FINAL NOTICE"]],
    ["Hi Sarah,", "PRO_NAME_01", ["Hi Sarah"]],
    ["Hi Sarah\nthanks", "PRO_NAME_01", ["Hi Sarah"]],
    ["hi sarah,", "PRO_NAME_01", []],
    ["Say Hi Sarah,", "PRO_NAME_01", []],
    ["https://example.com/refund", "PER_REW_01", []],
    ["Feel free to ask", "PER_REW_01", []],
  ];
  for (const [text, id, expected] of cases) assert.deepEqual(matchesOf(text, id), expected, text);

  // The document says that the tagger alone gets these two phrases wrong.
  const firstTags = (text) => nlp(text).json()[0].terms[0].tags;
  assert.ok(firstTags("Click [link]").includes("Noun"));
  assert.ok(firstTags("Update available").includes("Imperative"));
});

test("threats need both a condition and a negative consequence", () => {
  assertFires("SA_THR_01", [
    "or your account will be closed",
    "otherwise you'll lose access",
    "if you do not respond, access will be blocked",
    "unless you respond, legal action will follow",
    "access will be blocked if you do not respond",
    "failure to respond will result in a fine",
  ]);
  assertDoesNotFire("SA_THR_01", [
    "or we will call you tomorrow",
    "The office will be closed on Monday",
    "if you do not respond, we will call again",
  ]);
});

test("a threat cannot cross a sentence boundary", () => {
  assertDoesNotFire("SA_THR_01", ["Email or call. The office will be closed on Monday"]);
});

test("status claims separate problems from neutral updates", () => {
  assertFires("SA_STA_01", [
    "Your account has been suspended",
    "Your account has been temporarily locked",
    "A payment failed",
    "Your parcel could not be delivered",
    "We noticed unusual activity",
  ]);
  assertDoesNotFire("SA_STA_01", [
    "Your parcel has been delivered",
    "Your account has not been suspended",
  ]);
});

// --- Persuasion --------------------------------------------------------------

test("deadlines match different number formats, but delivery estimates do not", () => {
  assertFires("PER_URG_01", ["within 24 hours", "within 24hrs", "within two days", "within 12h"]);
  assertDoesNotFire("PER_URG_01", ["arrive within 2 days", "we will reply within 2 days"]);
});

test("one deadline is not counted by both urgency rules", () => {
  assert.ok(fired("expires today").includes("PER_URG_01"));
  assert.ok(!fired("expires today").includes("PER_URG_02"));
});

test("exceptions remove only the phrase they cover", () => {
  assert.deepEqual(matchesOf("Feel free to ask about the free gift", "PER_REW_01"), ["free"]);
});

test("words match whole words only", () => {
  assertDoesNotFire("PER_AUT_01", ["bankrupt", "first"]);
  assertDoesNotFire("PER_REW_01", ["freedom", "prized"]);
});

// --- Links and protective features -------------------------------------------

test("link placeholders and real link formats are treated the same way", () => {
  assertFires("STY_LINK_01", [
    "Click [link]",
    "Visit https://example.com/page",
    "Visit www.example.com",
    "Visit example.co.uk/page",
    "Use [link] to verify",
  ]);
  assertDoesNotFire("STY_LINK_01", ["Do not click [link]", "Click here"]);
});

test("words inside a URL do not count as message language", () => {
  assertDoesNotFire("PER_REW_01", ["https://example.com/refund"]);
  assertDoesNotFire("PER_AUT_01", ["https://bank.example.com"]);
});

test("only a personal name counts as personalized address", () => {
  assertFires("PRO_NAME_01", ["Hi Sarah,", "Dear Mary Jones,", "Hi [name]", "Hello José!"]);
  assertDoesNotFire("PRO_NAME_01", [
    "Hi Mum,",
    "Dear Customer,",
    "DEAR VALUED CUSTOMER,",
    "Hi there,",
    "Hi This is a reminder",
  ]);
});

test("an app reference is not protective when the message has a link", () => {
  assertFires("PRO_APP_01", ["in the official app", "Open your banking app"]);
  assertDoesNotFire("PRO_APP_01", ["in the official app [link]", "Download our official app"]);
});

test("requests and links prevent the no-action feature", () => {
  assertFires("PRO_NOACT_01", ["Your parcel has arrived", "No action is required"]);
  assertDoesNotFire("PRO_NOACT_01", ["Call us", "Could you send", "you must", "[link]"]);
});

// --- Output ------------------------------------------------------------------

test("every finding can be traced to a rule, concept, and exact text", () => {
  const text = "  Please\u00A0verify your account \u2013 it\u2019s urgent \uD83D\uDE00 within\r\n24 hours";
  const result = engine.analyze(text);
  assert.ok(result.findings.length >= 3);
  for (const finding of result.findings) {
    const rule = rulesV1.rules.find((item) => item.id === finding.rule_id);
    assert.equal(finding.linguistic_concept, rule.linguistic_concept);
    assert.equal(finding.explanation, rule.explanation);
    assert.equal(finding.weight, rule.weight);
    assert.equal(result.labels[finding.label], 1);
    for (const match of finding.matches) {
      assert.equal(text.slice(match.start, match.end), match.text);
    }
  }
  assert.deepEqual(matchesOf(text, "PER_URG_01"), ["within\r\n24 hours"]);
});

test("curly and straight apostrophes give the same result", () => {
  assert.ok(fired("you've won").includes("PER_REW_01"));
  assert.deepEqual(fired("you\u2019ve won"), fired("you've won"));
});

test("a message-level feature has no highlighted text", () => {
  const finding = engine
    .analyze("Your parcel has arrived")
    .findings.find((item) => item.rule_id === "PRO_NOACT_01");
  assert.equal(finding.scope, "message");
  assert.deepEqual(finding.matches, []);
});

test("empty input has no risk level, and non-text input is rejected", () => {
  for (const text of ["", "  \n "]) {
    const result = engine.analyze(text);
    assert.equal(result.level, null);
    assert.deepEqual(result.findings, []);
    assert.ok(Object.values(result.labels).every((value) => value === 0));
  }
  assert.throws(() => engine.analyze(null), TypeError);
});

test("the Low action never says that a message is safe", () => {
  const result = engine.analyze("See you tomorrow");
  assert.equal(result.level, "Low");
  assert.match(result.safe_action, /does not prove the message is safe/);
});

// --- Scoring (neutral words) -------------------------------------------------

function scoringRules() {
  const rule = (id, word, weight) => ({
    id,
    category: weight < 0 ? "protective" : "risk",
    label: weight < 0 ? "calm" : "signal",
    linguistic_concept: "Test concept",
    match_type: "phrase",
    lexicon: [word],
    weight,
    explanation: "Test explanation.",
    example: word,
  });
  return {
    version: "test",
    categories: { risk: {}, protective: {} },
    labels: { signal: { category: "risk" }, calm: { category: "protective" } },
    scoring: { medium: 4, high: 8, max_protection: 5 },
    safe_actions: {
      priority: [{ when: ["R4"], action: "Priority action" }],
      by_level: Object.fromEntries(LEVELS.map((level) => [level, `${level} action`])),
    },
    rules: [
      rule("R3", "alpha", 3),
      rule("R4", "beta", 4),
      rule("R5", "gamma", 5),
      rule("P1", "delta", -1),
      rule("P4", "epsilon", -4),
    ],
  };
}

test("risk levels follow the documented thresholds", () => {
  const { analyze } = createEngine(scoringRules(), nlp);
  const cases = [
    ["alpha", "Low", { risk: 3, protection: 0, net: 3 }],
    ["beta", "Medium", { risk: 4, protection: 0, net: 4 }],
    ["alpha beta", "Medium", { risk: 7, protection: 0, net: 7 }],
    ["alpha gamma", "High", { risk: 8, protection: 0, net: 8 }],
    ["beta delta", "Uncertain", { risk: 4, protection: 1, net: 3 }],
    ["beta epsilon", "Low", { risk: 4, protection: 4, net: 0 }],
    ["alpha delta", "Low", { risk: 3, protection: 1, net: 2 }],
    ["beta gamma delta", "High", { risk: 9, protection: 1, net: 8 }],
  ];
  for (const [text, level, score] of cases) {
    const result = analyze(text);
    assert.equal(result.level, level, text);
    assert.deepEqual(result.score, score, text);
  }
});

test("a rule counts once, even when it matches several times", () => {
  const { analyze } = createEngine(scoringRules(), nlp);
  const result = analyze("alpha alpha alpha");
  assert.equal(result.score.risk, 3);
  assert.equal(result.findings[0].matches.length, 3);
});

test("protection is capped", () => {
  const ruleset = scoringRules();
  ruleset.scoring.max_protection = 2;
  const result = createEngine(ruleset, nlp).analyze("beta delta epsilon");
  assert.deepEqual(result.score, { risk: 4, protection: 2, net: 2 });
  assert.equal(result.level, "Uncertain");
});

test("safe actions use priority first, then the risk level", () => {
  const { analyze } = createEngine(scoringRules(), nlp);
  assert.equal(analyze("beta").safe_action, "Priority action");
  assert.equal(analyze("gamma").safe_action, "Medium action");
  assert.equal(analyze("beta epsilon").safe_action, "Low action");
});

// --- Validation and environments ---------------------------------------------

test("common editing mistakes give readable errors", () => {
  const cases = [
    [(r) => (r.rules[1].id = "R3"), /Rule R3: this id is used more than once/],
    [(r) => (r.rules[0].label = "other"), /Rule R3: unknown label "other"/],
    [(r) => (r.rules[0].weight = "3"), /Rule R3: weight must be a number/],
    [(r) => (r.rules[0].weight = -1), /Rule R3: protective weights/],
    [(r) => (r.rules[0].match_type = "magic"), /Rule R3: unknown match_type/],
    [(r) => (r.rules[0].lexicon = []), /Rule R3: add at least one entry/],
    [(r) => (r.rules[0].lexicon = "alpha"), /Rule R3: "lexicon" must be a list/],
    [(r) => (r.rules[0].patterns = ["{missing} alpha"]), /Rule R3: unknown or empty.*missing/],
    [(r) => (r.rules[0].patterns = ["alpha {gap}"]), /Rule R3: \{gap\} must be between/],
    [(r) => (r.scoring.high = 2), /0 < medium < high/],
    [(r) => delete r.safe_actions.by_level.Uncertain, /needs text for "Uncertain"/],
    [(r) => (r.safe_actions.priority[0].when = ["X"]), /unknown rule or label "X"/],
  ];
  for (const [change, expected] of cases) {
    const ruleset = scoringRules();
    change(ruleset);
    assert.match(validateRules(ruleset).join("\n"), expected);
    assert.throws(() => createEngine(ruleset, nlp), /Invalid rule file/);
  }
  assert.equal(validateRules(null).length, 1);
});

test("the engine gives the same result in a browser-like environment", () => {
  // No require, module, process, or fetch: only what a <script> tag would have.
  const sandbox = vm.createContext({});
  for (const file of ["web/vendor/compromise.js", "web/engine.js"]) {
    vm.runInContext(fs.readFileSync(path.join(ROOT, file), "utf8"), sandbox, { filename: file });
  }
  sandbox.rulesText = JSON.stringify(rulesV1);
  for (const text of ["Verify your account", "Update available", "Click [link]", "Hi Sarah,"]) {
    sandbox.text = text;
    const browserResult = vm.runInContext(
      "JSON.stringify(PhishLensEngine.createEngine(JSON.parse(rulesText), nlp).analyze(text))",
      sandbox
    );
    assert.deepEqual(JSON.parse(browserResult), engine.analyze(text));
  }
});

test("very long input finishes quickly", () => {
  const inputs = [
    "or will ".repeat(1500),
    "if you do not ".repeat(800),
    "click ".repeat(2000),
    "a.".repeat(5000),
    "a-".repeat(5000),
    "x".repeat(10000),
    "please verify ".repeat(300),
  ];
  for (const input of inputs) {
    const start = performance.now();
    engine.analyze(input);
    const elapsed = performance.now() - start;
    assert.ok(elapsed < 5000, `"${input.slice(0, 14)}..." took ${Math.round(elapsed)} ms`);
  }
});
