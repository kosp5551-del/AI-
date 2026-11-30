/*
 * Turn rule matches into text segments for labelled-bracket annotation:
 *   [Verify]Directive your account
 *
 * Matches from different rules can be nested or can partly overlap. This file
 * has no page code, so the same logic can be tested in Node.
 */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.PhishLensAnnotate = factory();
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  /**
   * Returns segments that join back into the original text. Each segment has:
   *   text   the exact text
   *   opens  spans that start here, longest first
   *   covers spans that include this segment, outermost first
   *   closes spans that end here, innermost first
   */
  function segmentText(text, findings) {
    const spans = findings.flatMap((finding) =>
      finding.matches.map(({ start, end }) => ({
        start,
        end,
        rule_id: finding.rule_id,
        category: finding.category,
        label: finding.label,
      }))
    );
    spans.sort((a, b) => a.start - b.start || b.end - a.end);

    const edges = new Set([0, text.length]);
    for (const { start, end } of spans) edges.add(start).add(end);
    const points = [...edges].sort((a, b) => a - b);

    return points.slice(0, -1).map((start, i) => {
      const end = points[i + 1];
      const covers = spans.filter((span) => span.start <= start && span.end >= end);
      return {
        text: text.slice(start, end),
        opens: covers.filter((span) => span.start === start),
        covers,
        closes: covers.filter((span) => span.end === end).reverse(),
      };
    });
  }

  return { segmentText };
});
