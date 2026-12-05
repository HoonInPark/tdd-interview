(function () {
  "use strict";

  var MUTATING_HEADER = "tdd-interview";
  var IDLE_MS = 90000;
  var state = {
    sessionId: "",
    sessions: [],
    messages: [],
    streaming: false,
    busy: false,
    sheetOpen: false,
    abort: null,
    idleTimer: 0,
    lastAssistantEl: null,
  };

  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fenceInfo(line) {
    var i = 0;
    while (i < line.length && i < 3 && line.charAt(i) === " ") {
      i += 1;
    }
    if (line.slice(i, i + 3) !== "```") {
      return null;
    }
    return { lang: line.slice(i + 3).replace(/\s+$/g, "") };
  }

  function parseFences(text) {
    var raw = text == null ? "" : String(text);
    var lines = raw.split("\n");
    var parts = [];
    var proseLines = [];
    var codeLines = [];
    var inCode = false;
    var lang = "";
    var i;
    var info;

    function flushProse() {
      if (proseLines.length === 0) {
        return;
      }
      parts.push({ kind: "prose", text: proseLines.join("\n") });
      proseLines = [];
    }

    function flushCode() {
      parts.push({ kind: "code", lang: lang, text: codeLines.join("\n") });
      codeLines = [];
      lang = "";
    }

    for (i = 0; i < lines.length; i += 1) {
      info = fenceInfo(lines[i]);
      if (info) {
        if (inCode) {
          flushCode();
          inCode = false;
        } else {
          flushProse();
          inCode = true;
          lang = info.lang;
        }
      } else if (inCode) {
        codeLines.push(lines[i]);
      } else {
        proseLines.push(lines[i]);
      }
    }
    if (inCode) {
      flushCode();
    } else {
      flushProse();
    }
    return parts;
  }

  function renderMessageHtml(text) {
    var parts = parseFences(text);
    var html = "";
    var i;
    var part;
    var langLabel;
    for (i = 0; i < parts.length; i += 1) {
      part = parts[i];
      if (part.kind === "code") {
        langLabel = String(part.lang || "").replace(/^`+/, "").trim();
        if (langLabel) {
          html += '<div class="code-lang">' + escapeHtml(langLabel) + "</div>";
        }
        html +=
          '<pre class="code-scroll"><code>' +
          escapeHtml(part.text) +
          "</code></pre>";
      } else {
        html +=
          '<div class="prose">' +
          escapeHtml(part.text).replace(/\n/g, "<br>") +
          "</div>";
      }
    }
    return html;
  }

  function $(id) {
    return document.getElementById(id);
  }

  function setHidden(el, hidden) {
    if (!el) {
      return;
    }
    if (hidden) {
      el.setAttribute("hidden", "");
    } else {
      el.removeAttribute("hidden");
    }
  }

  function showLogin(message) {
    stopEvents();
    setHidden($("app-view"), true);
    setHidden($("login-view"), false);
    if (message) {
      $("login-error").textContent = message;
      setHidden($("login-error"), false);
    } else {
      $("login-error").textContent = "";
      setHidden($("login-error"), true);
    }
    $("login-token").focus();
  }

  function showApp() {
    setHidden($("login-view"), true);
    setHidden($("app-view"), false);
  }

  function setBanner(message) {
    var el = $("banner");
    if (!message) {
      el.textContent = "";
      setHidden(el, true);
      return;
    }
    el.textContent = message;
    setHidden(el, false);
  }

  function setBusy(busy) {
    state.busy = busy;
    setHidden($("run-status"), !busy);
    if (!busy && state.idleTimer) {
      window.clearTimeout(state.idleTimer);
      state.idleTimer = 0;
    }
  }

  function bumpIdle() {
    if (state.idleTimer) {
      window.clearTimeout(state.idleTimer);
    }
    state.idleTimer = window.setTimeout(function onIdle() {
      state.streaming = false;
      setBusy(false);
      paintLastAssistant();
    }, IDLE_MS);
  }

  function syncViewport() {
    var vv = window.visualViewport;
    var height;
    if (vv) {
      height = Math.round(vv.height);
    } else {
      height = window.innerHeight;
    }
    document.documentElement.style.setProperty("--app-height", height + "px");
  }

  function jsonHeaders(mutating) {
    var headers = { Accept: "application/json" };
    if (mutating) {
      headers["Content-Type"] = "application/json";
      headers["X-Requested-With"] = MUTATING_HEADER;
    }
    return headers;
  }

  function api(path, options) {
    var opts = options || {};
    var mutating = opts.method && opts.method !== "GET";
    return fetch(path, {
      method: opts.method || "GET",
      credentials: "include",
      headers: jsonHeaders(mutating),
      body: opts.body,
    }).then(function onResp(resp) {
      if (resp.status === 401) {
        showLogin("Sign in to continue.");
        throw new Error("unauthorized");
      }
      return resp;
    });
  }

  function readJson(resp) {
    return resp.text().then(function onText(text) {
      if (!text) {
        return {};
      }
      try {
        return JSON.parse(text);
      } catch (err) {
        return {};
      }
    });
  }

  function sessionIdOf(item) {
    if (!item || typeof item !== "object") {
      return "";
    }
    return String(item.id || item.session_id || item.sessionId || "");
  }

  function sessionTitle(item) {
    if (!item || typeof item !== "object") {
      return "Session";
    }
    return String(
      item.summary || item.title || item.cwd || sessionIdOf(item) || "Session"
    );
  }

  function sessionMeta(item) {
    var bits = [];
    var updated;
    if (!item || typeof item !== "object") {
      return "";
    }
    if (item.cwd) {
      bits.push(String(item.cwd));
    }
    updated = item.updated_at || item.updatedAt || item.ts || "";
    if (updated) {
      bits.push(String(updated));
    }
    return bits.join(" · ");
  }

  function normalizeSessions(data) {
    if (Array.isArray(data)) {
      return data;
    }
    if (data && Array.isArray(data.sessions)) {
      return data.sessions;
    }
    if (data && Array.isArray(data.items)) {
      return data.items;
    }
    return [];
  }

  function normalizeMessages(data) {
    if (Array.isArray(data)) {
      return data;
    }
    if (data && Array.isArray(data.messages)) {
      return data.messages;
    }
    return [];
  }

  function applyMessages(rows) {
    var i;
    var msg;
    state.messages = [];
    for (i = 0; i < rows.length; i += 1) {
      msg = rows[i];
      state.messages.push({
        role: String(msg.role || "assistant"),
        text: String(msg.text || ""),
        ts: msg.ts,
      });
    }
  }

  function gateFailedBanner(data, fallback) {
    if (data && data.error === "gate_failed") {
      return "Gate failed.";
    }
    return fallback;
  }

  function closeSheet() {
    state.sheetOpen = false;
    $("sidebar").classList.remove("is-open");
    $("backdrop").classList.remove("is-open");
    setHidden($("backdrop"), true);
    $("menu-btn").setAttribute("aria-expanded", "false");
  }

  function openSheet() {
    state.sheetOpen = true;
    $("sidebar").classList.add("is-open");
    $("backdrop").classList.add("is-open");
    setHidden($("backdrop"), false);
    $("menu-btn").setAttribute("aria-expanded", "true");
  }

  function renderSessions() {
    var list = $("session-list");
    var empty = $("session-empty");
    var i;
    var item;
    var li;
    var btn;
    var title;
    var meta;
    var sid;
    list.textContent = "";
    if (state.sessions.length === 0) {
      setHidden(empty, false);
      return;
    }
    setHidden(empty, true);
    for (i = 0; i < state.sessions.length; i += 1) {
      item = state.sessions[i];
      sid = sessionIdOf(item);
      li = document.createElement("li");
      btn = document.createElement("button");
      btn.type = "button";
      btn.className = "session-item";
      if (sid && sid === state.sessionId) {
        btn.className += " is-active";
      }
      btn.setAttribute("data-id", sid);
      title = document.createElement("span");
      title.className = "session-item-title";
      title.textContent = sessionTitle(item);
      meta = document.createElement("span");
      meta.className = "session-item-meta";
      meta.textContent = sessionMeta(item);
      btn.appendChild(title);
      btn.appendChild(meta);
      btn.addEventListener("click", onSessionClick);
      li.appendChild(btn);
      list.appendChild(li);
    }
  }

  function currentSession() {
    var i;
    var sid;
    for (i = 0; i < state.sessions.length; i += 1) {
      sid = sessionIdOf(state.sessions[i]);
      if (sid && sid === state.sessionId) {
        return state.sessions[i];
      }
    }
    return null;
  }

  function updateHeader() {
    var item = currentSession();
    if (!state.sessionId) {
      $("chat-title").textContent = "Agent";
      $("chat-sub").textContent = "Pick or start a session";
      return;
    }
    $("chat-title").textContent = item ? sessionTitle(item) : state.sessionId;
    $("chat-sub").textContent = item
      ? sessionMeta(item) || state.sessionId
      : state.sessionId;
  }

  function paintMessage(role, text, streaming) {
    var wrap = document.createElement("article");
    var roleEl;
    var body;
    var bubble;
    wrap.className = role === "user" ? "msg msg-user" : "msg msg-assistant";
    if (role === "user") {
      bubble = document.createElement("div");
      bubble.className = "msg-user-bubble";
      bubble.innerHTML = renderMessageHtml(text);
      wrap.appendChild(bubble);
    } else {
      roleEl = document.createElement("div");
      roleEl.className = "msg-role";
      roleEl.textContent = "Agent";
      body = document.createElement("div");
      body.className = "msg-assistant-body";
      body.innerHTML = renderMessageHtml(text);
      if (streaming) {
        appendCaret(body);
      }
      wrap.appendChild(roleEl);
      wrap.appendChild(body);
      state.lastAssistantEl = body;
    }
    return wrap;
  }

  function appendCaret(el) {
    var caret = document.createElement("span");
    caret.className = "stream-caret";
    caret.setAttribute("aria-hidden", "true");
    el.appendChild(caret);
  }

  function paintLastAssistant() {
    var last;
    var i;
    if (!state.lastAssistantEl) {
      return;
    }
    last = null;
    for (i = state.messages.length - 1; i >= 0; i -= 1) {
      if (state.messages[i].role === "assistant") {
        last = state.messages[i];
        break;
      }
    }
    if (!last) {
      return;
    }
    state.lastAssistantEl.innerHTML = renderMessageHtml(last.text || "");
    if (state.streaming) {
      appendCaret(state.lastAssistantEl);
    }
  }

  function renderTranscript() {
    var root = $("transcript");
    var i;
    var msg;
    var role;
    var empty;
    root.textContent = "";
    state.lastAssistantEl = null;
    if (!state.sessionId) {
      empty = document.createElement("p");
      empty.className = "transcript-empty";
      empty.textContent = "Start a session or pick one from the list.";
      root.appendChild(empty);
      return;
    }
    if (state.messages.length === 0 && !state.streaming) {
      empty = document.createElement("p");
      empty.className = "transcript-empty";
      empty.textContent = "Send a message to start this run.";
      root.appendChild(empty);
      return;
    }
    for (i = 0; i < state.messages.length; i += 1) {
      msg = state.messages[i];
      role = String(msg.role || "assistant");
      root.appendChild(
        paintMessage(
          role,
          msg.text || "",
          state.streaming &&
            role === "assistant" &&
            i === state.messages.length - 1
        )
      );
    }
    root.scrollTop = root.scrollHeight;
  }

  function stopEvents() {
    if (state.abort) {
      state.abort.abort();
      state.abort = null;
    }
    state.streaming = false;
    setBusy(false);
  }

  function consumeSse(buffer) {
    var parts = buffer.split("\n\n");
    var rest = parts.pop();
    var i;
    var block;
    var lines;
    var j;
    var line;
    var eventName;
    var dataLines;
    for (i = 0; i < parts.length; i += 1) {
      block = parts[i];
      eventName = "message";
      dataLines = [];
      lines = block.split("\n");
      for (j = 0; j < lines.length; j += 1) {
        line = lines[j];
        if (line.charAt(0) === ":" || line === "") {
          continue;
        }
        if (line.indexOf("event:") === 0) {
          eventName = line.slice(6).trim();
        } else if (line.indexOf("data:") === 0) {
          dataLines.push(line.slice(5).replace(/^ /, ""));
        }
      }
      if (dataLines.length > 0) {
        onSseEvent(eventName, dataLines.join("\n"));
      }
    }
    return rest;
  }

  function ensureAssistantMessage() {
    var last;
    if (state.messages.length > 0) {
      last = state.messages[state.messages.length - 1];
      if (last.role === "assistant") {
        return last;
      }
    }
    last = { role: "assistant", text: "" };
    state.messages.push(last);
    renderTranscript();
    return last;
  }

  function onSseEvent(eventName, dataText) {
    var payload;
    var chunk;
    var assistant;
    var name = eventName;
    if (name === "done" || name === "end" || name === "complete") {
      state.streaming = false;
      setBusy(false);
      paintLastAssistant();
      return;
    }
    if (name === "error") {
      payload = null;
      try {
        payload = JSON.parse(dataText);
      } catch (err) {
        payload = null;
      }
      if (payload && Array.isArray(payload.messages)) {
        applyMessages(payload.messages);
        renderTranscript();
      }
      if (payload && payload.error === "gate_failed") {
        setBanner("Gate failed.");
      } else if (payload && typeof payload.text === "string" && payload.text) {
        setBanner(payload.text);
      } else {
        setBanner(dataText || "Agent error.");
      }
      state.streaming = false;
      setBusy(false);
      paintLastAssistant();
      return;
    }
    chunk = dataText;
    try {
      payload = JSON.parse(dataText);
      if (payload && typeof payload.text === "string") {
        chunk = payload.text;
      } else if (payload && typeof payload.delta === "string") {
        chunk = payload.delta;
      }
    } catch (err) {
      chunk = dataText;
    }
    if (name !== "delta" && name !== "message") {
      return;
    }
    if (!chunk) {
      return;
    }
    assistant = ensureAssistantMessage();
    assistant.text += chunk;
    state.streaming = true;
    setBusy(true);
    bumpIdle();
    paintLastAssistant();
    $("transcript").scrollTop = $("transcript").scrollHeight;
  }

  function connectEvents(sessionId) {
    var controller;
    if (!sessionId) {
      return;
    }
    stopEvents();
    controller = new AbortController();
    state.abort = controller;
    fetch("/api/sessions/" + encodeURIComponent(sessionId) + "/events", {
      method: "GET",
      credentials: "include",
      headers: { Accept: "text/event-stream" },
      signal: controller.signal,
    })
      .then(function onSseResp(resp) {
        if (resp.status === 401) {
          showLogin("Sign in to continue.");
          return null;
        }
        if (resp.status === 404) {
          setBanner("Event stream is not available yet.");
          return null;
        }
        if (!resp.ok || !resp.body) {
          setBanner("Event stream failed (" + resp.status + ").");
          return null;
        }
        return readSseBody(resp.body, controller);
      })
      .catch(function onSseErr(err) {
        if (err && err.name === "AbortError") {
          return;
        }
        if (state.sessionId === sessionId) {
          setBanner("Lost the event stream.");
          setBusy(false);
        }
      });
  }

  async function readSseBody(body, controller) {
    var reader = body.getReader();
    var decoder = new TextDecoder();
    var buf = "";
    var result;
    while (true) {
      result = await reader.read();
      if (controller.signal.aborted) {
        return;
      }
      if (result.done) {
        if (buf) {
          consumeSse(buf + "\n\n");
        }
        state.streaming = false;
        setBusy(false);
        paintLastAssistant();
        return;
      }
      buf += decoder.decode(result.value, { stream: true });
      buf = consumeSse(buf);
    }
  }

  function loadSessions() {
    return api("/api/sessions")
      .then(function onList(resp) {
        if (resp.status === 404) {
          state.sessions = [];
          renderSessions();
          return;
        }
        if (!resp.ok) {
          setBanner("Could not load sessions (" + resp.status + ").");
          return;
        }
        return readJson(resp).then(function onData(data) {
          state.sessions = normalizeSessions(data);
          renderSessions();
          updateHeader();
        });
      })
      .catch(function onErr(err) {
        if (err && err.message === "unauthorized") {
          return;
        }
        setBanner("Could not load sessions.");
      });
  }

  function loadSession(sessionId) {
    state.sessionId = sessionId;
    updateHeader();
    renderSessions();
    return api("/api/sessions/" + encodeURIComponent(sessionId))
      .then(function onGet(resp) {
        if (resp.status === 404) {
          state.messages = [];
          renderTranscript();
          connectEvents(sessionId);
          return;
        }
        if (!resp.ok && resp.status !== 502) {
          setBanner("Could not open session (" + resp.status + ").");
          return;
        }
        return readJson(resp).then(function onData(data) {
          var rows = normalizeMessages(data);
          applyMessages(rows);
          if (resp.status === 502) {
            setBanner(gateFailedBanner(data, "Could not open session (502)."));
          } else {
            setBanner("");
          }
          renderTranscript();
          connectEvents(sessionId);
        });
      })
      .catch(function onErr(err) {
        if (err && err.message === "unauthorized") {
          return;
        }
        setBanner("Could not open session.");
      });
  }

  function onSessionClick(ev) {
    var id = ev.currentTarget.getAttribute("data-id");
    closeSheet();
    if (!id) {
      return;
    }
    loadSession(id);
  }

  function onNewSession() {
    api("/api/sessions", {
      method: "POST",
      body: JSON.stringify({}),
    })
      .then(function onCreate(resp) {
        return readJson(resp).then(function onData(data) {
          var id = sessionIdOf(data);
          if (!id && data && data.session) {
            id = sessionIdOf(data.session);
          }
          if (!resp.ok) {
            setBanner(
              gateFailedBanner(
                data,
                "Could not create a session (" + resp.status + ")."
              )
            );
            if (!id) {
              return undefined;
            }
          }
          closeSheet();
          return loadSessions().then(function afterList() {
            if (id) {
              return loadSession(id);
            }
            if (state.sessions.length > 0) {
              return loadSession(sessionIdOf(state.sessions[0]));
            }
            return undefined;
          });
        });
      })
      .catch(function onErr(err) {
        if (err && err.message === "unauthorized") {
          return;
        }
        setBanner("Could not create a session.");
      });
  }

  function autosizeComposer() {
    var el = $("composer-input");
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 120) + "px";
  }

  function sendMessage() {
    var input = $("composer-input");
    var text = String(input.value || "");
    if (!state.sessionId) {
      setBanner("Create or pick a session first.");
      return;
    }
    input.value = "";
    autosizeComposer();
    state.messages.push({ role: "user", text: text });
    state.messages.push({ role: "assistant", text: "" });
    state.streaming = true;
    setBusy(true);
    setBanner("");
    renderTranscript();
    if (!state.abort) {
      connectEvents(state.sessionId);
    }
    api("/api/sessions/" + encodeURIComponent(state.sessionId) + "/messages", {
      method: "POST",
      body: JSON.stringify({ text: text }),
    })
      .then(function onPost(resp) {
        return readJson(resp).then(function onData(data) {
          if (data && Array.isArray(data.messages)) {
            applyMessages(data.messages);
            renderTranscript();
          }
          if (!resp.ok && resp.status !== 401) {
            setBanner(
              gateFailedBanner(data, "Send failed (" + resp.status + ").")
            );
            setBusy(false);
            state.streaming = false;
            paintLastAssistant();
            return;
          }
          setBusy(false);
          state.streaming = false;
          paintLastAssistant();
        });
      })
      .catch(function onErr(err) {
        if (err && err.message === "unauthorized") {
          return;
        }
        setBanner("Send failed.");
        setBusy(false);
        state.streaming = false;
        paintLastAssistant();
      });
  }

  function onComposerSubmit(ev) {
    ev.preventDefault();
    sendMessage();
  }

  function onComposerKey(ev) {
    if (ev.key !== "Enter") {
      return;
    }
    if (ev.shiftKey) {
      return;
    }
    if (ev.isComposing) {
      return;
    }
    ev.preventDefault();
    sendMessage();
  }

  function onLoginSubmit(ev) {
    ev.preventDefault();
    var token = String($("login-token").value || "");
    if (!token) {
      showLogin("Token is required.");
      return;
    }
    fetch("/api/login", {
      method: "POST",
      credentials: "include",
      headers: jsonHeaders(true),
      body: JSON.stringify({ token: token }),
    })
      .then(function onLogin(resp) {
        if (!resp.ok) {
          showLogin("Login failed (" + resp.status + ").");
          return;
        }
        $("login-token").value = "";
        enterApp();
      })
      .catch(function onErr() {
        showLogin("Login failed.");
      });
  }

  function enterApp() {
    showApp();
    setBanner("");
    loadSessions();
  }

  function bootFromCookie() {
    return fetch("/api/sessions", {
      method: "GET",
      credentials: "include",
      headers: { Accept: "application/json" },
    })
      .then(function onBoot(resp) {
        if (resp.status === 401) {
          showLogin("");
          return;
        }
        showApp();
        if (resp.status === 404) {
          state.sessions = [];
          renderSessions();
          renderTranscript();
          return;
        }
        if (!resp.ok) {
          setBanner("Could not load sessions (" + resp.status + ").");
          renderTranscript();
          return;
        }
        return readJson(resp).then(function onData(data) {
          state.sessions = normalizeSessions(data);
          renderSessions();
          renderTranscript();
          updateHeader();
        });
      })
      .catch(function onErr() {
        showLogin("");
      });
  }

  function bind() {
    $("login-form").addEventListener("submit", onLoginSubmit);
    $("composer").addEventListener("submit", onComposerSubmit);
    $("composer-input").addEventListener("keydown", onComposerKey);
    $("composer-input").addEventListener("input", autosizeComposer);
    $("new-session").addEventListener("click", onNewSession);
    $("menu-btn").addEventListener("click", function onMenu() {
      if (state.sheetOpen) {
        closeSheet();
      } else {
        openSheet();
      }
    });
    $("backdrop").addEventListener("click", closeSheet);
    window.addEventListener("resize", syncViewport);
    if (window.visualViewport) {
      window.visualViewport.addEventListener("resize", syncViewport);
      window.visualViewport.addEventListener("scroll", syncViewport);
    }
  }

  function boot() {
    bind();
    syncViewport();
    renderTranscript();
    bootFromCookie();
  }

  globalThis.TddAgentUi = {
    escapeHtml: escapeHtml,
    parseFences: parseFences,
    renderMessageHtml: renderMessageHtml,
  };

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", boot);
    } else {
      boot();
    }
  }
})();
