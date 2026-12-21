// 靜態角色資料（0 Groq 額度）
const CH = {
  penguin: {
    n: "企鵝糕點師",
    role: "慶典主廚",
    img: "assets/penguin_baker_exact.svg",
    bio: "負責製作慶典壓軸的特大號布丁，個性急躁又熱心，似乎對冷藏室附近的動靜很敏感。",
    hi: "（抖了抖）哎呀哎呀，偵探你好！我的特大號布丁不見了，明天慶典怎麼辦啊！"
  },
  owl: {
    n: "貓頭鷹管理員",
    role: "鎮公所夜班管理員",
    img: "assets/owl_administrator.svg",
    bio: "負責保管冷藏室鑰匙與夜間巡邏，寡言冷靜，是今晚 22:00 第一個發現布丁失竊的人。",
    hi: "……嗯。有事嗎。今晚十點巡邏時，我發現冷藏室空了。"
  },
  monkey: {
    n: "猴子送貨員",
    role: "鎮上快遞員",
    img: "assets/monkey_courier.svg",
    bio: "整天在迷霧鎮大街小巷穿梭送貨，嘴甜反應快，熟知鎮公所周遭的每條小路。",
    hi: "（拍胸脯）嘿！偵探！相信我啦，我只是個送貨的，我什麼都不知道！"
  },
  turtle: {
    n: "烏龜鎮長",
    role: "迷霧鎮鎮長",
    img: "assets/turtle_mayor.svg",
    bio: "說話不疾不徐的老鎮長，非常在意慶典能否體面舉行，對鎮公所的大小事務都略知一二。",
    hi: "容我慢慢說……歡迎來到迷霧鎮，偵探快幫我們低調找回布丁吧！"
  },
  rabbit: {
    n: "兔子警察",
    role: "迷霧鎮巡邏警員",
    img: "assets/rabbit_police.svg",
    bio: "總是咬著紅蘿蔔、自信滿滿的警員，負責鎮公所周邊的夜間治安巡邏。",
    hi: "（喀滋咬一口紅蘿蔔）哈囉偵探！小案子交給我包準沒事啦！"
  }
};

const $ = s => document.querySelector(s);
let cur = "penguin";
let log = JSON.parse(localStorage.getItem("misty_log") || "{}");
let isSaved = Boolean(localStorage.getItem("misty_log"));
let isSending = false;
const seenClues = new Set();
let confessed = JSON.parse(localStorage.getItem("misty_confessed") || "{}");
let toastTimer = null;

Object.keys(CH).forEach(c => { log[c] = log[c] || []; });

// ---------------- 畫面切換 ----------------
function showScreen(name) {
  ["title", "roster", "dialogue"].forEach(s => {
    $("#screen-" + s).classList.toggle("hide", s !== name);
  });
}

// ---------------- 存檔控制（1.A：保留上次存檔點，不清空既有 localStorage） ----------------
function save() {
  localStorage.setItem("misty_log", JSON.stringify(log));
  localStorage.setItem("misty_confessed", JSON.stringify(confessed));
  isSaved = true;
  $("#saveBtn").textContent = "✅ 已存檔";
}
$("#saveBtn").onclick = save;
if (isSaved) {
  $("#saveBtn").textContent = "✅ 已存檔";
}

// ---------------- 1. 標題頁 → 角色介紹頁 ----------------
$("#btn-enter").onclick = () => showScreen("roster");
$("#btn-roster").onclick = () => {
  closeInputOverlay();
  showScreen("roster");
};

// ---------------- 2. 建立五位角色介紹卡片 & 指控選單 ----------------
const rosterGrid = $("#roster-grid");
for (const [k, c] of Object.entries(CH)) {
  const card = document.createElement("div");
  card.className = "char-card";
  card.innerHTML = `
    <img src="${c.img}" alt="${c.n}">
    <div class="c-role">${c.role}</div>
    <div class="c-name">${c.n}</div>
    <p class="c-bio">${c.bio}</p>
    <span class="c-cta">開始對話</span>
  `;
  card.onclick = () => {
    cur = k;
    renderDialogue();
    showScreen("dialogue");
  };
  rosterGrid.appendChild(card);

  const o = document.createElement("option");
  o.value = k;
  o.textContent = "主謀：" + c.n;
  $("#sus").appendChild(o);

  const o2 = document.createElement("option");
  o2.value = k;
  o2.textContent = "共犯：" + c.n;
  $("#accom").appendChild(o2);
}

