// ------------------------------------------------------------------ //
//  Resume AI — frontend logic
//  Holds the resume text in memory and streams replies from the server.
// ------------------------------------------------------------------ //

const $ = (sel) => document.querySelector(sel);

const state = {
  resume: "",          // extracted resume text
  history: [],         // [{role, content}] chat turns sent to the model
  streaming: false,
};

const els = {
  messages: $("#messages"),
  input: $("#input"),
  send: $("#send"),
  drop: $("#drop"),
  file: $("#file"),
  pasteText: $("#paste-text"),
  pasteBtn: $("#paste-btn"),
  status: $("#resume-status"),
  connDot: $("#conn-dot"),
  connText: $("#conn-text"),
  toolBtns: document.querySelectorAll(".tool-btn"),
  jdModal: $("#jd-modal"),
  jdText: $("#jd-text"),
  jdGo: $("#jd-go"),
  jdCancel: $("#jd-cancel"),
};

// ---------------- Connection status ----------------
async function checkConfig() {
  try {
    const r = await fetch("/api/config");
    const c = await r.json();
    if (c.configured) {
      els.connDot.className = "dot ok";
      els.connText.textContent = `${c.provider} · ${c.model}`;
    } else {
      els.connDot.className = "dot bad";
      els.connText.textContent = "No API key — see README";
    }
  } catch {
    els.connDot.className = "dot bad";
    els.connText.textContent = "Server offline";
  }
}

// ---------------- Rendering ----------------
function addMessage(role, text = "") {
  const wrap = document.createElement("div");
  wrap.className = `msg ${role}`;
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML = render(text);
  wrap.appendChild(bubble);
  els.messages.appendChild(wrap);
  scrollDown();
  return bubble;
}

// tiny, safe markdown-ish renderer (escape first, then a few patterns)
function render(text) {
  const esc = text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
  return esc
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/`(.+?)`/g, "<code>$1</code>")
    .replace(/\n{2,}/g, "</p><p>")
    .replace(/\n/g, "<br>")
    .replace(/^/, "<p>")
    .replace(/$/, "</p>");
}

function scrollDown() {
  els.messages.scrollTop = els.messages.scrollHeight;
}

// ---------------- Streaming a reply ----------------
async function streamReply(url, payload) {
  if (state.streaming) return;
  state.streaming = true;
  setBusy(true);

  const bubble = addMessage("bot", "");
  bubble.classList.add("cursor");
  let full = "";

  try {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (!res.ok || !res.body) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error || `Request failed (${res.status})`);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const events = buffer.split("\n\n");
      buffer = events.pop();  // keep incomplete tail

      for (const evt of events) {
        const line = evt.replace(/^data: /, "").trim();
        if (!line) continue;
        let data;
        try { data = JSON.parse(line); } catch { continue; }

        if (data.error) { full += `\n\n⚠️ ${data.error}`; }
        else if (data.t) { full += data.t; }
        bubble.innerHTML = render(full);
        scrollDown();
      }
    }
  } catch (e) {
    full += `\n\n⚠️ ${e.message}`;
    bubble.innerHTML = render(full);
  } finally {
    bubble.classList.remove("cursor");
    state.streaming = false;
    setBusy(false);
    if (full.trim()) state.history.push({ role: "assistant", content: full });
  }
}

function setBusy(busy) {
  els.send.disabled = busy;
  els.input.disabled = busy;
  els.toolBtns.forEach((b) => (b.disabled = busy));
}

// ---------------- Chat send ----------------
function sendChat() {
  const text = els.input.value.trim();
  if (!text || state.streaming) return;

  addMessage("user", text);
  state.history.push({ role: "user", content: text });
  els.input.value = "";
  autoGrow();

  streamReply("/api/chat", {
    resume: state.resume,
    messages: state.history,
  });
}

// ---------------- Tools ----------------
function runTool(tool, extra = "") {
  if (!state.resume) {
    addMessage("bot", "⚠️ Upload or paste your resume first, then try that tool.");
    return;
  }
  const labels = {
    analyze: "Analyze & score my resume",
    improve: "Improve my resume bullets",
    recruiter: "Give me the recruiter's view",
    tailor: "Tailor my resume to this job",
  };
  addMessage("user", labels[tool] || tool);
  streamReply("/api/tool", { resume: state.resume, tool, extra });
}

// ---------------- Resume loading ----------------
function setResume(text, name) {
  state.resume = text;
  els.status.classList.add("loaded");
  const kb = (text.length / 1024).toFixed(1);
  els.status.textContent = `✓ Loaded${name ? ` “${name}”` : ""} — ${text.length.toLocaleString()} chars (${kb} KB)`;
}

async function uploadFile(file) {
  els.status.classList.remove("loaded");
  els.status.textContent = `Reading “${file.name}”…`;
  const fd = new FormData();
  fd.append("file", file);
  try {
    const r = await fetch("/api/upload", { method: "POST", body: fd });
    const data = await r.json();
    if (!r.ok) throw new Error(data.error || "Upload failed");
    setResume(data.text, data.filename);
    addMessage("bot", `Got your resume (“${data.filename}”). Ask me anything, or use a tool on the left.`);
  } catch (e) {
    els.status.textContent = `⚠️ ${e.message}`;
  }
}

// ---------------- Wiring ----------------
function autoGrow() {
  els.input.style.height = "auto";
  els.input.style.height = Math.min(els.input.scrollHeight, 160) + "px";
}

els.send.addEventListener("click", sendChat);
els.input.addEventListener("input", autoGrow);
els.input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendChat(); }
});

els.drop.addEventListener("click", () => els.file.click());
els.file.addEventListener("change", (e) => { if (e.target.files[0]) uploadFile(e.target.files[0]); });
["dragover", "dragenter"].forEach((ev) =>
  els.drop.addEventListener(ev, (e) => { e.preventDefault(); els.drop.classList.add("hover"); }));
["dragleave", "drop"].forEach((ev) =>
  els.drop.addEventListener(ev, (e) => { e.preventDefault(); els.drop.classList.remove("hover"); }));
els.drop.addEventListener("drop", (e) => { if (e.dataTransfer.files[0]) uploadFile(e.dataTransfer.files[0]); });

els.pasteBtn.addEventListener("click", () => {
  const t = els.pasteText.value.trim();
  if (t.length < 20) { els.status.textContent = "⚠️ That looks too short to be a resume."; return; }
  setResume(t, "pasted text");
  addMessage("bot", "Got your pasted resume. Ask away, or use a tool on the left.");
});

els.toolBtns.forEach((b) =>
  b.addEventListener("click", () => {
    const tool = b.dataset.tool;
    if (tool === "tailor") { openJd(); return; }
    runTool(tool);
  }));

// Tailor modal
function openJd() {
  if (!state.resume) { addMessage("bot", "⚠️ Upload or paste your resume first."); return; }
  els.jdModal.hidden = false;
  els.jdText.focus();
}
els.jdCancel.addEventListener("click", () => (els.jdModal.hidden = true));
els.jdModal.addEventListener("click", (e) => { if (e.target === els.jdModal) els.jdModal.hidden = true; });
els.jdGo.addEventListener("click", () => {
  const jd = els.jdText.value.trim();
  els.jdModal.hidden = true;
  runTool("tailor", jd);
});

checkConfig();
