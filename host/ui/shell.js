"use strict";
const $ = (s) => document.querySelector(s);
const mark =
  '<svg class="mark" viewBox="0 0 62 58"><path fill="#f85335" d="M1 53 10 5Q11 1 15 1H28L17 57H5Q0 57 1 53Z"/><path fill="#df3728" d="M35 57 46 1H58Q63 1 62 6L52 54Q51 57 47 57Z"/><path fill="#fa5835" d="M13 2Q14 1 18 1H28L51 56Q50 57 46 57H35Z"/><path fill="#ab2826" d="M13 2 23 26 20 41Z"/><path fill="#ff8763" d="M51 56 41 32 44 17Z"/></svg>';
const paths = {
  search: "M20.5 20.5 16 16 M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0Z",
  right: "M4 12H20M13 5l7 7-7 7",
  back: "M20 12H4M11 5l-7 7 7 7",
  forward: "M4 12H20M13 5l7 7-7 7",
  plus: "M12 5v14M5 12h14",
  close: "M6 6l12 12M6 18 18 6",
  down: "M6 9l6 6 6-6",
  reload: "M20.5 10A8.5 8.5 0 1 0 20 16M20.5 4v6h-6",
  home: "M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z",
  book: "M6 4a1.5 1.5 0 0 1 1.5-1.5h9A1.5 1.5 0 0 1 18 4v17l-6-4-6 4Z",
  star: "M12 2.5 15 9l7 .7-5.2 4.9 1.5 7-6.3-3.7-6.3 3.7 1.5-7L2 9.7 9 9Z",
  clock: "M3 12a9 9 0 1 0 2-5.65L3 8M3 3v5h5M12 7v5l3.5 2",
  menu: "M4 6h16M4 12h16M4 18h16",
  edit: "M4 16 16.5 3.5Q18 2 19.5 3.5l1 1q1.5 1.5 0 3L8 20l-5 1ZM14 6l4 4",
  globe: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2c6 6 6 14 0 20-6-6-6-14 0-20Z",
  lock: "M5 10h14v11H5ZM8 10V7a4 4 0 1 1 8 0v3M12 14v3",
  exit: "M9 3H4v18h5M10 12h11M16 7l5 5-5 5",
  trash: "M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3M10 10v7M14 10v7",
};
function icon(name) {
  return (
    '<svg class="icon" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"><path d="' +
    paths[name] +
    '"/></svg>'
  );
}
const serviceIcons = [
  '<path fill="#4285f4" d="M22.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.3h5.9c-.3 1.4-1.1 2.5-2.3 3.3v2.8h3.6c2.1-2 3.3-4.7 3.3-8.1Z"/><path fill="#34a853" d="M12 23c3 0 5.5-1 7.2-2.6l-3.6-2.8A6.5 6.5 0 0 1 5.8 14H2v2.9A11 11 0 0 0 12 23Z"/><path fill="#fbbc05" d="M5.8 14a6.3 6.3 0 0 1 0-4V7H2a11 11 0 0 0 0 10Z"/><path fill="#ea4335" d="M12 5.4c1.6 0 3 .5 4.2 1.6l3.2-3.1A10.7 10.7 0 0 0 12 1 11 11 0 0 0 2 7l3.8 3A6.5 6.5 0 0 1 12 5.4Z"/>',
  '<rect y="4" width="24" height="16" rx="4.8" fill="#ff0033"/><path fill="white" d="M10 8v8l6.6-4Z"/>',
  '<path fill="#18202b" d="M12 .7a11.5 11.5 0 0 0-3.6 22.4c.6.1.8-.3.8-.6v-2.2c-3.3.7-4-1.4-4-1.4-.5-1.3-1.3-1.7-1.3-1.7-1-.7.1-.7.1-.7 1.1.1 1.8 1.2 1.8 1.2 1 1.9 2.7 1.4 3.5 1 .1-.7.4-1.2.8-1.5-2.6-.3-5.3-1.3-5.3-5.7 0-1.3.5-2.4 1.2-3.2-.1-.3-.5-1.5.1-3.1 0 0 1-.4 3.3 1.2a11 11 0 0 1 6 0C17.5 4.8 18.5 5.2 18.5 5.2c.6 1.6.2 2.8.1 3.1.7.8 1.2 1.9 1.2 3.2 0 4.4-2.7 5.4-5.3 5.7.4.3.8 1 .8 2v3.3c0 .3.2.7.8.6A11.5 11.5 0 0 0 12 .7Z"/>',
  '<text x="12" y="19" text-anchor="middle" font-family="serif" font-size="23" fill="#161c28">W</text>',
  '<path fill="#3267cd" d="M0 20 10 4h4L4 20zm7 0L15 8l9 12h-5l-4-6-4 6z"/>',
];
const defaults = [
  "https://www.google.com/",
  "https://www.youtube.com/",
  "https://github.com/",
  "https://ja.wikipedia.org/",
  "https://github.com/Altice-kun/ALTOS-App_Engine",
];
function node(tag, cls, text) {
  const e = document.createElement(tag);
  e.className = cls || "";
  if (text != null) e.textContent = text;
  return e;
}
function button(title, cls, run, symbol) {
  const b = node("button", cls);
  b.title = title;
  b.setAttribute("aria-label", title);
  if (symbol) b.innerHTML = icon(symbol);
  b.onclick = run;
  return b;
}
for (const el of document.querySelectorAll("[data-i]")) el.innerHTML = icon(el.dataset.i);
for (const el of [$("#brand"), $("#logo")]) el.innerHTML = mark;
const address = $("#url"),
  query = $("#query"),
  contents = $("#contents");
