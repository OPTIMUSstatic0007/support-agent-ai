"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, className, text) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
};
const act = (label, className, onClick) => {
  const button = el("button", className, label);
  button.type = "button";
  button.addEventListener("click", onClick);
  return button;
};
let state = { active: null, packs: [] }, tab = "requests", openChat = null, working = false;

async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(`/api/owner/${path}`, options);
  } catch {
    throw new Error("Can't reach the server. Is it still running?");
  }
  const body = await response.json().catch(() => ({}));
  if (response.status === 401 && path !== "login") showLogin();
  if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "That didn't work. Please try again.");
  return body;
}
const post = (path, body) =>
  api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body ?? {}) });

function say(text, bad = false) {
  $("status").textContent = text;
  $("status").classList.toggle("bad", bad);
}

/* One job at a time, with a message for how it went. */
async function run(doing, job, done) {
  if (working) return;
  working = true;
  say(doing);
  try {
    await job();
    say(done);
  } catch (error) {
    say(error.message, true);
  } finally {
    working = false;
  }
}

function showLogin() {
  $("app").hidden = true;
  $("login").hidden = false;
  $("password").focus();
}

const when = (iso) =>
  new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
const url = (rest) => `packs/${encodeURIComponent(state.active)}/${rest}`;

async function loadPacks() {
  state = await api("packs");
  $("login").hidden = true;
  $("app").hidden = false;
  $("model").textContent = `AI model: ${state.model}`;
  $("signs").replaceChildren(...state.packs.map((pack) => {
    const button = act("", "", () => activate(pack));
    button.style.setProperty("--c", pack.colours.primary);
    button.style.setProperty("--a", pack.colours.accent);
    button.setAttribute("aria-pressed", String(pack.id === state.active));
    const score = pack.score
      ? `${pack.score.passed} of ${pack.score.questions} test questions right${pack.score.ready ? "" : ". Not ready to show"}`
      : "Not tested yet";
    button.append(el("b", "", pack.name), el("small", "", `${score}${pack.private ? ". Real client" : ""}`));
    return button;
  }));
}

function activate(pack) {
  if (pack.id === state.active) return;
  run(`Switching to ${pack.name}`, async () => {
    await post(`packs/${encodeURIComponent(pack.id)}/activate`);
    openChat = null;
    await loadPacks();
    await loadTab();
  }, `${pack.name} is on show. Open customer pages change by themselves.`);
}

const STATUS = { open: "Open", closed: "Closed", requested: "Waiting for you", accepted: "Accepted", declined: "Declined" };
const KIND = { question: "Question", appointment: "Appointment", return: "Return", enquiry: "Enquiry" };

function describe(ticket) {
  const { data } = ticket;
  if (ticket.kind === "appointment") return `${data.service}, ${data.slot}`;
  if (ticket.kind === "return") return `Order ${data.id}. Reason: ${data.reason}`;
  return data.question;
}

async function loadRequests() {
  const tickets = await api(url("tickets"));
  const rows = tickets.map((ticket) => {
    const row = el("div", "row");
    const left = el("div");
    left.append(el("h2", "", KIND[ticket.kind]), el("small", "", `No. ${ticket.id}, ${when(ticket.at)}`));
    const middle = el("div");
    middle.append(el("p", "", describe(ticket)), el("small", "", [ticket.name, ticket.phone].filter(Boolean).join(", ")));
    const right = el("div", "actions");
    const change = (label, className, status) =>
      act(label, className, () => run("Saving", async () => {
        await post(`tickets/${ticket.id}`, { status });
        await loadRequests();
      }, status === "accepted" || status === "declined" ? "Saved. The customer can see it in their chat." : "Saved."));
    if (ticket.status === "requested") right.append(change("Accept", "main", "accepted"), change("Decline", "plain", "declined"));
    else if (ticket.status === "open") right.append(change("Close", "plain", "closed"));
    else right.append(el("span", "", STATUS[ticket.status]));
    right.append(act("See chat", "link", () => { openChat = ticket.conversation_id; choose("chats"); }));
    row.append(left, middle, right);
    return row;
  });
  const reset = el("div", "tools");
  reset.append(act("Clear chats and requests", "plain", () => {
    if (!confirm("Delete all chats and requests for this business? This can't be undone.")) return;
    run("Clearing", async () => { await post(url("reset")); openChat = null; await loadTab(); }, "Cleared. Ready for a fresh demo.");
  }));
  $("requests").replaceChildren(
    ...(rows.length ? rows : [el("p", "empty", "Nothing here yet. Bookings, returns and questions the chat can't answer will show up here.")]),
    reset,
  );
}

