/*
 * Use the learned model in the browser or in Node. The model adds the learned
 * weight of each rule that matched. It makes no network calls and stores nothing.
 */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.PhishLensModel = factory();
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  /** Returns { isScam, score, contributions: {rule id: weight} }. */
  function predict(model, findings) {
    const contributions = {};
    for (const { rule_id: id } of findings) {
      if (!Object.hasOwn(model.weights, id)) throw new Error(`The model has no weight for ${id}`);
      contributions[id] = model.weights[id];
    }
    // Add the weights in the same order as Python, so rounding is the same.
    let sum = 0;
    for (const [id, weight] of Object.entries(model.weights)) {
      if (Object.hasOwn(contributions, id)) sum += weight;
    }
    const score = model.bias + sum;
    return { isScam: score >= model.cutoff, score, contributions };
  }

  return { predict };
});