// ---------------- 3. 頂部中央角色切換列 ----------------
function renderSwitcher() {
  const wrap = $("#top-switcher");
  wrap.innerHTML = "";
  for (const [k, c] of Object.entries(CH)) {
    const btn = document.createElement("button");
    btn.className = "sw-btn" + (k === cur ? " on" : "");
    btn.innerHTML = `<img src="${c.img}" alt="${c.n}"><span>${c.n}</span>`;
    btn.onclick = () => {
      cur = k;
      closeInputOverlay();
      renderDialogue();
    };
    wrap.appendChild(btn);
  }
}

function setEngineBadge(engineName) {
  const nameEl = $("#dialog-name");
  if (!nameEl) return;
  let badge = $("#dialog-engine-badge");
  if (!badge) {
    badge = document.createElement("span");
    badge.id = "dialog-engine-badge";
    badge.style.cssText = "margin-left:8px;padding:1px 7px;border-radius:999px;font-size:11px;font-weight:500;background:rgba(230,190,106,0.16);border:1px solid rgba(230,190,106,0.4);color:#f3d285;vertical-align:middle;";
    nameEl.insertAdjacentElement("afterend", badge);
  }
  if (engineName && engineName.startsWith("mock")) {
    badge.textContent = "⚡ 離線規則回覆";
    badge.style.display = "inline-block";
  } else {
    badge.textContent = "";
    badge.style.display = "none";
  }
}

// ---------------- 對話畫面渲染 ----------------
function renderDialogue() {
  renderSwitcher();
  const c = CH[cur];
  $("#char-portrait").src = c.img;
  $("#char-portrait").alt = c.n;
  $("#dialog-name").textContent = c.n;
  $("#input-target-label").textContent = `向「${c.n}」提問（Enter 送出，Esc 關閉）`;

  const charReplies = log[cur].filter(m => m.role === "char");
  const lastObj = charReplies.length ? charReplies[charReplies.length - 1] : null;
  const latest = lastObj ? lastObj.text : c.hi;
  $("#dialog-text").textContent = latest;
  setEngineBadge(lastObj ? lastObj.engine : "");
}

// ---------------- 右上角「新線索!」提示 ----------------
function triggerClueToast() {
  const toast = $("#clue-toast");
  toast.classList.remove("show");
  void toast.offsetWidth; // reflow to restart animation
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 3200);
}

function checkNewClues(charId, resp) {
  let foundNew = false;
  const retrieved = resp.retrieved || [];
  for (const item of retrieved) {
    // 只有【我知道的】或【秘密】屬於有價值的線索
    if (item.includes("【我知道的】") || item.includes("【秘密】")) {
      const key = `${charId}:${item}`;
      if (!seenClues.has(key)) {
        seenClues.add(key);
        foundNew = true;
      }
    }
  }
  const st = resp.state || {};
  if (st.open) {
    const k = `${charId}:open`;
    if (!seenClues.has(k)) {
      seenClues.add(k);
      foundNew = true;
    }
  }
  if (st.slip_now) {
    const k = `${charId}:slip`;
    if (!seenClues.has(k)) {
      seenClues.add(k);
      foundNew = true;
    }
  }
  if (foundNew) triggerClueToast();
}

// ---------------- 半透明黑幕輸入框控制 ----------------
function openInputOverlay() {
  if (isSending) return;
  $("#input-overlay").classList.remove("hide");
  $("#q").focus();
}
function closeInputOverlay() {
  $("#input-overlay").classList.add("hide");
}

$("#dialog-box").onclick = e => {
  if (e.target.closest("#input-overlay")) return;
  openInputOverlay();
};
$("#btn-cancel-input").onclick = e => {
  e.stopPropagation();
  closeInputOverlay();
};

// ---------------- 送出對話 ----------------
async function post(url, body) {
  const r = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  let data = null;
  try {
    data = await r.json();
  } catch (err) {
    throw new Error(`伺服器回應格式錯誤（HTTP ${r.status}）`);
  }
  if (!r.ok) {
    throw new Error((data && data.error) || `請求失敗（HTTP ${r.status}）`);
  }
  return data;
}