let state,
  panel = "",
  queue = [],
  toastTimer;
function takeActions() {
  return [queue.splice(0), Boolean(panel)];
}
function dismiss() {
  panel = "";
  $("#overlay").hidden = true;
  contents.replaceChildren();
}
function blurInputs() {
  if (document.activeElement === address) address.value = state.url === "about:blank" ? "" : state.url;
  document.activeElement.blur();
}
function send(op, arg = null, keep = false) {
  if (!keep) {
    dismiss();
    blurInputs();
  }
  queue.push([op, arg]);
}
function focusAddress() {
  dismiss();
  address.focus();
  address.select();
}
function paint() {
  drawLandscape($("#landscape"), state.theme);
}
function shortcuts() {
  $("#shortcuts").replaceChildren();
  for (const [title, url] of state.links) {
    const tile = button(title, "tile", () => send("go", url));
    const badge = node("div", "badge"),
      index = defaults.indexOf(url);
    if (index >= 0) badge.innerHTML = '<svg viewBox="0 0 24 24">' + serviceIcons[index] + "</svg>";
    else badge.textContent = Array.from(title)[0]?.toUpperCase() || "•";
    tile.append(badge, node("span", "", title));
    $("#shortcuts").append(tile);
  }
  if (state.links.length < 8) {
    const more = button("ショートカットを追加", "tile", () => openPanel("add"));
    const badge = node("div", "badge");
    badge.innerHTML = icon("plus");
    more.append(badge, node("span", "", "追加"));
    $("#shortcuts").append(more);
  }
}
function tabs() {
  const strip = $("#tabs");
  strip.replaceChildren();
  const max = Math.max(1, Math.floor((innerWidth - 117) / 102));
  let start = Math.max(0, Math.min(state.index - Math.floor(max / 2), state.tabs.length - max));
  state.tabs.slice(start, start + max).forEach((title, k) => {
    const i = start + k,
      tab = node("div", i === state.index ? "tab active" : "tab");
    const label = button(
      title,
      "caption",
      () => send("tab", i),
      title === "新しいタブ" ? "home" : "globe",
    );
    label.append(node("span", "", title));
    tab.append(
      label,
      button("タブを閉じる", "close", () => send("close", i), "close"),
    );
    strip.append(tab);
  });
}
function render(s) {
  const prev = state;
  state = s;
  const home = s.url === "about:blank" && !s.error;
  $("main").hidden = !home;
  $("#loading").hidden = !s.pending || Boolean(s.error) || home;
  $("#error").hidden = !s.error;
  $("#error h2").textContent = s.error;
  $("#back").disabled = !s.back;
  $("#forward").disabled = !s.forward;
  $("#star").disabled = home || Boolean(s.error);
  $("#star").classList.toggle(
    "saved",
    s.bookmarks.some((row) => row[1] === s.url),
  );
  $("#star").title = $("#star").classList.contains("saved")
    ? "ブックマークを削除"
    : "ブックマークに追加 (Ctrl+D)";
  $("#status").innerHTML = icon(
    home ? "search" : s.url.startsWith("https://") && !s.error && !s.pending ? "lock" : "globe",
  );
  $("#reload").innerHTML = icon(s.loading ? "close" : "reload");
  $("#reload").title = s.loading ? "読み込みを停止" : "再読み込み (Ctrl+R)";
  const changedTab = prev?.index !== s.index;
  if (changedTab || document.activeElement !== address) address.value = home ? "" : s.url;
  if (changedTab || !home) query.value = "";
  if (changedTab || JSON.stringify(prev?.tabs) !== JSON.stringify(s.tabs)) tabs();
  if (JSON.stringify(prev?.links) !== JSON.stringify(s.links)) shortcuts();
  document.body.className = s.theme;
  if (home && (!prev || prev.theme !== s.theme || prev.url !== "about:blank" || prev.error)) paint();
  if (s.toast) {
    clearTimeout(toastTimer);
    $("#notice").textContent = s.toast;
    $("#notice").hidden = false;
    toastTimer = setTimeout(() => ($("#notice").hidden = true), 1950);
  }
  if (panel && panel !== "add") openPanel(panel, true);
  return Boolean(panel);
}
function item(text, symbol, run, desc) {
  const b = button(text, "item", run, symbol),
    label = node("span", "", text);
  if (desc) label.append(node("small", "", desc));
  b.append(label);
  return b;
}
function options(label, values, op) {
  contents.append(node("div", "subtitle", label));
  const group = node("div", "options");
  for (const [id, name] of values) {
    const b = button(name, state[op] === id ? "selected" : "", () => send(op, id, true));
    b.textContent = name;
    group.append(b);
  }
  contents.append(group);
}
function rows(list, mode) {
  if (!list.length)
    contents.append(
      node("p", "", mode === "history" ? "このセッションの履歴はありません" : "まだ登録されていません"),
    );
  list.forEach(([text, url], i) => {
    const row = node("div", "row");
    row.append(item(text, "globe", () => send("go", url), url));
    if (mode !== "history")
      row.append(
        button("削除", "", () => send(mode === "links" ? "unlink" : "remove", i, true), "trash"),
      );
    contents.append(row);
  });
}
function openPanel(name, refresh = false) {
  if (!refresh && panel === name) return dismiss();
  blurInputs();
  panel = name;
  $("#overlay").hidden = false;
  $("#panelTop h2").textContent = {
    add: "ショートカットを追加",
    customize: "カスタマイズ",
    tablist: "タブの一覧",
    menu: "Nihonium Browser",
    bookmarks: "ブックマーク",
    history: "履歴",
  }[name];
  const scroll = refresh ? contents.scrollTop : 0;
  contents.replaceChildren();
  if (name === "menu") {
    contents.append(
      item("新しいタブ", "plus", () => send("new")),
      item("進む", "forward", () => send("forward")),
      item("ブックマーク", "book", () => openPanel("bookmarks")),
      item("履歴", "clock", () => openPanel("history")),
      item("カスタマイズ", "edit", () => openPanel("customize")),
      item("ブラウザを終了", "exit", () => send("exit")),
    );
    if (state.url !== "about:blank")
      contents.prepend(item("ブックマークを切り替え", "star", () => send("star")));
  } else if (name === "tablist") {
    state.tabs.forEach((t, i) => {
      const b = item(t, "globe", () => send("tab", i));
      b.classList.toggle("selected", i === state.index);
      contents.append(b);
    });
  } else if (name === "customize") {
    options(
      "背景",
      [
        ["sunset", "夕暮れ"],
        ["morning", "朝霧"],
        ["night", "月夜"],
      ],
      "theme",
    );
    options(
      "検索エンジン",
      ["Google", "DuckDuckGo", "Bing"].map((s) => [s, s]),
      "engine",
    );
    contents.append(node("div", "subtitle", "ショートカット"));
    if (state.links.length < 8) contents.append(item("追加", "plus", () => openPanel("add")));
    rows(state.links, "links");
  } else if (name === "add") {
    const form = node("form");
    form.id = "linkForm";
    const title = node("input", "field"),
      url = node("input", "field");
    title.placeholder = "名前";
    url.placeholder = "URL";
    title.maxLength = 24;
    url.maxLength = 4096;
    const submit = node("button", "primary", "追加");
    form.append(title, url, submit);
    contents.append(form);
    title.focus();
    form.onsubmit = (e) => {
      e.preventDefault();
      try {
        const link = new URL(url.value.includes("://") ? url.value : "https://" + url.value);
        if (
          !title.value.trim() ||
          !["https:", "http:"].includes(link.protocol) ||
          link.username ||
          link.password
        )
          throw Error();
        send("add", [title.value, link.href]);
      } catch {
        submit.textContent = "名前と URL を確認してください";
      }
    };
  } else {
    if (name === "history" && state.history.length)
      contents.append(item("履歴を消去", "trash", () => send("clear", null, true)));
    rows(state[name], name);
  }
  contents.scrollTop = scroll;
}
for (const name of ["home", "back", "forward", "reload", "star", "new"])
  $("#" + name).onclick = () => send(name);
for (const name of ["menu", "tablist", "customize", "bookmarks", "history"])
  $("#" + name).onclick = () => openPanel(name);
$("#dismiss").onclick = dismiss;
$("#overlay").onclick = (e) => {
  if (e.target === $("#overlay")) dismiss();
};
$("#retry").onclick = () => send("reload");
$("#goHome").onclick = () => send("home");
$("#address").onsubmit = (e) => {
  e.preventDefault();
  send("go", address.value);
};
$("#search").onsubmit = (e) => {
  e.preventDefault();
  if (query.value.trim()) send("go", query.value);
};
address.onfocus = () => {
  dismiss();
  address.select();
};
address.onblur = () => {
  if (state) address.value = state.url === "about:blank" ? "" : state.url;
};
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    dismiss();
    blurInputs();
  }
  if (
    !panel &&
    state.url === "about:blank" &&
    document.activeElement === document.body &&
    e.key.length === 1
  )
    query.focus();
});
