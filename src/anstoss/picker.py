"""Picker dialog: choose a club, league or season from a searchable, sortable grid with crests.

`field()` shows the current choice as a button; clicking it opens the dialog. Searching and
sorting run in the browser, so the list reacts to every key without a round trip to the server.
Colours come from the page's CSS variables (see theme.py), so the dialog follows the light or dark theme.
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from html import escape

import streamlit as st

from .i18n import tr
from .leagues import INVERT

CSS = """
:host { display: block; }
* { box-sizing: border-box; }
.picker { display: flex; flex-direction: column; gap: 14px; color: var(--text); font-size: 1rem; }
.bar { display: flex; flex-wrap: wrap; gap: 10px; }
.search { position: relative; flex: 1 1 240px; }
.search svg { position: absolute; left: 14px; top: 13px; width: 18px; height: 18px; pointer-events: none;
  color: var(--text-secondary); }
input { width: 100%; height: 44px; padding: 0 14px 0 42px; border: none; border-radius: 12px; font: inherit;
  color: inherit; background: var(--control); appearance: none; }
input::placeholder { color: var(--text-secondary); opacity: 1; }
input::-webkit-search-cancel-button { cursor: pointer; }
input:focus-visible { outline: 2px solid var(--text); outline-offset: -2px; }
button:focus-visible { outline: 2px solid var(--text); outline-offset: 2px; }
button { font: inherit; color: inherit; border: none; cursor: pointer; }
.sort { display: flex; gap: 4px; padding: 4px; border-radius: 12px; background: var(--control); }
.sort button { height: 36px; padding: 0 14px; border-radius: 9px; background: transparent; white-space: nowrap;
  color: var(--text-secondary); }
.sort button:hover { color: var(--text); }
.sort button[aria-checked="true"] { background: var(--control-active); color: var(--text);
  box-shadow: 0 1px 3px rgba(0, 0, 0, .12); }
/* A fixed height keeps the dialog from jumping while the results change */
.list { height: min(58vh, 560px); overflow-y: auto; overscroll-behavior: contain; margin: 0 -8px; padding: 2px 8px 8px; }
h3 { margin: 18px 0 10px; font-size: .95rem; font-weight: 400; color: var(--text-secondary); }
h3:first-child { margin-top: 2px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 10px; }
.item { display: flex; align-items: center; gap: 14px; min-width: 0; min-height: 72px; padding: 10px 14px;
  text-align: left; border-radius: 14px; background: var(--card); box-shadow: inset 0 0 0 1px var(--grid); }
@media (hover: hover) { .item:hover { background: var(--control); } }
.item[aria-current="true"] { box-shadow: inset 0 0 0 2px var(--text); }
.item img { flex: none; width: 44px; height: 44px; object-fit: contain; }
.item img[src$="#invert"] { filter: invert(1); }
.item .name { font-weight: 600; line-height: 1.25; overflow-wrap: anywhere; }
.item .note { margin-top: 2px; font-size: .85rem; color: var(--text-secondary); }
.empty { padding: 48px 0; text-align: center; color: var(--text-secondary); }
@media (max-width: 640px) {
  .sort { width: 100%; }
  .sort button { flex: 1; padding: 0 6px; }
  .list { height: 56vh; }
  .grid { grid-template-columns: 1fr; gap: 8px; }
  .item { min-height: 60px; padding: 8px 12px; }
  .item img { width: 36px; height: 36px; }
}
"""

HTML = """
<div class="picker">
  <div class="bar">
    <div class="search">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
        <circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>
      <input type="search" autocomplete="off" spellcheck="false">
    </div>
    <div class="sort" role="radiogroup"></div>
  </div>
  <div class="list" aria-live="polite"></div>
</div>
"""

JS = """
// "Köln", "Koeln" and "koln" should all find the same club
const plain = text => text.toLowerCase().replace(/ß/g, "ss").normalize("NFD").replace(/[\\u0300-\\u036f]/g, "");
const umlauts = text => text.toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue");