async function send() {
  const q = $("#q").value.trim();
  if (!q || isSending) return;
  const reqChar = cur;
  isSending = true;
  $("#q").value = "";
  closeInputOverlay();
  $("#dialog-text").textContent = "（思考中…）";

  try {
    const otherConfessed = reqChar === "monkey" ? Boolean(confessed.rabbit) : reqChar === "rabbit" ? Boolean(confessed.monkey) : false;
    const r = await post("/api/chat", { char: reqChar, message: q, history: log[reqChar], other_confessed: otherConfessed });
    const text = r.reply || ("（錯誤）" + (r.error || "角色暫時沒有回應，請再問一次"));
    if (r.state && r.state.phase === "collapse") confessed[reqChar] = true;
    if (cur === reqChar) {
      $("#dialog-text").textContent = text;
      setEngineBadge(r.engine || "");
    }
    log[reqChar].push({ role: "user", text: q }, { role: "char", text, dst: r.dst || [], engine: r.engine || "" });
    isSaved = false;
    $("#saveBtn").textContent = "💾 存檔";
    checkNewClues(reqChar, r);
  } catch (err) {
    if (cur === reqChar) $("#dialog-text").textContent = "（連線失敗，請確認伺服器是否運作中）";
  } finally {
    isSending = false;
  }
}

$("#send").onclick = send;
$("#q").onkeydown = e => {
  if (e.key === "Enter") send();
  if (e.key === "Escape") closeInputOverlay();
};

// ---------------- 彈窗：對話紀錄 / 偵探筆記 / 指控 ----------------
document.querySelectorAll("[data-close]").forEach(btn => {
  btn.onclick = () => $("#" + btn.dataset.close).classList.add("hide");
});

$("#btn-hist").onclick = () => {
  const c = CH[cur];
  $("#hist-title").textContent = `📜 與「${c.n}」的對話紀錄`;
  const body = $("#hist-body");
  body.innerHTML = "";
  const items = [{ role: "char", text: c.hi }, ...log[cur]];
  items.forEach(m => {
    const div = document.createElement("div");
    div.className = "hist-item" + (m.role === "user" ? " me" : "");
    div.textContent = (m.role === "user" ? "偵探：" : `${c.n}：`) + m.text;
    body.appendChild(div);
  });
  $("#modal-hist").classList.remove("hide");
};

// ---------------- 偵探筆記：解析與翻頁筆記本渲染 ----------------
const NOTE_TABS = [
  { id: "overview", label: "總覽", icon: "📌" },
  { id: "penguin", label: "企鵝" },
  { id: "owl", label: "貓頭鷹" },
  { id: "monkey", label: "猴子" },
  { id: "turtle", label: "烏龜" },
  { id: "rabbit", label: "兔子" }
];

const CHAR_ALIAS = [
  ["penguin", /企鵝/],
  ["owl", /貓頭鷹/],
  ["monkey", /猴子/],
  ["turtle", /烏龜/],
  ["rabbit", /兔子/]
];

let lastNotesData = null;
let lastNotesKey = "";
let curNoteTab = "overview";

function getNotesCacheKey() {
  return Object.keys(log).sort().map(c => `${c}:${log[c].length}`).join("|");
}

function resolveCharId(text) {
  for (const [id, re] of CHAR_ALIAS) {
    if (re.test(text)) return id;
  }
  return null;
}

function formatNoteInline(raw) {
  let html = escapeHtml(raw);
  // 粗體 **...**（允許非貪婪匹配）
  html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  // 斜體 *...*
  html = html.replace(/(?<!\*)\*([^*\n]+?)\*(?!\*)/g, "<em>$1</em>");
  // 清除任何未成對或殘留的星號（避免出現 *最新狀態**：）
  html = html.replace(/\*+/g, "");
  // 時間點高亮（例如 20:40、21:00–21:30、21:00-21:30）
  html = html.replace(/(\d{1,2}[:：]\d{2}(?:\s*[–\-~～]\s*\d{1,2}[:：]\d{2})?)/g, '<span class="nb-time">$1</span>');
  // [[角色名]] 轉為可點擊角色標籤
  html = html.replace(/\[\[([^\]]+)\]\]/g, (_, name) => {
    const cid = resolveCharId(name);
    if (cid) {
      return `<button type="button" class="nb-ref" data-jump-char="${cid}">🔗 ${name}</button>`;
    }
    return `<span class="nb-ref">${name}</span>`;
  });
  return html;
}

function splitTableRow(line) {
  return line
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map(cell => cell.trim());
}

