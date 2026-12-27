"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, className, text) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
};
const DAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
const DAY_NAMES = { sun: "Sunday", mon: "Monday", tue: "Tuesday", wed: "Wednesday", thu: "Thursday", fri: "Friday", sat: "Saturday" };
let pack, chatId, lastId = 0, busy = false;

async function api(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw Object.assign(new Error("Can't reach the chat. Check your connection and try again."), { status: 0 });
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof body.detail === "string" ? body.detail : "Something went wrong. Please try again.";
    throw Object.assign(new Error(detail), { status: response.status });
  }
  return body;
}
const post = (path, body) =>
  api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body ?? {}) });

const clock = (time) => {
  const [h, m] = time.split(":").map(Number);
  return `${h % 12 || 12}${m ? ":" + String(m).padStart(2, "0") : ""} ${h < 12 ? "am" : "pm"}`;
};

function showOpenState() {
  // Unknown hours: show no sign, and don't leave the last business's sign up after a switch.
  $("tag").hidden = !pack.hours;
  if (!pack.hours) return;
  const now = new Date();
  const time = now.toTimeString().slice(0, 5);
  const today = pack.hours[DAYS[now.getDay()]];
  const open = today && time >= today[0] && time < today[1];
  let detail = open ? `till ${clock(today[1])}` : "";
  if (!open) {
    for (let ahead = 0; ahead < 8 && !detail; ahead++) {
      const day = DAYS[(now.getDay() + ahead) % 7];
      const hours = pack.hours[day];
      if (!hours || (ahead === 0 && time >= hours[0])) continue;
      detail = `opens ${ahead === 0 ? "today" : ahead === 1 ? "tomorrow" : DAY_NAMES[day]}, ${clock(hours[0])}`;
    }
  }
  $("tag-state").textContent = open ? "Open" : "Closed";
  $("tag-detail").textContent = detail;
}

function showPack() {
  document.title = `Ask ${pack.name}`;
  const style = document.documentElement.style;
  style.setProperty("--primary", pack.colours.primary);
  style.setProperty("--accent", pack.colours.accent);
  style.setProperty("--ground", pack.colours.background);
  $("name").textContent = pack.name;
  $("tagline").textContent = pack.tagline;
  $("demo").textContent = pack.demo_label;
  $("text").maxLength = pack.max_message_chars;
  showOpenState();
  $("shelf").hidden = !pack.highlights.length;
  $("highlights").replaceChildren(...pack.highlights.map((item) => {
    const line = el("li");
    const button = el("button", "", item.name);
    button.type = "button";
    button.addEventListener("click", () => send(`${item.name} price?`));
    line.append(button);
    return line;
  }));
}

function cardList(cards) {
  const list = el("ul", "cards");
  for (const card of cards) {
    const row = el("li");
    row.append(el("b", "", card.title), el("span", "price", card.price));
    const more = [card.note, ...card.tags].filter(Boolean).join(". ");
    if (more) row.append(el("span", "more", more));
    list.append(row);
  }
  return list;
}

function addMessage(message) {
  const box = el("div", `msg ${message.role}${message.route === "emergency" ? " emergency" : ""}`);
  if (message.role === "person") box.append(el("div", "who", `${pack.name} team`));
  box.append(el("p", "", message.text));
  if (message.cards?.length) box.append(cardList(message.cards));
  if (message.sources?.length) box.append(el("div", "source", `From: ${message.sources.join(", ")}`));
  $("log").append(box);
}

function showChoices(buttons) {
  $("choices").replaceChildren(...(buttons ?? []).map(({ label, value }) => {
    const button = el("button", "", label);
    button.type = "button";
    button.addEventListener("click", () => send(value));
    return button;
  }));
}

function toBottom() {
  const log = $("log");
  log.scrollTop = log.scrollHeight;
}

function addNotice(text) {
  $("log").append(el("div", "notice", text));
  toBottom();
}

function setBusy(on) {
  busy = on;
  document.querySelectorAll("#send, .choices button, .shelf button").forEach((b) => (b.disabled = on));
  document.querySelector(".typing")?.remove();
  if (on) {
    const dots = el("div", "typing");
    dots.append(el("i"), el("i"), el("i"), el("span", "sr", "Writing a reply"));
    $("log").append(dots);
    toBottom();
  }
}

function receive(messages) {
  const fresh = messages.filter((m) => m.id > lastId);
  if (!fresh.length) return;
  fresh.forEach(addMessage);
  lastId = fresh.at(-1).id;
  if (fresh.at(-1).role === "assistant") showChoices(fresh.at(-1).buttons);
}

async function send(raw) {
  const text = raw.trim();
  if (!text || busy) return;
  const draft = el("div", "msg user");
  draft.append(el("p", "", text));
  $("log").append(draft);
  $("text").value = "";
  resize();
  setBusy(true);
  try {
    if (!chatId) await begin();
    const { messages } = await post("/api/chat", { conversation_id: chatId, text });
    draft.remove();
    setBusy(false);
    receive(messages);
  } catch (error) {
    setBusy(false);
    if (error.status === 410) return restart();
    draft.remove();
    $("text").value = text;
    resize();
    addNotice(error.message);
  }
  toBottom();
  if (matchMedia("(hover: hover)").matches) $("text").focus();
}

async function begin() {
  chatId = (await post("/api/chat/start")).conversation_id;
  sessionStorage.setItem("chat", JSON.stringify({ id: chatId, pack: pack.id }));
}

function welcome() {
  $("log").replaceChildren();
  lastId = 0;
  addMessage({ role: "assistant", text: pack.greeting });
  showChoices(pack.suggestions.map((s) => ({ label: s, value: s })));
}

/* The business was switched, or the chat was reset. */
async function restart() {
  sessionStorage.removeItem("chat");
  chatId = null;
  pack = await api("/api/pack");
  showPack();
  welcome();
}

async function poll() {
  if (busy || document.hidden) return;
  try {
    if (!chatId) {
      if ((await api("/api/pack")).id !== pack.id && !busy) await restart();
      return;
    }
    const { ended, messages } = await api(`/api/chat/${chatId}/messages?after=${lastId}`);
    if (busy) return;
    if (ended) return restart();
    if (messages.length) {
      receive(messages);
      toBottom();
    }
  } catch (error) {
    if (error.status === 404) restart().catch(() => {});
  }
}

function resize() {
  const box = $("text");
  box.style.height = "auto";
  box.style.height = `${box.scrollHeight + 2}px`;
}

$("form").addEventListener("submit", (event) => {
  event.preventDefault();
  send($("text").value);
});
$("text").addEventListener("input", resize);
$("text").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    send($("text").value);
  }
});

(async () => {
  try {
    pack = await api("/api/pack");
    showPack();
    welcome();
    const saved = JSON.parse(sessionStorage.getItem("chat") ?? "null");
    if (saved?.pack === pack.id) {
      const { ended, messages } = await api(`/api/chat/${saved.id}/messages`).catch(() => ({ ended: true }));
      if (!ended && messages.length) {
        chatId = saved.id;
        receive(messages);
      }
    }
    toBottom();
    setInterval(poll, 4000);
    setInterval(showOpenState, 60000);
  } catch (error) {
    addNotice(error.message);
  }
})();