async function loadChats() {
  const chats = await api(url("conversations"));
  $("chat-list").replaceChildren(...(chats.length ? chats.map((chat) => {
    const button = act("", "", () => { openChat = chat.id; loadChats(); });
    if (chat.id === openChat) button.setAttribute("aria-current", "true");
    button.append(chat.first, el("small", "", `${when(chat.created_at)}, ${chat.messages} messages${chat.ended ? ", ended" : ""}`));
    return button;
  }) : [el("p", "empty", "No chats yet. Open the customer page and ask something.")]));
  $("chat-view").hidden = !openChat;
  if (!openChat) return;
  const messages = await api(`conversations/${openChat}`);
  const typed = $("chat-reply")?.value ?? "";
  const focused = document.activeElement?.id === "chat-reply";
  const names = { user: "Customer", assistant: "AI", person: "You" };
  const bubbles = messages.map((message) => {
    const bubble = el("div", `bubble ${message.role}`);
    bubble.append(el("small", "", names[message.role]), message.text);
    for (const card of message.cards ?? []) bubble.append(`\n${card.title} ${card.price}`);
    return bubble;
  });
  const form = el("form", "answer");
  const box = el("input");
  box.id = "chat-reply";
  box.maxLength = 1000;
  box.required = true;
  box.placeholder = "Reply as a person";
  box.setAttribute("aria-label", "Reply as a person");
  box.value = typed;
  form.append(box, el("button", "main", "Send"));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    run("Sending", async () => {
      await post(`conversations/${openChat}/reply`, { text: box.value });
      box.value = "";
      await loadChats();
    }, "Sent.");
  });
  $("chat-view").replaceChildren(...bubbles, form);
  if (focused) box.focus();
}

async function loadDocuments() {
  const { built_in: builtIn, uploaded } = await api(url("documents"));
  const form = el("form", "upload");
  const file = el("input");
  file.type = "file";
  file.accept = ".pdf,.txt,.md";
  file.required = true;
  file.setAttribute("aria-label", "Document to add");
  form.append(file, el("button", "main", "Add document"));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const body = new FormData();
    body.append("file", file.files[0]);
    run("Reading the document", async () => {
      await api(url("documents"), { method: "POST", body });
      await loadDocuments();
    }, "Added. The chat can use it now.");
  });
  const row = (doc, own) => {
    const line = el("div", "row");
    line.append(el("h2", "", own ? "Added by you" : "Built in"), el("p", "", doc.title));
    const right = el("div", "actions");
    if (own) right.append(act("Remove", "plain", () => run("Removing", async () => {
      await api(url(`documents/${encodeURIComponent(doc.filename)}`), { method: "DELETE" });
      await loadDocuments();
    }, "Removed. The chat no longer uses it.")));
    line.append(right);
    return line;
  };
  $("documents").replaceChildren(
    el("p", "empty", "The chat answers only from these. Add a PDF, .txt or .md file under 5 MB."),
    form, ...uploaded.map((d) => row(d, true)), ...builtIn.map((d) => row(d, false)),
  );
}

const LOAD = { requests: loadRequests, chats: loadChats, documents: loadDocuments };
const loadTab = () => (state.active ? LOAD[tab]() : null);

function choose(name) {
  tab = name;
  for (const id of Object.keys(LOAD)) {
    $(id).hidden = id !== name;
    $(`tab-${id}`).setAttribute("aria-selected", String(id === name));
    $(`tab-${id}`).tabIndex = id === name ? 0 : -1;
  }
  Promise.resolve(loadTab()).catch((error) => say(error.message, true));
}
const tabs = Object.keys(LOAD);
tabs.forEach((name, position) => {
  $(`tab-${name}`).addEventListener("click", () => { say(""); choose(name); });
  $(`tab-${name}`).addEventListener("keydown", (event) => {
    const move = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!move) return;
    const next = tabs[(position + move + tabs.length) % tabs.length];
    choose(next);
    $(`tab-${next}`).focus();
  });
});

async function open() {
  await loadPacks();
  choose(tab);
}
$("login").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("login-error").textContent = "";
  try {
    await post("login", { password: $("password").value });
    $("password").value = "";
    await open();
  } catch (error) {
    $("login-error").textContent = error.message;
  }
});
$("logout").addEventListener("click", () => post("logout").finally(showLogin));
setInterval(() => {
  if ($("app").hidden || document.hidden || working || tab === "documents") return;
  Promise.resolve(loadTab()).catch(() => {});
}, 5000);
open().catch(() => {});
