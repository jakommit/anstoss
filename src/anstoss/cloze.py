"""The question as a sentence with gaps: every gap is a button that opens a list of choices right below it.

The sentence is drawn in the browser and reports the whole question as URL parameters (see questions.to_params),
so that Python checks it with the same code as a shared link. Texts and options come translated from the app.
Colours and fonts come from the page's CSS variables and font faces, so the sentence follows the theme.
"""

from __future__ import annotations

from collections.abc import Mapping

import streamlit as st

CSS = """
:host { display: block; }
* { box-sizing: border-box; }
.root { position: relative; color: var(--text); }
/* Before the answer: alone in the middle of the page */
.ask { min-height: calc(100vh - 14rem); display: flex; flex-direction: column; justify-content: center; align-items: flex-start; }
.ask :is(.sentences, .details) { max-width: 900px; }
.sentence { margin: 0; font: 600 clamp(1.45rem, 4.2vw, 2.45rem)/1.75 Poppins, sans-serif; letter-spacing: -.01em; }
.sentence + .sentence { margin-top: .2em; }
.small { font-size: clamp(1.1rem, 2.6vw, 1.5rem); line-height: 1.85; }
/* After it: a header above the answer */
.header .sentence { font-size: clamp(1.25rem, 3vw, 1.9rem); }
.header .small { font-size: clamp(1rem, 2.2vw, 1.2rem); }
/* Period and minimum: needed less often, so quieter and set apart */
.details { margin-top: 1.6rem; }
.details .sentence { font: 400 clamp(.95rem, 2vw, 1.1rem)/2 Poppins, sans-serif; color: var(--text-secondary); }
.details .gap { color: var(--text); }
.header .details { margin-top: 1rem; }
.actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 2.2rem; }
.header .actions { margin-top: 1rem; }
.submit, .add { height: 52px; padding: 0 28px; border-radius: 14px; background: var(--text); color: var(--card);
  font: 600 1.1rem Poppins, sans-serif; }
.add { background: var(--control); color: var(--text); font-weight: 500; }
.header .add { height: 40px; padding: 0 16px; border-radius: 12px; font-size: .95rem; }
.submit:hover { opacity: .85; }
.add:hover, .add[aria-expanded="true"] { background: var(--control-hover); }
:is(.submit, .add):focus-visible { outline: 2px solid var(--text); outline-offset: 3px; }
.hint { margin-top: 1.2rem; max-width: 34rem; font: 400 .9rem/1.4 "Barlow Semi Condensed", sans-serif; color: var(--text-secondary); }
.nowrap { white-space: nowrap; }
button { font: inherit; color: inherit; border: none; cursor: pointer; background: none; padding: 0; }
/* A box of its own height, so that the line height leaves room between the rows */
.gap { display: inline-block; max-width: calc(100% - 1em); white-space: normal; text-align: inherit; padding: .1em .32em; margin: 0 .04em; border-radius: .3em; line-height: 1.2;
  vertical-align: baseline; background: var(--control); transition: background .12s; }
.gap:hover, .gap[aria-expanded="true"] { background: var(--control-hover); }
.gap:focus-visible, .remove:focus-visible, .menu :focus-visible { outline: 2px solid var(--text); outline-offset: 2px; }
input.gap { width: calc(var(--digits) * .68em + .7em); height: 1.4em; padding-block: 0; text-align: center; border: none; appearance: textfield;
  -moz-appearance: textfield; font: inherit; color: inherit; }
input.gap::-webkit-inner-spin-button, input.gap::-webkit-outer-spin-button { appearance: none; margin: 0; }
.remove { display: inline-flex; align-items: center; justify-content: center; width: 1.1em; height: 1.1em;
  margin: 0 .15em; vertical-align: .05em; border-radius: 50%; font-size: .62em; color: var(--text-secondary); }
.remove:hover { background: var(--control); color: var(--text); }
/* The choices of a gap: a panel of tiles like the club and league picker */
.menu { position: absolute; z-index: 1000; width: min(380px, 100%); max-height: min(560px, 70vh); display: flex;
  flex-direction: column; gap: 12px; padding: 14px; border-radius: 20px; background: var(--card);
  box-shadow: 0 0 0 1px var(--grid), 0 18px 48px rgba(0, 0, 0, .22); font: 400 1rem/1.3 "Barlow Semi Condensed", sans-serif;
  transform-origin: top left; animation: open .16s ease-out; }
.menu.wide { width: min(720px, 100%); }
@keyframes open { from { opacity: 0; transform: translateY(-6px) scale(.98); } }
@media (prefers-reduced-motion: reduce) { .menu { animation: none; } }
.menu input { width: 100%; height: 44px; flex: none; padding: 0 14px; border: none; border-radius: 12px; font: inherit; color: inherit;
  background: var(--control); }
.menu input::placeholder { color: var(--text-secondary); opacity: 1; }
.menu input:focus-visible { outline: 2px solid var(--text); outline-offset: -2px; }
.options { overflow-y: auto; overscroll-behavior: contain; margin: 0 -6px; padding: 2px 6px 6px; }
.tiles { display: grid; grid-template-columns: 1fr; gap: 8px; }
.wide .tiles { grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); }
.option { display: flex; align-items: center; gap: 12px; width: 100%; min-height: 52px; padding: 8px 14px; text-align: left;
  border-radius: 12px; background: var(--card); box-shadow: inset 0 0 0 1px var(--grid); font-size: 1.1rem; line-height: 1.2;
  transition: background .12s; }
@media (hover: hover) { .option:hover { background: var(--control); } }
.option[aria-checked="true"], .option[aria-selected="true"] { font-weight: 600; box-shadow: inset 0 0 0 2px var(--text); }
.option img { flex: none; width: 36px; height: 36px; object-fit: contain; }
.option img[src$="#invert"] { filter: invert(1); }
.option .note { display: block; margin-top: 2px; font-size: .85rem; font-weight: 400; color: var(--text-secondary); }
.title { margin: 14px 0 8px; font-size: .9rem; color: var(--text-secondary); }
.title:first-child { margin-top: 2px; }
.empty { padding: 24px 10px; text-align: center; color: var(--text-secondary); }
@media (max-width: 640px) { .wide .tiles { grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); } }
.done { height: 44px; flex: none; border-radius: 12px; background: var(--control); font-weight: 600; }
.done:hover { background: var(--control-hover); }
"""

