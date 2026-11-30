/*
 * Phish Lens rule engine.
 *
 * The same file runs in the browser (window.PhishLensEngine) and in Node
 * (require). It makes no network calls and stores nothing. All linguistic
 * content (lexicons, weights, explanations) lives in rules/rules_vX.json.
 */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.PhishLensEngine = factory();
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const LEVELS = ["Low", "Medium", "High", "Uncertain"];
  const MATCH_TYPES = ["phrase", "imperative", "density", "greeting_name", "absence"];

  // ---------------------------------------------------------------------------
  // Templates: phrases that linguists can write without regular expressions
  // ---------------------------------------------------------------------------

  // Letters and digits used in English text, including accented Latin letters.
  // A narrow class keeps the first analysis fast.
  const WORD_CHARS = "a-z0-9\\u00C0-\\u024F";
  const WORD = "[" + WORD_CHARS + "]+(?:['&-][" + WORD_CHARS + "]+)*";
  // One space, or a single line break. A blank line always ends a phrase.
  const SPACE = "(?:[^\\S\\n]+(?:\\n[^\\S\\n]*)?|\\n[^\\S\\n]*)";
  // Commas and similar marks may appear inside a phrase, but . ! ? may not.
  const SEPARATOR = "[,;:\"')\\]\\u2013\\u2014-]*" + SPACE;
  const URL_END = "\\S*[^\\s.,!?;:)\\]]";
  const LINK =
    "(?:\\[(?:link|url)\\]" +
    "|https?:\\/\\/" + URL_END +
    "|www\\." + URL_END +
    "|(?:[a-z0-9][a-z0-9-]{0,62}\\.){1,5}" +
    "(?:com|net|org|info|co|uk|us|gov|ly|me|io|top|xyz|site|online|app)" +
    "(?![" + WORD_CHARS + "_])(?:\\/" + URL_END + ")?)";
  const NUMBER =
    "(?:\\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve" +
    "|twenty[ -]four|twenty|thirty|forty[ -]eight)";

  const PLACEHOLDERS = {
    link: LINK,
    number: NUMBER,
    word: WORD,
    words: WORD + "(?:" + SEPARATOR + WORD + "){0,2}?",
  };
  // Optional words between two parts of a phrase, within one sentence.
  const GAPS = { "{near}": 4, "{gap}": 12 };

  const NOT_AFTER_WORD = "(?<![" + WORD_CHARS + "_])";
  const NOT_BEFORE_WORD = "(?![" + WORD_CHARS + "_])";

  function escapeRegex(text) {
    return text.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&");
  }

  function literalSource(phrase) {
    if (typeof phrase !== "string" || !phrase.trim()) {
      throw new Error("empty phrase in a word list");
    }
    if (/[{}]/.test(phrase)) {
      throw new Error(`slot value "${phrase}" cannot contain a {placeholder}`);
    }
    return phrase.trim().split(/\s+/).map(escapeRegex).join(SEPARATOR);
  }

  function tokenSource(token, slots, template) {
    return token
      .split(/(\{[a-z_]+\})/)
      .filter(Boolean)
      .map((part) => {
        const match = /^\{([a-z_]+)\}$/.exec(part);
        if (!match) {
          if (/[{}]/.test(part)) throw new Error(`malformed placeholder in "${template}"`);
          return escapeRegex(part);
        }
        const name = match[1];
        if (Object.hasOwn(PLACEHOLDERS, name)) return `(?:${PLACEHOLDERS[name]})`;
        const values = Object.hasOwn(slots, name) ? slots[name] : null;
        if (!Array.isArray(values) || values.length === 0) {
          throw new Error(`unknown or empty placeholder {${name}} in "${template}"`);
        }
        const longestFirst = [...values].sort((a, b) => b.length - a.length);
        return `(?:${longestFirst.map(literalSource).join("|")})`;
      })
      .join("");
  }

  function compileTemplate(template, slots = {}) {
    if (typeof template !== "string" || !template.trim()) {
      throw new Error("empty phrase or pattern");
    }
    const tokens = template.trim().split(/\s+/);
    let source = "";
    tokens.forEach((token, i) => {
      if (Object.hasOwn(GAPS, token)) {
        const atEdge = i === 0 || i === tokens.length - 1;
        if (atEdge || Object.hasOwn(GAPS, tokens[i - 1])) {
          throw new Error(`${token} must be between two words in "${template}"`);
        }
        source += `(?:\\S{0,200}[^\\s.!?]${SPACE}){0,${GAPS[token]}}?`;
        return;
      }
      source += tokenSource(token, slots, template);
      if (i < tokens.length - 1) source += SEPARATOR;
    });
    return new RegExp(NOT_AFTER_WORD + source + NOT_BEFORE_WORD, "gi");
  }

  // ---------------------------------------------------------------------------
  // Text preparation
  // ---------------------------------------------------------------------------

  // Every replacement keeps the same length, so match positions are also valid
  // in the original message.
  function normalize(text) {
    return text
      .replace(/[\u2018\u2019\u02BC]/g, "'")
      .replace(/[\u201C\u201D]/g, '"')
      .replace(/[\u00A0\u202F\r]/g, " ");
  }

  function findSpans(regexes, text) {
    const spans = [];
    for (const regex of regexes) {
      for (const match of text.matchAll(regex)) {
        if (match[0]) spans.push({ start: match.index, end: match.index + match[0].length });
      }
    }
    return spans;
  }

  function contains(outer, inner) {
    return outer.start <= inner.start && inner.end <= outer.end;
  }

  function mergeSpans(spans) {
    const merged = [];
    for (const span of [...spans].sort((a, b) => a.start - b.start || b.end - a.end)) {
      const last = merged[merged.length - 1];
      if (last && span.start < last.end) last.end = Math.max(last.end, span.end);
      else merged.push({ ...span });
    }
    return merged;
  }

  const LINK_REGEX = new RegExp(NOT_AFTER_WORD + LINK, "gi");
  const TOKEN_REGEX = new RegExp(`(?<link>${NOT_AFTER_WORD}${LINK})|${WORD}`, "gi");

  function tokenize(text) {
    return [...text.matchAll(TOKEN_REGEX)].map((match) => ({
      lower: match[0].toLowerCase(),
      isLink: Boolean(match.groups.link),
      start: match.index,
      end: match.index + match[0].length,
    }));
  }

  // Split tokens into clauses. Each clause records the boundary before it.
  function splitClauses(tokens, text) {
    const clauses = [];
    tokens.forEach((token, i) => {
      const between = i === 0 ? "" : text.slice(tokens[i - 1].end, token.start);
      let boundary = null;
      if (i === 0 || /[.!?\n\u2026\u2022]/.test(between)) boundary = "sentence";
      else if (/[,;:()\u2013\u2014]|\s-+\s/.test(between)) boundary = "clause";
      if (boundary) clauses.push({ boundary, tokens: [token] });
      else clauses[clauses.length - 1].tokens.push(token);
    });
    return clauses;
  }

  // ---------------------------------------------------------------------------
  // Matchers: each returns null (no match) or a list of text spans
  // ---------------------------------------------------------------------------

  function spansOrNull(spans) {
    return spans.length ? mergeSpans(spans) : null;
  }

  function matchPhrase(rule, context) {
    const exceptions = findSpans(rule.exceptionRegexes, context.text);
    const spans = findSpans(rule.regexes, context.text).filter((span) => {
      // Words inside a URL are not part of the message's language.
      const insideLink = context.links.some(
        (link) => contains(link, span) && !contains(span, link)
      );
      return !insideLink && !exceptions.some((exception) => contains(exception, span));
    });
    return spansOrNull(spans);
  }

  /*
   * Decide whether a listed verb is used as an imperative.
   * 1. The caller has already checked its position in the clause.
   * 2. A typical verb complement ("your", "the", a link, a number) confirms it.
   * 3. A following adjective or past form, or noun + finite verb, suggests a
   *    noun phrase instead ("Update available", "Call charges may apply").
   * 4. Otherwise, compromise.js must tag the word as a verb.
   */
  function isImperative(clause, index, verbLength, rule, context, nlp) {
    const { tokens } = clause;
    const next = tokens[index + verbLength];
    if (!next) {
      const rest = context.text.slice(tokens[index + verbLength - 1].end);
      if (/^\s*[:,]/.test(rest)) return false; // Heading or list item: "Update: ..."
    } else if (next.isLink || /^\d/.test(next.lower) || rule.complementSet.has(next.lower)) {
      return true;
    }

    const fragment = context.text.slice(tokens[index].start, tokens[tokens.length - 1].end);
    const terms = nlp(fragment)
      .json()
      .flatMap((sentence) => sentence.terms)
      .filter((term) => term.text);
    const hasTag = (position, ...tags) =>
      tags.some((tag) => (terms[position]?.tags || []).includes(tag));

    if (next && hasTag(verbLength, "Adjective", "PastTense")) return false;
    if (
      next &&
      hasTag(verbLength, "Noun") &&
      hasTag(verbLength + 1, "Modal", "Copula", "Auxiliary", "PastTense")
    ) {
      return false;
    }
    return hasTag(0, "Verb");
  }

  function matchImperative(rule, context, nlp) {
    const spans = [];
    const tryAt = (clause, index) => {
      const verb = rule.verbs.find((words) =>
        words.every((word, offset) => clause.tokens[index + offset]?.lower === word)
      );
      if (!verb || !isImperative(clause, index, verb.length, rule, context, nlp)) return false;
      spans.push({
        start: clause.tokens[index].start,
        end: clause.tokens[index + verb.length - 1].end,
      });
      return true;
    };

    let sentenceHasImperative = false;
    for (const clause of splitClauses(context.tokens, context.text)) {
      const { tokens } = clause;
      const isCoordinator = (i) => i < tokens.length && rule.coordinatorSet.has(tokens[i].lower);
      const skipLeadIns = (i) => {
        while (i < tokens.length && rule.leadInSet.has(tokens[i].lower)) i += 1;
        return i;
      };
      if (clause.boundary === "sentence") sentenceHasImperative = false;

      // Clause-initial position, after optional words such as "please" or "and".
      let start = skipLeadIns(0);
      const startsWithCoordinator = isCoordinator(start);
      if (startsWithCoordinator) start = skipLeadIns(start + 1);
      // In "We will check, and confirm ...", "confirm" is not an imperative.
      const allowed =
        !startsWithCoordinator || clause.boundary === "sentence" || sentenceHasImperative;
      if (allowed && tryAt(clause, start)) sentenceHasImperative = true;

      for (let i = start; i < tokens.length; i += 1) {
        // "To avoid this please verify ...": a politeness marker can introduce one.
        const afterPoliteness = rule.politenessSet.has(tokens[i].lower);
        // "Click here and confirm ...": coordinated with an earlier imperative.
        const afterCoordinator = sentenceHasImperative && isCoordinator(i);
        if ((afterPoliteness || afterCoordinator) && tryAt(clause, skipLeadIns(i + 1))) {
          sentenceHasImperative = true;
        }
      }
    }
    return spansOrNull(spans);
  }

  function matchDensity(rule, context) {
    const words = context.tokens.filter((token) => !token.isLink);
    const hits = words.filter((token) => rule.wordSet.has(token.lower));
    if (hits.length < rule.min_count || hits.length / words.length < rule.min_ratio) return null;
    return hits.map(({ start, end }) => ({ start, end }));
  }

  function matchGreetingName(rule, context) {
    const { text } = context;
    const spans = [];
    for (const greeting of findSpans(rule.regexes, text)) {
      const lineStart = text.lastIndexOf("\n", greeting.start - 1) + 1;
      if (greeting.start > 0 && text.slice(lineStart, greeting.start).trim()) continue;

      const rest = text.slice(greeting.end);
      const indent = /^[^\S\n]+/.exec(rest)?.[0].length || 0;
      if (!indent) continue;
      const candidate = rest.slice(indent);
      const placeholder = rule.name_placeholders.find((value) =>
        candidate.toLowerCase().startsWith(value.toLowerCase())
      );
      if (placeholder) {
        spans.push({ start: greeting.start, end: greeting.end + indent + placeholder.length });
        continue;
      }
      // One to three capitalized words, followed by punctuation or a line end.
      const name =
        /^\p{Lu}[\p{L}'-]*(?:[^\S\n]+\p{Lu}[\p{L}'-]*){0,2}(?=[^\S\n]*(?:[,.!:;\u2013\u2014-]|\n|$))/u.exec(
          candidate
        )?.[0];
      if (!name) continue;
      if (name.toLowerCase().split(/\s+/).some((word) => rule.excludedSet.has(word))) continue;
      spans.push({ start: greeting.start, end: greeting.end + indent + name.length });
    }
    return spansOrNull(spans);
  }

  // ---------------------------------------------------------------------------
  // Rule preparation and validation
  // ---------------------------------------------------------------------------

  function lowerSet(values) {
    return new Set((values || []).map((value) => value.toLowerCase()));
  }

  function compileRule(rule) {
    const slots = rule.slots || {};
    const compileAll = (templates) => (templates || []).map((t) => compileTemplate(t, slots));
    const compiled = {
      ...rule,
      exceptionRegexes: compileAll(rule.exceptions),
      unlessRegexes: compileAll(rule.unless_terms),
    };
    if (rule.match_type === "phrase") {
      compiled.regexes = compileAll([...(rule.lexicon || []), ...(rule.patterns || [])]);
    } else if (rule.match_type === "imperative") {
      compiled.verbs = rule.lexicon
        .map((verb) => verb.toLowerCase().trim().split(/\s+/))
        .sort((a, b) => b.length - a.length);
      compiled.leadInSet = lowerSet([...rule.lead_ins, ...rule.politeness_markers]);
      compiled.politenessSet = lowerSet(rule.politeness_markers);
      compiled.coordinatorSet = lowerSet(rule.coordinators);
      compiled.complementSet = lowerSet(rule.complement_starters);
    } else if (rule.match_type === "density") {
      compiled.wordSet = lowerSet(rule.lexicon);
    } else if (rule.match_type === "greeting_name") {
      compiled.regexes = compileAll(rule.lexicon);
      compiled.excludedSet = lowerSet(rule.excluded_names);
    }
    return compiled;
  }

  const REQUIRED_LISTS = {
    phrase: [],
    imperative: [
      "lexicon",
      "lead_ins",
      "politeness_markers",
      "coordinators",
      "complement_starters",
    ],
    density: ["lexicon"],
    greeting_name: ["lexicon", "excluded_names", "name_placeholders"],
    absence: ["absent_rules"],
  };
  const OPTIONAL_LISTS = ["lexicon", "patterns", "exceptions", "unless_terms"];

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function isText(value) {
    return typeof value === "string" && value.trim() !== "";
  }

  function isTextList(value) {
    return Array.isArray(value) && value.every(isText);
  }

  /** Return a list of readable problems. An empty list means the file is valid. */
  function validateRules(ruleset) {
    const errors = [];
    if (!isObject(ruleset)) return ["The rule file must contain one JSON object."];

    for (const key of ["categories", "labels", "scoring", "safe_actions"]) {
      if (!isObject(ruleset[key])) errors.push(`Missing or invalid section "${key}".`);
    }
    if (!isText(ruleset.version)) errors.push('Missing "version".');
    if (!Array.isArray(ruleset.rules) || ruleset.rules.length === 0) {
      errors.push('"rules" must be a list with at least one rule.');
    }
    if (errors.length) return errors;

    const { categories, labels, scoring, safe_actions: actions, rules } = ruleset;
    for (const [label, info] of Object.entries(labels)) {
      if (!isObject(info) || !Object.hasOwn(categories, info.category)) {
        errors.push(`Label "${label}" has an unknown category.`);
      }
    }

    const { medium, high, max_protection: maxProtection } = scoring;
    if (![medium, high, maxProtection].every(Number.isFinite)) {
      errors.push("Scoring needs numbers for medium, high, and max_protection.");
    } else if (!(medium > 0 && high > medium && maxProtection >= 0)) {
      errors.push("Scoring must satisfy 0 < medium < high and max_protection >= 0.");
    }

    const byId = new Map();
    rules.forEach((rule, i) => {
      const name = isObject(rule) && isText(rule.id) ? `Rule ${rule.id}` : `Rule #${i + 1}`;
      if (!isObject(rule)) {
        errors.push(`${name} must be an object.`);
        return;
      }
      for (const key of ["id", "linguistic_concept", "explanation", "example"]) {
        if (!isText(rule[key])) errors.push(`${name}: missing "${key}".`);
      }
      if (byId.has(rule.id)) errors.push(`${name}: this id is used more than once.`);
      byId.set(rule.id, rule);

      if (!Object.hasOwn(labels, rule.label)) {
        errors.push(`${name}: unknown label "${rule.label}".`);
      } else if (labels[rule.label]?.category !== rule.category) {
        errors.push(`${name}: category does not match label "${rule.label}".`);
      }
      if (!Number.isFinite(rule.weight)) {
        errors.push(`${name}: weight must be a number.`);
      } else if (rule.category === "protective" ? rule.weight > 0 : rule.weight < 0) {
        errors.push(`${name}: protective weights must be <= 0 and all others >= 0.`);
      }
      if (!MATCH_TYPES.includes(rule.match_type)) {
        errors.push(`${name}: unknown match_type "${rule.match_type}".`);
        return;
      }

      const before = errors.length;
      for (const key of REQUIRED_LISTS[rule.match_type]) {
        if (!isTextList(rule[key]) || rule[key].length === 0) {
          errors.push(`${name}: "${key}" must be a non-empty list of text.`);
        }
      }
      for (const key of OPTIONAL_LISTS) {
        if (rule[key] !== undefined && !isTextList(rule[key])) {
          errors.push(`${name}: "${key}" must be a list of text.`);
        }
      }
      if (rule.slots !== undefined) {
        if (!isObject(rule.slots) || !Object.values(rule.slots).every(isTextList)) {
          errors.push(`${name}: every slot must be a list of text.`);
        }
      }
      if (rule.match_type === "phrase" && !rule.lexicon?.length && !rule.patterns?.length) {
        errors.push(`${name}: add at least one entry to "lexicon" or "patterns".`);
      }
      if (
        rule.match_type === "density" &&
        !(rule.min_count >= 1 && rule.min_ratio > 0 && rule.min_ratio <= 1)
      ) {
        errors.push(`${name}: use min_count >= 1 and a min_ratio between 0 and 1.`);
      }
      if (errors.length > before) return;
      try {
        compileRule(rule);
      } catch (error) {
        errors.push(`${name}: ${error.message}.`);
      }
    });

    for (const rule of rules) {
      if (rule?.match_type !== "absence" || !Array.isArray(rule.absent_rules)) continue;
      for (const id of rule.absent_rules) {
        if (!byId.has(id)) {
          errors.push(`Rule ${rule.id}: absent_rules lists unknown rule "${id}".`);
        } else if (byId.get(id).match_type === "absence") {
          errors.push(`Rule ${rule.id}: absent_rules cannot list another absence rule.`);
        }
      }
    }

    for (const level of LEVELS) {
      if (!isText(actions.by_level?.[level])) {
        errors.push(`safe_actions.by_level needs text for "${level}".`);
      }
    }
    if (!Array.isArray(actions.priority)) {
      errors.push("safe_actions.priority must be a list.");
    } else {
      actions.priority.forEach((entry, i) => {
        if (!isObject(entry) || !isTextList(entry.when) || !isText(entry.action)) {
          errors.push(`safe_actions.priority #${i + 1} needs "when" and "action".`);
          return;
        }
        for (const key of entry.when) {
          if (!byId.has(key) && !Object.hasOwn(labels, key)) {
            errors.push(`safe_actions.priority #${i + 1}: unknown rule or label "${key}".`);
          }
        }
      });
    }
    return errors;
  }

  // ---------------------------------------------------------------------------
  // Scoring
  // ---------------------------------------------------------------------------

  /*
   * Each rule counts once, however many phrases it matches.
   *   net = risk - protection (protection is capped)
   *   Uncertain: risk alone reaches Medium, and protection lowers but does not
   *   fully cancel it.
   */
  function scoreFindings(findings, scoring) {
    let risk = 0;
    let rawProtection = 0;
    for (const { weight } of findings) {
      if (weight > 0) risk += weight;
      else rawProtection -= weight;
    }
    const protection = Math.min(rawProtection, scoring.max_protection);
    const net = risk - protection;

    let level = "Low";
    let reason = `The net score is below the Medium threshold (${scoring.medium}).`;
    if (net >= scoring.high) {
      level = "High";
      reason = `The net score reaches the High threshold (${scoring.high}).`;
    } else if (net >= scoring.medium) {
      level = "Medium";
      reason = `The net score reaches the Medium threshold (${scoring.medium}).`;
    } else if (risk >= scoring.medium && net > 0) {
      level = "Uncertain";
      reason =
        "The signals conflict: risk alone reaches Medium, but protective signals " +
        "only partly offset it.";
    } else if (risk >= scoring.medium) {
      reason = "Protective signals fully offset the risk signals.";
    }
    return {
      level,
      level_reason: `Risk ${risk} - protection ${protection} = ${net}. ${reason}`,
      score: { risk, protection, net },
    };
  }

  function chooseSafeAction(level, labels, findings, actions) {
    if (level !== "Low") {
      const fired = new Set(findings.map((finding) => finding.rule_id));
      const entry = actions.priority.find(({ when }) =>
        when.some((key) => fired.has(key) || labels[key] === 1)
      );
      if (entry) return entry.action;
    }
    return actions.by_level[level];
  }

  // ---------------------------------------------------------------------------
  // Public API
  // ---------------------------------------------------------------------------

  /**
   * @param {object} ruleset Parsed contents of rules/rules_vX.json
   * @param {Function} nlp   compromise.js
   */
  function createEngine(ruleset, nlp) {
    if (typeof nlp !== "function") throw new TypeError("compromise.js (nlp) is required.");
    const errors = validateRules(ruleset);
    if (errors.length) throw new Error(`Invalid rule file:\n- ${errors.join("\n- ")}`);
    const rules = ruleset.rules.map(compileRule);

    const matchers = {
      phrase: matchPhrase,
      imperative: matchImperative,
      density: matchDensity,
      greeting_name: matchGreetingName,
    };

    function analyze(message) {
      if (typeof message !== "string") throw new TypeError("The message must be text.");
      const labels = Object.fromEntries(Object.keys(ruleset.labels).map((key) => [key, 0]));
      if (!message.trim()) {
        return {
          rules_version: ruleset.version,
          level: null,
          level_reason: "There is no text to analyze.",
          score: { risk: 0, protection: 0, net: 0 },
          labels,
          findings: [],
          safe_action: null,
        };
      }

      const text = normalize(message);
      const context = {
        text,
        tokens: tokenize(text),
        links: findSpans([LINK_REGEX], text),
      };
      const isBlocked = (rule) => findSpans(rule.unlessRegexes, text).length > 0;

      // Absence rules depend on the other rules, so they run last.
      const spansById = new Map();
      for (const rule of rules) {
        if (rule.match_type === "absence" || isBlocked(rule)) continue;
        const spans = matchers[rule.match_type](rule, context, nlp);
        if (spans) spansById.set(rule.id, spans);
      }
      const firedBeforeAbsence = new Set(spansById.keys());
      for (const rule of rules) {
        if (rule.match_type !== "absence" || isBlocked(rule)) continue;
        if (!rule.absent_rules.some((id) => firedBeforeAbsence.has(id))) {
          spansById.set(rule.id, []);
        }
      }

      const findings = rules
        .filter((rule) => spansById.has(rule.id))
        .map((rule) => {
          const spans = spansById.get(rule.id);
          labels[rule.label] = 1;
          return {
            rule_id: rule.id,
            category: rule.category,
            label: rule.label,
            linguistic_concept: rule.linguistic_concept,
            explanation: rule.explanation,
            weight: rule.weight,
            scope: spans.length ? "phrase" : "message",
            matches: spans.map(({ start, end }) => ({
              start,
              end,
              text: message.slice(start, end),
            })),
          };
        });

      const result = scoreFindings(findings, ruleset.scoring);
      return {
        rules_version: ruleset.version,
        ...result,
        labels,
        findings,
        safe_action: chooseSafeAction(result.level, labels, findings, ruleset.safe_actions),
      };
    }

    return { version: ruleset.version, analyze };
  }

  return { createEngine, validateRules, LEVELS };
});
