/*
 * Phish Lens page. It loads this site's own JSON files, runs the rule engine in
 * the browser, and shows the result. The message is never sent or stored.
 * All text is added with textContent, so a message cannot add HTML or links.
 */
(function () {
  "use strict";

  const LEVEL_NAMES = {
    Low: "Low risk",
    Medium: "Medium risk",
    High: "High risk",
    Uncertain: "Uncertain",
  };
  const MAX_QUOTES = 3;

  const byId = (id) => document.getElementById(id);
  const page = {
    form: byId("message-form"),
    example: byId("example"),
    message: byId("message"),
    check: byId("check"),
    clear: byId("clear"),
    status: byId("form-status"),
    announcer: byId("announcer"),
    result: byId("result"),
    version: byId("rules-version"),
    views: [...document.querySelectorAll('input[name="view"]')],
  };
  const emptyResult = page.result.firstElementChild.cloneNode(true);

  let ruleset = null;
  let engine = null;
  let examples = [];
  let current = null; // { text, analysis } for the result on the page

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  async function loadJson(path) {
    const response = await fetch(path, { cache: "no-cache" });
    if (!response.ok) throw new Error(`${path} returned ${response.status}`);
    return response.json();
  }

  function selectedView() {
    return page.views.find((input) => input.checked).value;
  }

  // --- Result ---------------------------------------------------------------

  function labelName(label) {
    const info = ruleset.labels[label];
    return info.short || info.name;
  }

  function renderAnnotatedMessage(text, findings) {
    const message = element("p", "annotated");
    message.translate = false;
    for (const segment of PhishLensAnnotate.segmentText(text, findings)) {
      for (const span of segment.opens) {
        const bracket = element("span", "bracket", "[");
        bracket.dataset.category = span.category;
        bracket.setAttribute("aria-hidden", "true");
        message.append(bracket);
      }

      // Each overlapping feature adds its own underline below the text.
      let node = document.createTextNode(segment.text);
      [...segment.covers].reverse().forEach((span, depth) => {
        const mark = element("span", "mark");
        mark.dataset.category = span.category;
        mark.style.setProperty("--depth", depth);
        mark.append(node);
        node = mark;
      });
      message.append(node);

      for (const span of segment.closes) {
        const bracket = element("span", "bracket", "]");
        bracket.dataset.category = span.category;
        bracket.setAttribute("aria-hidden", "true");
        const gloss = element("a", "gloss", labelName(span.label));
        gloss.dataset.category = span.category;
        gloss.href = `#note-${span.rule_id}`;
        message.append(bracket, gloss);
      }
    }
    return message;
  }

  function quotedPhrases(finding) {
    if (finding.scope === "message") return "Whole message";
    const unique = new Map();
    for (const match of finding.matches) {
      const phrase = match.text.replace(/\s+/g, " ");
      const key = phrase.toLowerCase();
      if (!unique.has(key)) unique.set(key, phrase);
    }
    const phrases = [...unique.values()];
    const shown = phrases.slice(0, MAX_QUOTES).map((phrase) => `“${phrase}”`);
    const hidden = phrases.length - shown.length;
    return shown.join(", ") + (hidden > 0 ? `, and ${hidden} more` : "");
  }

  function weightText(weight) {
    if (weight === 0) return "Does not change the score";
    const points = Math.abs(weight) === 1 ? "point" : "points";
    return weight > 0
      ? `Adds ${weight} risk ${points}`
      : `Adds ${-weight} protection ${points}`;
  }

  function renderNote(finding) {
    const note = element("li", "note");
    note.id = `note-${finding.rule_id}`;
    note.tabIndex = -1;
    const phrases = element("p", "note-phrases", quotedPhrases(finding));
    if (finding.scope !== "message") phrases.translate = false;
    note.append(
      phrases,
      element("p", "note-concept", finding.linguistic_concept),
      element("p", "note-explanation", finding.explanation),
      element("p", "note-weight", weightText(finding.weight))
    );
    return note;
  }

  function renderNotes(findings) {
    const notes = element("div", "notes");
    for (const [category, info] of Object.entries(ruleset.categories)) {
      const group = findings.filter((finding) => finding.category === category);
      if (!group.length) continue;
      const section = element("section", "note-group");
      section.dataset.category = category;
      const list = element("ul");
      list.append(...group.map(renderNote));
      section.append(element("h4", "", info.name), list);
      notes.append(section);
    }
    return notes;
  }

  function renderResult() {
    if (!current) {
      page.result.replaceChildren(emptyResult.cloneNode(true));
      return;
    }
    const { text, analysis } = current;
    const level = element("p", "level", LEVEL_NAMES[analysis.level]);
    level.dataset.level = analysis.level;

    // "Label only" shows nothing except the risk level.
    if (selectedView() === "label") {
      page.result.replaceChildren(level);
      return;
    }

    const action = element("section", "safe-action");
    action.append(element("h3", "", "What to do"), element("p", "", analysis.safe_action));

    const wording = element("section", "wording");
    wording.append(
      element("h3", "", "How the message is worded"),
      renderAnnotatedMessage(text, analysis.findings)
    );

    const reasons = element("section", "reasons");
    reasons.append(element("h3", "", "What each phrase does"));
    if (analysis.findings.length) reasons.append(renderNotes(analysis.findings));
    else reasons.append(element("p", "", "No language patterns from the rules were found."));

    const score = element("details", "score");
    score.append(
      element("summary", "", "How the risk level was calculated"),
      element("p", "", analysis.level_reason)
    );

    page.result.replaceChildren(level, action, wording, reasons, score);
  }

  function showResult(text, analysis) {
    current = { text, analysis };
    page.status.textContent = "";
    renderResult();
    page.announcer.textContent = `Result: ${LEVEL_NAMES[analysis.level]}`;
    // On narrow screens, the result is below the form.
    if (window.matchMedia("(max-width: 59.99rem)").matches) {
      page.result.scrollIntoView({ block: "start" });
    }
  }

  function clearResult() {
    current = null;
    page.announcer.textContent = "";
    renderResult();
  }

  // --- Form -----------------------------------------------------------------

  function checkMessage(event) {
    event.preventDefault();
    if (!engine) return;
    const text = page.message.value;
    if (!text.trim()) {
      clearResult();
      page.status.textContent = "Paste a message first.";
      page.message.focus();
      return;
    }
    try {
      showResult(text, engine.analyze(text));
    } catch (error) {
      console.error(error);
      clearResult();
      page.status.textContent = "This message could not be checked. Reload the page and try again.";
    }
  }

  function chooseExample() {
    const example = examples[Number(page.example.value)];
    if (page.example.value === "" || !example) return;
    page.message.value = example.text;
    showResult(example.text, example.result);
  }

  function messageChanged() {
    page.example.value = "";
    page.status.textContent =
      current && page.message.value !== current.text
        ? "You changed the message. Check it again to update the result."
        : "";
  }

  function clearForm() {
    page.message.value = "";
    page.example.value = "";
    page.status.textContent = "";
    clearResult();
    page.message.focus();
  }

  // --- Start ----------------------------------------------------------------

  async function loadExamples() {
    const data = await loadJson("examples.json");
    // Results from another rule version would not match the live engine.
    if (data.rules_version !== ruleset.version) {
      throw new Error("examples.json was built with a different rule version");
    }
    examples = data.examples;
    if (!examples.length) return;
    const options = examples.map((example, i) => {
      const preview = example.text.replace(/\s+/g, " ").trim();
      const shortened = preview.length > 45 ? `${preview.slice(0, 45)}…` : preview;
      const option = element("option", "", `${i + 1}. ${shortened}`);
      option.value = String(i);
      return option;
    });
    const prompt = element("option", "", "Select an example");
    prompt.value = "";
    page.example.replaceChildren(prompt, ...options);
    page.example.disabled = false;
  }

  async function start() {
    const requestedView = new URLSearchParams(window.location.search).get("view");
    const viewInput = page.views.find((input) => input.value === requestedView);
    if (viewInput) viewInput.checked = true;

    page.form.addEventListener("submit", checkMessage);
    page.example.addEventListener("change", chooseExample);
    page.message.addEventListener("input", messageChanged);
    page.clear.addEventListener("click", clearForm);
    for (const input of page.views) input.addEventListener("change", renderResult);

    try {
      const { rules_version: version } = await loadJson("config.json");
      if (!/^v\d+$/.test(version)) throw new Error("config.json needs a rules_version like v1");
      ruleset = await loadJson(`../rules/rules_${version}.json`);
      engine = PhishLensEngine.createEngine(ruleset, window.nlp);
      // The first analysis is slower, so run neutral phrases before the user
      // needs a result. The second phrase covers text with special characters.
      engine.analyze("Please check this");
      engine.analyze("Please check this – thanks");
    } catch (error) {
      console.error(error);
      engine = null;
      page.status.textContent =
        "The rules could not be loaded. If you opened this file directly, start the " +
        "local web server described in the README. Otherwise, reload the page.";
      return;
    }
    page.version.textContent = `Rules: ${ruleset.version}${
      /^draft\b/i.test(ruleset.status || "") ? " (draft)" : ""
    }`;
    page.check.disabled = false;

    try {
      await loadExamples();
    } catch (error) {
      // Examples are optional. Pasting a message still works without them.
      console.error(error);
      examples = [];
      page.example.options[0].textContent = "Examples could not be loaded";
    }
  }

  start();
})();
