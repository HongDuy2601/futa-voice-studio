// FUTA Voice Studio - desktop UI controller
// Talks to the local FastAPI sidecar at API_BASE.
const API_BASE = "http://127.0.0.1:8002";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

// ---------------- Status badge ----------------
async function checkHealth() {
  const dot = $("#statusDot"), text = $("#statusText");
  dot.classList.remove("ok", "err"); dot.classList.add("loading");
  text.textContent = "Đang kiểm tra…";
  try {
    const r = await fetch(`${API_BASE}/health`, { cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const j = await r.json();
    dot.classList.remove("loading", "err"); dot.classList.add("ok");
    text.textContent = `Sẵn sàng · ${j.device} · ${j.dtype}`;
  } catch (e) {
    dot.classList.remove("loading", "ok"); dot.classList.add("err");
    text.textContent = "Server chưa lên (đang chờ…)";
  }
}
checkHealth();
setInterval(checkHealth, 5000);

// ---------------- Tabs ----------------
$$(".tab").forEach((t) =>
  t.addEventListener("click", () => {
    $$(".tab").forEach((x) => x.classList.remove("active"));
    $$(".tab-panel").forEach((x) => x.classList.remove("active"));
    t.classList.add("active");
    $(`#panel-${t.dataset.tab}`).classList.add("active");
  })
);

// ---------------- Sliders ----------------
$("#autoStep").addEventListener("input", (e) => $("#autoStepVal").textContent = e.target.value);
$("#autoSpeed").addEventListener("input", (e) => $("#autoSpeedVal").textContent = Number(e.target.value).toFixed(2) + "x");

// ---------------- Chip groups (Voice Design) ----------------
const designChoice = { gender: null, age: null, pitch: null };
$$(".chips").forEach((group) => {
  group.addEventListener("click", (ev) => {
    const btn = ev.target.closest(".chip");
    if (!btn) return;
    const groupKey = group.dataset.group;
    // toggle: clicking the same chip again deselects it
    if (btn.classList.contains("on")) {
      btn.classList.remove("on");
      designChoice[groupKey] = null;
    } else {
      group.querySelectorAll(".chip").forEach((c) => c.classList.remove("on"));
      btn.classList.add("on");
      designChoice[groupKey] = btn.dataset.val;
    }
    refreshInstructPreview();
  });
});
function buildInstruct() {
  return ["gender", "age", "pitch"].map((k) => designChoice[k]).filter(Boolean).join(", ");
}
function refreshInstructPreview() {
  const s = buildInstruct();
  $("#instructPreview").textContent = s || "(chưa chọn thuộc tính nào)";
}

// ---------------- Toast ----------------
let toastTimer = null;
function toast(msg, kind = "") {
  const el = $("#toast");
  el.className = "toast " + kind;
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.hidden = true), 4000);
}

// ---------------- Audio player ----------------
let lastBlob = null, lastFilename = null;
const history = [];
function showAudio(blob, label, meta) {
  lastBlob = blob;
  lastFilename = label + ".wav";
  const url = URL.createObjectURL(blob);
  $("#audioEl").src = url;
  $("#playerMeta").textContent = meta;
  $("#player").hidden = false;
  $("#addHistoryBtn").hidden = false;
  // auto-play
  $("#audioEl").play().catch(() => {});
}

$("#downloadBtn").addEventListener("click", () => {
  if (!lastBlob) return;
  const url = URL.createObjectURL(lastBlob);
  const a = document.createElement("a");
  a.href = url; a.download = lastFilename;
  document.body.appendChild(a); a.click(); a.remove();
});

$("#addHistoryBtn").addEventListener("click", () => {
  if (!lastBlob) return;
  history.unshift({ blob: lastBlob, filename: lastFilename, ts: new Date(), meta: $("#playerMeta").textContent });
  renderHistory();
  toast("Đã thêm vào Lịch sử", "ok");
});

function renderHistory() {
  const list = $("#historyList");
  if (!history.length) { list.innerHTML = `<div class="empty">Chưa có audio nào.</div>`; return; }
  list.innerHTML = "";
  history.forEach((h, i) => {
    const url = URL.createObjectURL(h.blob);
    const el = document.createElement("div");
    el.className = "history-item";
    el.innerHTML = `
      <div class="ht-text">${h.filename}</div>
      <div class="ht-meta">${h.ts.toLocaleTimeString()} · ${h.meta}</div>
      <audio controls src="${url}"></audio>
    `;
    list.appendChild(el);
  });
}

// ---------------- Actions ----------------
async function callJson(path, body) {
  const r = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const txt = await r.text();
    throw new Error(txt || `HTTP ${r.status}`);
  }
  return r.blob();
}

async function callMultipart(path, formData) {
  const r = await fetch(`${API_BASE}${path}`, { method: "POST", body: formData });
  if (!r.ok) {
    const txt = await r.text();
    throw new Error(txt || `HTTP ${r.status}`);
  }
  return r.blob();
}

async function runAction(name, btn) {
  btn.disabled = true;
  const oldText = btn.textContent;
  btn.textContent = "⏳ Đang sinh…";
  const t0 = performance.now();
  try {
    let blob, meta;
    if (name === "auto") {
      const text = $("#autoText").value.trim();
      if (!text) throw new Error("Hãy nhập văn bản.");
      blob = await callJson("/tts", {
        text,
        num_step: Number($("#autoStep").value),
        speed: Number($("#autoSpeed").value),
      });
      meta = `Auto · ${text.length} ký tự`;
    } else if (name === "design") {
      const text = $("#designText").value.trim();
      const instruct = buildInstruct();
      if (!text) throw new Error("Hãy nhập văn bản.");
      if (!instruct) throw new Error("Hãy chọn ít nhất 1 thuộc tính giọng.");
      blob = await callJson("/tts/design", { text, instruct, num_step: 32 });
      meta = `Design · ${instruct}`;
    } else if (name === "clone") {
      const text = $("#cloneText").value.trim();
      const file = $("#cloneFile").files[0];
      const refText = $("#cloneRefText").value.trim();
      if (!text) throw new Error("Hãy nhập văn bản.");
      if (!file) throw new Error("Hãy chọn file audio mẫu.");
      const fd = new FormData();
      fd.append("text", text);
      fd.append("ref_audio", file);
      if (refText) fd.append("ref_text", refText);
      fd.append("num_step", "32");
      blob = await callMultipart("/tts/clone", fd);
      meta = `Clone · ${file.name}`;
    }
    const dt = ((performance.now() - t0) / 1000).toFixed(1);
    const label = `${name}_${Date.now()}`;
    showAudio(blob, label, `${meta} · ${dt}s`);
    toast(`Sinh xong trong ${dt}s`, "ok");
  } catch (e) {
    console.error(e);
    toast(String(e.message || e).slice(0, 200), "err");
  } finally {
    btn.disabled = false;
    btn.textContent = oldText;
  }
}

$$("button[data-action]").forEach((b) =>
  b.addEventListener("click", () => runAction(b.dataset.action, b))
);
