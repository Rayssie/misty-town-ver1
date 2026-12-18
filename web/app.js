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
let isSaved = false;
let isSending = false;
const seenClues = new Set();
let toastTimer = null;

Object.keys(CH).forEach(c => { log[c] = log[c] || []; });

// ---------------- 畫面切換 ----------------
function showScreen(name) {
  ["title", "roster", "dialogue"].forEach(s => {
    $("#screen-" + s).classList.toggle("hide", s !== name);
  });
}

// ---------------- 存檔控制 ----------------
function save() {
  localStorage.setItem("misty_log", JSON.stringify(log));
  isSaved = true;
  $("#saveBtn").textContent = "✅ 已存檔";
}
$("#saveBtn").onclick = save;
const clearIfUnsaved = () => { if (!isSaved) localStorage.removeItem("misty_log"); };
window.addEventListener("beforeunload", clearIfUnsaved);
window.addEventListener("pagehide", clearIfUnsaved);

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

// ---------------- 對話畫面渲染 ----------------
function renderDialogue() {
  renderSwitcher();
  const c = CH[cur];
  $("#char-portrait").src = c.img;
  $("#char-portrait").alt = c.n;
  $("#dialog-name").textContent = c.n;
  $("#input-target-label").textContent = `向「${c.n}」提問（Enter 送出，Esc 關閉）`;

  const charReplies = log[cur].filter(m => m.role === "char");
  const latest = charReplies.length ? charReplies[charReplies.length - 1].text : c.hi;
  $("#dialog-text").textContent = latest;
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
  return r.json();
}

async function send() {
  const q = $("#q").value.trim();
  if (!q || isSending) return;
  isSending = true;
  $("#q").value = "";
  closeInputOverlay();
  $("#dialog-text").textContent = "（思考中…）";

  try {
    const r = await post("/api/chat", { char: cur, message: q, history: log[cur] });
    const text = r.reply || ("（錯誤）" + (r.error || "角色暫時沒有回應，請再問一次"));
    $("#dialog-text").textContent = text;
    log[cur].push({ role: "user", text: q }, { role: "char", text, dst: r.dst || [] });
    isSaved = false;
    $("#saveBtn").textContent = "💾 存檔";
    checkNewClues(cur, r);
  } catch (err) {
    $("#dialog-text").textContent = "（連線失敗，請確認伺服器是否運作中）";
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

$("#btn-notes").onclick = () => $("#modal-notes").classList.remove("hide");
$("#mkn").onclick = async () => {
  $("#notes").textContent = "整理中…";
  const r = await post("/api/notes", { transcripts: log });
  $("#notes").textContent = r.notes || r.error || "無法整理筆記";
};

$("#btn-accuse").onclick = () => $("#modal-accuse").classList.remove("hide");
$("#go").onclick = async () => {
  $("#verdict").textContent = "審判中…";
  const r = await post("/api/accuse", {
    suspect: $("#sus").value,
    accomplice: $("#accom").value,
    reason: $("#why").value,
    transcripts: log
  });
  $("#verdict").textContent = r.verdict || r.error || "無法取得判決";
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