JS = """
export default function ({ data, parentElement, setTriggerValue }) {
  const root = parentElement.querySelector(".root") || Object.assign(document.createElement("div"), { className: "root" });
  if (!root.isConnected) parentElement.append(root);
  const t = data.texts;
  const q = structuredClone(data.question);
  const byKey = list => new Map(list.map(item => [item.key, item]));
  const subjects = byKey(data.subjects), measures = byKey(data.measures), conditions = byKey(data.conditions);
  const seasons = byKey(data.seasons), leagues = byKey(data.leagues);
  let menu = null;

  const params = () => ({
      rank: q.rank, measure: q.measure, calc: q.calc, order: q.order, min: String(q.min),
      leagues: q.leagues.join("-"), from: String(q.from), to: String(q.to),
      where: q.where.map(c => `${c.field}.${c.op}.${c.value}`).join("~"),
  });
  const send = () => {
    closeMenu();
    render();
    setTriggerValue("changed", params());
  };

  const closeMenu = () => {
    if (!menu) return;
    const { element, gap, onClose } = menu;
    menu = null;
    element.remove();
    gap.setAttribute("aria-expanded", "false");
    if (onClose) onClose();
  };

  // A list below the gap; `build` fills it and may return a function to call when it closes
  const openMenu = (gap, build) => {
    const same = menu && menu.gap === gap;
    closeMenu();
    if (same) return;
    const element = document.createElement("div");
    element.className = "menu";
    element.setAttribute("role", "dialog");
    root.append(element);
    menu = { element, gap, onClose: build(element) };
    gap.setAttribute("aria-expanded", "true");
    const box = root.getBoundingClientRect(), rect = gap.getClientRects()[gap.getClientRects().length - 1];
    const left = Math.max(0, Math.min(rect.left - box.left, box.width - element.offsetWidth));
    element.style.left = left + "px";
    element.style.top = rect.bottom - box.top + 6 + "px";
    const search = element.querySelector("input");
    if (search && matchMedia("(pointer: fine)").matches) search.focus();
    else element.querySelector("button")?.focus({ preventScroll: true });
  };

  const optionList = (element, items, isChosen, choose, searchable) => {
    // Long lists get a wide panel with several tiles per row
    if (items.length > 8) element.classList.add("wide");
    const list = document.createElement("div");
    list.className = "options";
    list.setAttribute("role", "listbox");
    const search = document.createElement("input");
    if (searchable) {
      search.type = "search";
      search.placeholder = t.search;
      search.setAttribute("aria-label", t.search);
      element.append(search);
    }
    element.append(list);
    const plain = text => text.toLowerCase().normalize("NFD").replace(/[\\u0300-\\u036f]/g, "");
    const fill = () => {
      const words = plain(search.value).split(/\\s+/).filter(Boolean);
      list.replaceChildren();
      let title = null, tiles = null;
      for (const item of items) {
        if (!words.every(word => plain(item.label + " " + (item.search || "")).includes(word))) continue;
        if (item.group && item.group !== title && !words.length) {
          title = item.group;
          tiles = null;
          list.append(Object.assign(document.createElement("div"), { className: "title", textContent: title }));
        }
        if (!tiles) list.append(tiles = Object.assign(document.createElement("div"), { className: "tiles" }));
        const option = document.createElement("button");
        option.type = "button";
        option.className = "option";
        option.setAttribute("role", "option");
        option.setAttribute("aria-selected", String(isChosen(item)));
        if (item.image) option.append(Object.assign(document.createElement("img"), { src: item.image, alt: "", loading: "lazy" }));
        const text = Object.assign(document.createElement("span"), { textContent: item.label });
        if (item.note) text.append(Object.assign(document.createElement("small"), { className: "note", textContent: item.note }));
        option.append(text);
        option.onclick = () => { choose(item); fill(); };
        tiles.append(option);
      }
      if (!list.children.length) list.append(Object.assign(document.createElement("div"), { className: "empty", textContent: t.empty }));
    };
    search.oninput = fill;
    search.onkeydown = event => { if (event.key === "Enter") list.querySelector(".option")?.click(); };
    fill();
    list.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
  };

  const gapButton = (label, build, extra = "") => {
    const gap = document.createElement("button");
    gap.type = "button";
    gap.className = "gap " + extra;
    gap.textContent = label;
    gap.setAttribute("aria-haspopup", "dialog");
    gap.setAttribute("aria-expanded", "false");
    gap.onclick = () => openMenu(gap, build);
    return gap;
  };

  // One choice from a list; the change is sent at once
  const choice = (label, items, current, apply) => gapButton(label, element => optionList(
    element, items, item => item.key === current, item => { apply(item.key); send(); }, items.length > 12));

  const numberGap = (value, low, high, apply) => {
    const input = document.createElement("input");
    input.type = "number";
    input.className = "gap";
    input.min = low;
    input.max = high;
    input.step = 1;
    input.value = value;
    input.setAttribute("aria-label", t.number);
    const size = () => input.style.setProperty("--digits", Math.max(1, String(input.value).length));
    size();
    input.oninput = size;
    input.onchange = () => {
      const number = Math.round(Number(input.value));
      if (!Number.isFinite(number) || input.value === "") { input.value = value; size(); return; }
      apply(Math.max(low, Math.min(high, number)));
      send();
    };
    input.onkeydown = event => { if (event.key === "Enter") input.blur(); };
    return input;
  };

  const defaultCondition = key => {
    const definition = conditions.get(key);
    return definition.kind === "choice" ? { field: key, op: "eq", value: definition.options[0].key } : { field: key, op: "ge", value: 1 };
  };

  // The template's {placeholders} become gaps, the rest stays text
  const sentence = (template, parts, className = "") => {
    const p = document.createElement("p");
    p.className = "sentence " + className;
    for (const piece of template.split(/(\\{\\w+\\})/)) {
      const name = piece.match(/^\\{(\\w+)\\}$/)?.[1];
      if (!name) p.append(piece);
      else if (parts[name]) p.append(...[parts[name]].flat());
    }
    // Leftover double spaces where an optional gap is missing
    for (const node of [...p.childNodes]) {
      if (node.nodeType !== 3) continue;
      node.textContent = node.textContent.replace(/ {2,}/g, " ");
      // Punctuation stays on the line of the gap before it
      const mark = node.textContent.match(/^\\s?[?.!,:;]+/)?.[0];
      const before = node.previousSibling;
      if (mark && before && before.nodeType === 1) {
        const glue = Object.assign(document.createElement("span"), { className: "nowrap" });
        before.replaceWith(glue);
        glue.append(before, mark.replace(" ", "\u00a0"));
        node.textContent = node.textContent.slice(mark.length);
      }
    }
    return p;
  };

  const leaguesLabel = () => {
    if (!q.leagues.length) return t.all_leagues;
    if (q.leagues.length <= 2) return q.leagues.map(code => leagues.get(code).label).join(t.and);
    return t.n_leagues.replace("{n}", q.leagues.length);
  };

  const leaguesGap = () => gapButton(leaguesLabel(), element => {
    const before = q.leagues.join("-");
    const items = [{ key: "", label: t.all_leagues }, ...data.leagues];
    optionList(element, items, item => item.key ? q.leagues.includes(item.key) : !q.leagues.length, item => {
      if (!item.key) q.leagues = [];
      else if (q.leagues.includes(item.key)) q.leagues = q.leagues.filter(code => code !== item.key);
      else q.leagues = data.leagues.map(league => league.key).filter(code => code === item.key || q.leagues.includes(code));
      menu.gap.textContent = leaguesLabel();
    }, false);
    const done = Object.assign(document.createElement("button"), { type: "button", className: "done", textContent: t.done });
    done.onclick = () => closeMenu();
    element.append(done);
    // Several leagues are chosen one after the other, so the question is only sent when the list closes
    return () => { if (q.leagues.join("-") !== before) setTimeout(send); };
  });

  const render = () => {
    const subject = subjects.get(q.rank), measure = measures.get(q.measure);
    const counts = q.rank === "match" || (q.calc === "total" && !measure.ratio);
    const parts = {
      subject: choice(subject.label, data.subjects, q.rank, key => {
        q.rank = key;
        if (key === "match" && !measures.get(q.measure).count) q.measure = data.measures.find(m => m.count).key;
      }),
      measure: choice(measure.label, data.measures.filter(m => q.rank !== "match" || m.count), q.measure, key => { q.measure = key; }),
      order: choice(t.order[q.order], [{ key: "desc", label: t.order.desc }, { key: "asc", label: t.order.asc }], q.order,
                    key => { q.order = key; }),
    };
    if (q.rank !== "match" && !measure.ratio) {
      const mean = measure.percent ? t.calc.share : t.calc.mean;
      parts.calc = choice(q.calc === "total" ? t.calc.total : mean, [{ key: "mean", label: mean }, { key: "total", label: t.calc.total }],
                          q.calc, key => { q.calc = key; });
    }
    const period = {
      leagues: leaguesGap(),
      first: choice(seasons.get(q.from).label, data.seasons, q.from, key => { q.from = key; if (q.to < key) q.to = key; }),
      last: choice(seasons.get(q.to).label, data.seasons, q.to, key => { q.to = key; if (q.from > key) q.from = key; }),
    };

    const rows = [];
    q.where.forEach((condition, i) => {
      const definition = conditions.get(condition.field);
      const row = [choice(definition.label, data.conditions, condition.field, key => {
        if (key !== condition.field) q.where[i] = defaultCondition(key);
      }), " "];
      if (definition.kind === "choice") {
        const option = definition.options.find(o => o.key === condition.value) || { label: condition.value };
        row.push(t.is, " ", choice(option.label, definition.options, condition.value, key => { condition.value = key; }));
      } else {
        row.push(choice(data.operators.find(o => o.key === condition.op).label, data.operators, condition.op, key => { condition.op = key; }),
                 " ", numberGap(condition.value, definition.min, data.max, value => { condition.value = value; }));
      }
      const remove = Object.assign(document.createElement("button"), { type: "button", className: "remove", textContent: "✕" });
      remove.setAttribute("aria-label", t.remove);
      remove.onclick = () => { q.where.splice(i, 1); send(); };
      row.push(remove);
      if (i < q.where.length - 1) row.push(t.and);
      rows.push(...row);
    });
    const add = gapButton("+ " + t.add, element => optionList(
      element, data.conditions, () => false, item => { q.where.push(defaultCondition(item.key)); send(); }, true), "add");
    add.classList.remove("gap");

    const main = Object.assign(document.createElement("div"), { className: "sentences" });
    main.append(sentence(subject.template, parts));
    if (q.where.length) main.append(sentence(t.where, { conditions: rows }, "small"));
    const details = Object.assign(document.createElement("div"), { className: "details" });
    details.append(sentence(t.period, period));
    if (!counts) {
      details.append(sentence(t.minimum, { min: choice(String(q.min), data.minimums.map(n => ({ key: n, label: String(n) })), q.min,
                                                       key => { q.min = key; }) }));
    }
    const actions = Object.assign(document.createElement("div"), { className: "actions" });
    root.className = "root " + data.mode;
    root.replaceChildren(main, details, actions);
    if (data.mode === "ask") {
      const submit = Object.assign(document.createElement("button"), { type: "button", className: "submit", textContent: t.submit });
      submit.onclick = () => { closeMenu(); setTriggerValue("submitted", params()); };
      actions.append(submit);
    }
    if (q.where.length < data.max_conditions) actions.append(add);
    if (data.mode === "ask") {
      root.append(Object.assign(document.createElement("div"), { className: "hint", textContent: t.hint }));
    }
  };

  const outside = event => { if (menu && !event.composedPath().some(node => node === menu.element || node === menu.gap)) closeMenu(); };
  const escape = event => { if (event.key === "Escape" && menu) { const gap = menu.gap; closeMenu(); gap.focus(); } };
  document.addEventListener("pointerdown", outside, true);
  document.addEventListener("keydown", escape);
  render();
  return () => {
    document.removeEventListener("pointerdown", outside, true);
    document.removeEventListener("keydown", escape);
  };
}
"""

_cloze = st.components.v2.component("anstoss_cloze", css=CSS, js=JS)


def sentence(data: Mapping, mode: str, key: str) -> tuple[dict[str, str] | None, bool]:
    """Show the sentence, in the middle of the page with a button ("ask") or as a header above the answer ("header").

    Returns the question as URL parameters right after it was changed or submitted, otherwise None, and whether it was submitted.
    """
    result = _cloze(data={**data, "mode": mode}, key=key, on_changed_change=lambda: None, on_submitted_change=lambda: None)
    if result.submitted:
        return result.submitted, True
    return result.changed or None, False