export default function ({ data, parentElement, setTriggerValue }) {
  const find = selector => parentElement.querySelector(selector);
  const input = find("input"), sortBar = find(".sort"), list = find(".list");
  const { items, sorts, current, placeholder, texts } = data;
  const storageKey = "anstoss-sort-" + data.kind;
  let stored = null;
  try { stored = localStorage.getItem(storageKey); } catch { /* storage can be blocked */ }
  let sort = sorts.find(s => s.key === stored) || sorts[0];
  let done = false;

  input.placeholder = placeholder;
  sortBar.setAttribute("aria-label", texts.sort);
  input.setAttribute("aria-label", placeholder);
  const searchable = new Map(items.map(item => {
    const text = item.name + " " + item.search;
    return [item.id, plain(text) + " " + plain(umlauts(text))];
  }));

  const choose = id => {
    if (done) return;
    done = true;
    setTriggerValue("picked", id);
  };

  const card = item => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "item";
    if (item.id === current) button.setAttribute("aria-current", "true");
    const image = document.createElement("img");
    image.src = item.image;
    image.alt = "";
    image.loading = "lazy";
    const text = document.createElement("div");
    for (const part of ["name", "note"]) {
      const line = document.createElement("div");
      line.className = part;
      line.textContent = item[part];
      text.append(line);
    }
    button.append(image, text);
    button.onclick = () => choose(item.id);
    return button;
  };

  const matches = () => {
    const words = plain(input.value).split(/\\s+/).filter(Boolean);
    return items.filter(item => words.every(word => searchable.get(item.id).includes(word)));
  };

  const render = () => {
    list.replaceChildren();
    const byId = new Map(matches().map(item => [item.id, item]));
    for (const group of sort.groups) {
      const found = group.ids.filter(id => byId.has(id));
      if (!found.length) continue;
      if (group.title) {
        const title = document.createElement("h3");
        title.textContent = group.title;
        list.append(title);
      }
      const grid = document.createElement("div");
      grid.className = "grid";
      grid.append(...found.map(id => card(byId.get(id))));
      list.append(grid);
    }
    if (!byId.size) {
      const empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = texts.empty;
      list.append(empty);
    }
    list.scrollTop = 0;
  };

  const renderSorts = () => {
    sortBar.replaceChildren(...sorts.map(option => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = option.label;
      button.setAttribute("role", "radio");
      button.setAttribute("aria-checked", String(option === sort));
      button.onclick = () => {
        sort = option;
        try { localStorage.setItem(storageKey, option.key); } catch { /* storage can be blocked */ }
        renderSorts();
        render();
        [...sortBar.children][sorts.indexOf(option)].focus();
      };
      return button;
    }));
  };

  input.oninput = render;
  input.onkeydown = event => {
    const first = list.querySelector(".item");
    if (event.key === "Enter" && input.value.trim() && first) first.click();
    if (event.key === "ArrowDown" && first) { event.preventDefault(); first.focus(); }
  };
  renderSorts();
  render();
  // No automatic focus on touch devices: the keyboard would cover half of the list
  if (matchMedia("(pointer: fine)").matches) {
    const timer = setTimeout(() => input.focus(), 150);
    return () => clearTimeout(timer);
  }
}
"""

_grid = st.components.v2.component("anstoss_picker", html=HTML, css=CSS, js=JS)


def initial_badge(name: str, color: str, ink: str) -> str:
    """Round badge with the initial of a club that has no crest, as an image URL."""
    initial = next(word for word in name.split()[::-1] if word[0].isalpha())[0]
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 80"><circle cx="40" cy="40" r="40" fill="{color}"/>'
           f'<text x="40" y="55" text-anchor="middle" font-family="sans-serif" font-weight="600" font-size="42" '
           f'fill="{ink}">{escape(initial)}</text></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def field(label: str, key: str, current: dict, title: str, options: Callable[[], dict], on_pick: Callable[[str], None]):
    """Labelled button with the current choice that opens the picker dialog.

    `current` is the chosen item; `options` builds the dialog content when it opens:
    items (id, name, note, image, search), sorts (key, label, groups), kind and placeholder.
    """
    with st.container(key=f"pick_{key}", gap=None):
        st.html(f'<div class="pick-label">{escape(label)}</div>')
        # The crest is set as a background image: button labels do not accept every image source
        st.html(f'<style>.st-key-open_{key} button::before {{ background-image: url("{current["image"]}"); '
                f'filter: {"invert(1)" if current["image"].endswith(INVERT) else "none"}; }}</style>')
        clicked = st.button(current["name"], key=f"open_{key}", icon=":material/unfold_more:", icon_position="right",
                            width="stretch")
    if clicked:
        _open(title, key, current["id"], options(), on_pick)


def _open(title, key, current_id, options, on_pick):
    # Translated here, because the dialog can rerun on its own, without the language of the page
    texts = {"sort": tr("Sortierung"), "empty": tr("Nichts gefunden. Versuch es mit einem anderen Begriff.")}

    @st.dialog(title, width="large")
    def dialog():
        result = _grid(data={**options, "current": current_id, "texts": texts}, key=f"grid_{key}", on_picked_change=lambda: None)
        if result.picked:
            on_pick(result.picked)
            st.rerun()

    dialog()
