"use strict";

// These tests use fake weights and feature names, never messages.

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const { predict } = require("../web/model.js");

const ROOT = path.join(__dirname, "..");
const read = (file) => JSON.parse(fs.readFileSync(path.join(ROOT, file), "utf8"));
const found = (...ids) => ids.map((id) => ({ rule_id: id }));

test("the score is the bias plus each matched weight", () => {
  const model = { bias: -1, cutoff: 1, weights: { R1: 2, R2: 0.5, P1: -1 } };
  assert.deepEqual(predict(model, found("R1")), {
    isScam: true,
    score: 1,
    contributions: { R1: 2 },
  });
  assert.equal(predict(model, found("R1", "P1")).isScam, false);
  assert.equal(predict(model, []).score, -1);
  // A rule counts once, even if it appears twice.
  assert.equal(predict(model, found("R2", "R2")).score, -0.5);
  assert.throws(() => predict(model, found("R9")), /no weight for R9/);
});

test("the website model matches its rules and passes the linguistic checks", () => {
  const config = read("web/config.json");
  const model = read(`models/model_${config.model_version}.json`);
  const rules = read(`rules/rules_${config.rules_version}.json`).rules;
  assert.equal(model.rules_version, config.rules_version);
  assert.equal(model.status, "experimental");
  assert.equal(model.passed_validation, true);
  assert.deepEqual(Object.keys(model.weights), rules.map((rule) => rule.id));
  for (const { id, weight } of rules) assert.ok(model.weights[id] * weight >= 0, id);

  const scam = (...ids) => predict(model, found(...ids)).isScam;
  assert.equal(scam("PER_FAM_01", "PER_FAM_02", "SA_DIR_01"), true);
  assert.equal(scam("SA_THR_01", "PER_URG_01", "SA_DIR_01"), true);
  assert.equal(scam("PER_AUT_01", "STY_MOD_01", "SA_DIR_01", "SA_THR_01"), true);
  assert.equal(scam("PER_AUT_01", "SA_STA_01", "SA_DIR_01", "STY_LINK_01"), true);
  assert.equal(scam(), false);
  assert.equal(scam("PRO_NOACT_01"), false);
  assert.equal(scam("PRO_NAME_01", "SA_STA_01", "SA_DIR_01", "PRO_APP_01"), false);
});