function isTableSep(line) {
  return /^\|?(?:\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?$/.test(line);
}

function isTableRow(line) {
  return /^\|.*\|$/.test(line) && !isTableSep(line);
}

function isHrLine(line) {
  return /^(-{3,}|\*{3,}|_{3,})$/.test(line);
}

function parseNotes(raw) {
  const text = (raw || "").replace(/\r\n/g, "\n").trim();
  const lines = text.split("\n");
  const data = {
    conflicts: [],
    clues: [],
    nextSteps: [],
    chars: { penguin: [], owl: [], monkey: [], turtle: [], rabbit: [] }
  };

  let section = null;
  let pendingTable = [];

  const flushTable = () => {
    if (!pendingTable.length || !section) {
      pendingTable = [];
      return;
    }
    const tableObj = {
      type: "table",
      headers: pendingTable[0],
      rows: pendingTable.slice(1)
    };
    if (section === "conflicts") {
      data.conflicts.push(tableObj);
    } else if (section === "clues") {
      data.clues.push(tableObj);
    } else if (section === "nextSteps") {
      data.nextSteps.push(tableObj);
    } else if (data.chars[section]) {
      data.chars[section].push(tableObj);
    }
    pendingTable = [];
  };

  for (const rawLine of lines) {
    const trimmed = rawLine.trim();
    if (!trimmed) {
      flushTable();
      continue;
    }
    if (/^##\s+/.test(trimmed) && /偵探筆記/.test(trimmed)) {
      flushTable();
      continue;
    }

    // 偵測 ### 標題
    if (/^###?\s+/.test(trimmed)) {
      flushTable();
      const heading = trimmed.replace(/^#{1,6}\s+/, "").trim();
      if (/矛盾/.test(heading)) {
        section = "conflicts";
      } else if (/線索/.test(heading)) {
        section = "clues";
      } else if (/下一步|建議/.test(heading)) {
        section = "nextSteps";
      } else {
        const cid = resolveCharId(heading);
        section = cid || null;
      }
      continue;
    }

    if (!section) continue;

    // 忽略純分隔線 --- / *** / ___
    if (isHrLine(trimmed)) {
      flushTable();
      continue;
    }

    // 表格分隔行 |---|---|---| 直接跳過，保留同一個表格
    if (isTableSep(trimmed)) {
      continue;
    }

    // 表格資料行 | col1 | col2 |
    if (isTableRow(trimmed)) {
      pendingTable.push(splitTableRow(trimmed));
      continue;
    }

    flushTable();

    const isSub = /^\s{2,}[-*•]\s+/.test(rawLine);
    // 必須在符號後有空白，避免誤刪 **粗體** 開頭的 *
    const cleaned = trimmed.replace(/^[-*•]\s+/, "");
    if (!cleaned || isHrLine(cleaned)) continue;

    if (section === "conflicts") {
      data.conflicts.push(cleaned);
    } else if (section === "clues") {
      data.clues.push(cleaned);
    } else if (section === "nextSteps") {
      data.nextSteps.push(cleaned);
    } else if (data.chars[section]) {
      data.chars[section].push({ text: cleaned, sub: isSub });
    }
  }
  flushTable();
  return data;
}

function normalizeStructuredNotes(raw) {
  // 支援新格式（後端直接回傳 JSON 物件）與舊格式（Markdown 字串相容）
  if (raw && typeof raw === "object" && raw.chars) {
    return {
      mode: raw.mode || "llm",
      note_banner: raw.note_banner || "",
      conflicts: Array.isArray(raw.conflicts) ? raw.conflicts : [],
      clues: Array.isArray(raw.clues) ? raw.clues : [],
      nextSteps: Array.isArray(raw.nextSteps) ? raw.nextSteps : [],
      chars: raw.chars
    };
  }
  return parseNotes(typeof raw === "string" ? raw : "");
}

function isCharVisited(charId, data) {
  if (log[charId] && log[charId].length > 0) return true;
  const entry = data && data.chars && data.chars[charId];
  if (!entry) return false;
  if (!Array.isArray(entry) && typeof entry === "object") {
    return Boolean(entry.visited);
  }
  if (!entry.length) return false;
  return !entry.every(it => it.type !== "table" && /尚未訪談/.test(it.text));
}

function renderTableHtml(table) {
  const thead = table.headers.length
    ? `<thead><tr>${table.headers.map(h => `<th>${formatNoteInline(h)}</th>`).join("")}</tr></thead>`
    : "";
  const tbody = table.rows.length
    ? `<tbody>${table.rows.map(row => `<tr>${row.map(cell => `<td>${formatNoteInline(cell)}</td>`).join("")}</tr>`).join("")}</tbody>`
    : "";
  return `<div class="nb-table-wrap"><table class="nb-table">${thead}${tbody}</table></div>`;
}

function renderMixedItems(items) {
  const parts = [];
  let listBuf = [];
  const flushList = () => {
    if (!listBuf.length) return;
    parts.push(`<ul class="nb-list">${listBuf.join("")}</ul>`);
    listBuf = [];
  };
  for (const it of items) {
    if (it && it.type === "table") {
      flushList();
      parts.push(renderTableHtml(it));
    } else if (typeof it === "string") {
      listBuf.push(`<li>${formatNoteInline(it)}</li>`);
    } else if (it && typeof it.text === "string") {
      listBuf.push(`<li class="${it.sub ? "sub" : ""}">${formatNoteInline(it.text)}</li>`);
    }
  }
  flushList();
  return parts.join("");
}

function renderCompactCharCard(entry) {
  const timeline = Array.isArray(entry.timeline) ? entry.timeline : [];
  const nextQ = Array.isArray(entry.next_questions) ? entry.next_questions : [];
  const susp = (entry.suspicious || "").trim();

  const tlHtml = timeline.length
    ? `<div class="nb-section"><h4 class="nb-section-head">🕒 時間線證詞</h4>${renderMixedItems(timeline)}</div>`
    : "";
  const suspHtml = susp
    ? `<div class="nb-section"><h4 class="nb-section-head">👀 態度與可疑點</h4><div class="nb-conflict-card" style="border-color:rgba(230,190,106,0.35);background:rgba(230,190,106,0.08);">${formatNoteInline(susp)}</div></div>`
    : "";
  const nqHtml = nextQ.length
    ? `<div class="nb-section"><h4 class="nb-section-head">❓ 建議追問</h4>${renderMixedItems(nextQ)}</div>`
    : "";
  return tlHtml + suspHtml + nqHtml;
}

function buildNotePageHtml(data, tabId) {
  const bannerHtml = data.note_banner
    ? `<div class="nb-banner" style="margin-bottom:12px;padding:6px 12px;border-radius:8px;font-size:13px;background:rgba(230,190,106,0.14);border:1px solid rgba(230,190,106,0.4);color:#f5d58a;">${escapeHtml(data.note_banner)}</div>`
    : "";

  if (tabId === "overview") {
    const conflictItems = (data.conflicts || []).filter(c => (c && c.type === "table") || !/^（?目前尚未發現矛盾/.test(c));
    const conflictHtml = conflictItems.length
      ? conflictItems.map(c => (c && c.type === "table") ? renderTableHtml(c) : `<div class="nb-conflict-card">${formatNoteInline(c)}</div>`).join("")
      : `<div class="nb-empty" style="padding:16px;">目前尚未發現證詞矛盾，繼續交叉訪談居民吧！</div>`;

    const clueItems = (data.clues || []).filter(c => (c && c.type === "table") || !/^（?尚無/.test(c));
    const clueHtml = clueItems.length
      ? renderMixedItems(clueItems)
      : `<div class="nb-empty" style="padding:14px;">尚未收集到具體線索。</div>`;

    const nextHtml = (data.nextSteps || []).length
      ? renderMixedItems(data.nextSteps)
      : `<div class="nb-empty" style="padding:14px;">比對現有矛盾後，就可以提出指控了！</div>`;

    return `
      ${bannerHtml}
      <div class="nb-section">
        <h4 class="nb-section-head">⚠️ 證詞矛盾</h4>
        ${conflictHtml}
      </div>
      <div class="nb-section">
        <h4 class="nb-section-head">🔎 線索清單</h4>
        ${clueHtml}
      </div>
      <div class="nb-section">
        <h4 class="nb-section-head">❓ 下一步建議</h4>
        ${nextHtml}
      </div>
    `;
  }

  const c = CH[tabId];
  const entry = data.chars && data.chars[tabId];
  const visited = isCharVisited(tabId, data);
  const isStructured = entry && !Array.isArray(entry) && typeof entry === "object";
  const statusBadge = isStructured && entry.status
    ? `<span class="nb-status-badge" style="display:inline-block;margin-left:8px;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:600;background:rgba(230,190,106,0.2);border:1px solid rgba(230,190,106,0.5);color:#ffe4a0;">${escapeHtml(entry.status)}</span>`
    : "";

  let bodyHtml = "";
  if (!visited) {
    bodyHtml = `<div class="nb-empty">尚未訪談「${escapeHtml(c.n)}」，先去和這位居民聊聊吧！</div>`;
  } else if (isStructured) {
    bodyHtml = renderCompactCharCard(entry) || `<div class="nb-empty">已訪談「${escapeHtml(c.n)}」，可點擊「整理最新證詞」更新內容。</div>`;
  } else {
    const items = Array.isArray(entry) ? entry : [];
    bodyHtml = items.length
      ? renderMixedItems(items)
      : `<div class="nb-empty">已訪談「${escapeHtml(c.n)}」，可點擊「整理最新證詞」更新內容。</div>`;
  }

  return `
    ${bannerHtml}
    <div class="nb-char-header">
      <img src="${c.img}" alt="${escapeHtml(c.n)}">
      <div>
        <div class="nb-char-title">${escapeHtml(c.n)}${statusBadge}</div>
        <div class="nb-char-role">${escapeHtml(c.role)}</div>
      </div>
    </div>
    ${bodyHtml}
  `;
}

function renderNotebook(data, targetTab = "overview", flipDir = "") {
  const wrap = $("#notes");
  wrap.className = "";
  curNoteTab = targetTab;

  const tabsHtml = NOTE_TABS.map(t => {
    const isActive = t.id === curNoteTab;
    const unvisited = t.id !== "overview" && !isCharVisited(t.id, data);
    const iconHtml = t.id === "overview"
      ? `<span>${t.icon}</span>`
      : `<img src="${CH[t.id].img}" alt="${t.label}">`;
    return `<button type="button" class="nb-tab ${isActive ? "active" : ""} ${unvisited ? "unvisited" : ""}" data-note-tab="${t.id}">${iconHtml}<span>${t.label}</span></button>`;
  }).join("");

  const flipClass = flipDir === "next" ? "flip-next" : flipDir === "prev" ? "flip-prev" : "";
  wrap.innerHTML = `
    <div class="nb-tabs">${tabsHtml}</div>
    <div class="nb-stage">
      <div class="nb-page ${flipClass}" id="nb-page">
        ${buildNotePageHtml(data, curNoteTab)}
      </div>
    </div>
  `;

  const switchTab = nextId => {
    if (nextId === curNoteTab) return;
    const oldIdx = NOTE_TABS.findIndex(t => t.id === curNoteTab);
    const newIdx = NOTE_TABS.findIndex(t => t.id === nextId);
    renderNotebook(data, nextId, newIdx > oldIdx ? "next" : "prev");
  };

  wrap.querySelectorAll("[data-note-tab]").forEach(btn => {
    btn.onclick = () => switchTab(btn.dataset.noteTab);
  });
  wrap.querySelectorAll("[data-jump-char]").forEach(btn => {
    btn.onclick = () => switchTab(btn.dataset.jumpChar);
  });
}

$("#btn-notes").onclick = () => {
  if (lastNotesData) {
    renderNotebook(lastNotesData, curNoteTab);
  }
  $("#modal-notes").classList.remove("hide");
};
let isMakingNotes = false;
$("#mkn").onclick = async () => {
  if (isMakingNotes) return;
  const btn = $("#mkn");
  const wrap = $("#notes");
  const key = getNotesCacheKey();
  // 僅在上一版為 LLM 結構化整理時命中快取；若為快速規則整理則允許直接重試 AI 整理
  if (lastNotesData && lastNotesData.mode === "llm" && lastNotesKey === key) {
    renderNotebook(lastNotesData, curNoteTab);
    return;
  }
  const prevData = lastNotesData;
  isMakingNotes = true;
  btn.disabled = true;
  const oldLabel = btn.textContent;
  btn.textContent = "📒 整理中…";
  if (!prevData) {
    wrap.className = "nb-empty";
    wrap.textContent = "📒 正在整理最新證詞…";
  }
  try {
    const r = await post("/api/notes", { transcripts: log });
    if (r.notes) {
      lastNotesData = normalizeStructuredNotes(r.notes);
      lastNotesKey = key;
      renderNotebook(lastNotesData, "overview", "next");
    } else if (prevData) {
      renderNotebook(prevData, curNoteTab);
    } else {
      wrap.textContent = r.error || "無法整理筆記";
    }
  } catch (err) {
    if (prevData) {
      renderNotebook({ ...prevData, note_banner: `⚠️ ${err.message || "連線失敗"}（已保留上一版筆記）` }, curNoteTab);
    } else {
      wrap.textContent = err.message || "連線失敗，無法整理筆記";
    }
  } finally {
    isMakingNotes = false;
    btn.disabled = false;
    btn.textContent = oldLabel;
  }
};

// ---------------- 指控結局解析與美編 ----------------
const EVIDENCE_META = {
  A: "企鵝 20:40 目擊猴子扛大箱子走向後門",
  B: "烏龜證詞：猴子曾打聽鑰匙位置、兔子在旁打圓場",
  C: "管理室鑰匙掛反／鎮公所後門微開",
  E: "猴子失言說出鑰匙就掛在牌子旁邊",
  L: "猴子 19:00 回家睡覺說謊矛盾",
  F: "兔子宣稱停在門口巡邏，但烏龜 21:10 沒看到車",
  G: "貓頭鷹 21:15 在反方向河邊看到兔子巡邏車",
  K: "兔子 22:00 急著推給野貓、催促草草結案",
  H: "猴子崩潰認罪並交代布丁藏在自家倉庫",
  I: "兔子崩潰認罪並交代放風與鄰鎮變賣平分"
};

function scoreToGrade(score) {
  if (score >= 80) return "S";
  if (score >= 60) return "A";
  if (score >= 40) return "B";
  if (score >= 20) return "C";
  return "D";
}

function stripMd(s) {
  return (s || "")
    .replace(/^#{1,6}\s*/, "")
    .replace(/\*\*/g, "")
    .replace(/^[-*•]\s*/, "")
    .trim();
}

function parseVerdict(raw) {
  // 支援新格式（後端直接回傳結構化 JSON 物件）
  if (raw && typeof raw === "object" && Array.isArray(raw.valid_evidences)) {
    const validSet = new Set(raw.valid_evidences.map(c => String(c).trim().toUpperCase()));
    const score = Math.max(0, Math.min(100, parseInt(raw.score || 0, 10) || 0));
    const evOrder = Object.keys(EVIDENCE_META);
    return {
      ending: raw.ending || "審判結果",
      score,
      grade: scoreToGrade(score),
      evidences: evOrder.map(code => ({
        code,
        label: EVIDENCE_META[code],
        valid: validSet.has(code),
        note: ""
      })),
      truth: raw.truth || "主謀是猴子、共犯是兔子警察。"
    };
  }
  const text = (typeof raw === "string" ? raw : "").replace(/\r\n/g, "\n").trim();
  const lines = text.split("\n");

  // 1. 解析結局標題
  let ending = "審判結果";
  for (const line of lines) {
    const clean = stripMd(line);
    if (!clean) continue;
    const m = clean.match(/^結局\s*[：:]\s*(.+)$/);
    if (m) {
      ending = m[1].trim();
      break;
    }
    if (/^[🏆🥈🎲❌]/.test(clean) || /^##\s+/.test(line.trim())) {
      ending = clean;
      break;
    }
  }

  // 2. 解析分數 (0-100)
  let score = 0;
  const scoreMatch = text.match(/(\d{1,3})\s*\/\s*100/);
  if (scoreMatch) {
    score = Math.max(0, Math.min(100, parseInt(scoreMatch[1], 10)));
  }

  // 3. 解析證據列表（動態讀取 EVIDENCE_META 全部證據代號）
  const evOrder = Object.keys(EVIDENCE_META);
  const evMap = {};
  evOrder.forEach(code => {
    evMap[code] = { code, label: EVIDENCE_META[code], valid: false, note: "" };
  });

  for (const line of lines) {
    const clean = stripMd(line);
    const m = clean.match(/^([ABCEFGKLHI])(?:[\s　：:｜|]+)(.+)$/);
    if (m) {
      const code = m[1];
      const rest = m[2].trim();
      const isMissing = /未被引用|未提及|缺漏|未取得|❌|無效|未引用/.test(rest);
      const isValid = !isMissing && (/✅|有效|成立|已引用|符合|正確/.test(rest) || !/缺/.test(rest));
      evMap[code].valid = isValid;
      // 擷取括號內補充說明（若有）
      const noteMatch = rest.match(/（([^）]+)）/);
      if (noteMatch) evMap[code].note = noteMatch[1];
    }
  }

  // 4. 解析真相揭曉區塊
  let truth = "";
  const truthIdx = lines.findIndex(l => /真相揭曉/.test(l));
  if (truthIdx !== -1) {
    const firstLine = stripMd(lines[truthIdx]).replace(/^真相揭曉\s*[：:]?\s*/, "").trim();
    const restLines = [];
    if (firstLine) restLines.push(firstLine);
    for (let i = truthIdx + 1; i < lines.length; i++) {
      const l = lines[i].trim();
      if (/^(?:\*\*|###?\s*)?(?:給偵探的一句評語|偵探評語|>\s*偵探評語)/.test(l)) break;
      restLines.push(stripMd(l));
    }
    truth = restLines.join("\n").trim();
  }
  if (!truth) {
    truth = "主謀是猴子、共犯是兔子警察：猴子因欠攤位租金，20:40 扛箱子到鎮公所後門，21:00–21:30 兔子警察故意把巡邏車開往反方向幫忙放風，21:15 猴子潛入偷走布丁藏在自家倉庫，計畫明天清晨運去鄰鎮變賣平分。";
  }

  return {
    ending,
    score,
    grade: scoreToGrade(score),
    evidences: evOrder.map(code => evMap[code]),
    truth
  };
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderVerdict(raw) {
  const data = parseVerdict(raw);
  // 證據檢核框僅列出玩家有蒐集且成立的有效線索
  const validEvs = data.evidences.filter(ev => ev.valid);
  const evHtml = validEvs.length
    ? validEvs.map(ev => `
    <li class="verdict-ev-item valid">
      <span class="ev-mark ok" aria-label="有效證據">✔</span>
      <div>
        <span class="ev-code">${ev.code}</span>${escapeHtml(ev.label)}${ev.note ? `<span class="ev-note">（${escapeHtml(ev.note)}）</span>` : ""}
      </div>
    </li>
  `).join("")
    : `<li class="verdict-ev-item"><div>本次指控尚未引用有效證據</div></li>`;

  $("#verdict").innerHTML = `
    <div class="verdict-panel">
      <div class="verdict-hero">
        <div class="verdict-ending">${escapeHtml(data.ending)}</div>
        <div class="verdict-grade">${data.grade}<span class="verdict-score" style="font-size:0.42em;font-weight:600;margin-left:8px;opacity:0.88;vertical-align:middle;">${data.score} / 100</span></div>
      </div>

      <div class="verdict-section-title">證據檢核</div>
      <ul class="verdict-ev-list">${evHtml}</ul>

      <div class="verdict-truth-box hide" id="verdict-truth-box">
        <h4>🔍 真相揭曉</h4>
        <div>${escapeHtml(data.truth)}</div>
      </div>

      <div class="verdict-actions">
        <button type="button" class="btn-truth-card" id="btn-reveal-truth">點我查看真相</button>
        <button type="button" class="btn-replay" id="btn-replay">再玩一次</button>
      </div>
    </div>
  `;

  $("#btn-reveal-truth").onclick = () => {
    const box = $("#verdict-truth-box");
    const hidden = box.classList.toggle("hide");
    $("#btn-reveal-truth").textContent = hidden ? "點我查看真相" : "隱藏真相";
    if (!hidden) box.scrollIntoView({ behavior: "smooth", block: "nearest" });
  };

  $("#btn-replay").onclick = () => {
    isSaved = false;
    localStorage.removeItem("misty_log");
    localStorage.removeItem("misty_confessed");
    sessionStorage.clear();
    window.location.reload();
  };
}

$("#btn-accuse").onclick = () => $("#modal-accuse").classList.remove("hide");
$("#go").onclick = async () => {
  $("#verdict").innerHTML = `<div class="verdict-loading">⚖️ 審判中…</div>`;
  try {
    const r = await post("/api/accuse", {
      suspect: $("#sus").value,
      accomplice: $("#accom").value,
      reason: $("#why").value,
      transcripts: log
    });
    if (r.verdict) {
      renderVerdict(r.verdict);
    } else {
      $("#verdict").innerHTML = `<div class="verdict-loading">${escapeHtml(r.error || "無法取得判決")}</div>`;
    }
  } catch (err) {
    $("#verdict").innerHTML = `<div class="verdict-loading">連線失敗，請稍後再試</div>`;
  }
};

// ---------------- 啟動偵測引擎 ----------------
fetch("/api/info")
  .then(r => r.json())
  .then(i => {
    $("#eng").textContent = "目前引擎：" + (i.engine === "llm" ? "LLM（Groq）" : "離線規則模式");
  })
  .catch(() => {
    $("#eng").textContent = "無法連線至後端伺服器";
  });
