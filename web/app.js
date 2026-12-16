const CH = {
  penguin: {n: "企鵝糕點師", e: "🐧", x: "10%", y: "12%", hi: "（抖了抖）哎呀哎呀，偵探你好！"},
  owl: {n: "貓頭鷹管理員", e: "🦉", x: "72%", y: "10%", hi: "……嗯。有事嗎。"},
  monkey: {n: "猴子送貨員", e: "🐵", x: "12%", y: "68%", hi: "（拍胸脯）嘿！偵探！相信我啦，我什麼都不知道！"},
  turtle: {n: "烏龜鎮長", e: "🐢", x: "72%", y: "68%", hi: "容我慢慢說……歡迎來到迷霧鎮，偵探快幫我們找回布丁吧！"},
  rabbit: {n: "兔子警察", e: "🐰", x: "42%", y: "68%", hi: "（喀滋咬一口紅蘿蔔）哈囉偵探！交給我包準沒事啦！"},
};
const $ = s => document.querySelector(s);
let cur = "penguin";
let log = JSON.parse(localStorage.getItem("misty_log") || "{}");
let isSaved = false;
Object.keys(CH).forEach(c => log[c] = log[c] || []);
const save = () => {
  localStorage.setItem("misty_log", JSON.stringify(log));
  isSaved = true;
  $("#saveBtn").textContent = "✅ 已存檔";
};
$("#saveBtn").onclick = save;
const clearIfUnsaved = () => { if (!isSaved) localStorage.removeItem("misty_log"); };
window.addEventListener("beforeunload", clearIfUnsaved);
window.addEventListener("pagehide", clearIfUnsaved);

function tab(t) {
  document.querySelectorAll("section").forEach(s => s.classList.add("hide"));
  $("#t-" + t).classList.remove("hide");
  document.querySelectorAll("nav button").forEach(b => b.classList.toggle("on", b.dataset.t === t));
}
document.querySelectorAll("nav button[data-t]").forEach(b => b.onclick = () => tab(b.dataset.t));

const map = document.querySelector(".map");
for (const [k, c] of Object.entries(CH)) {
  const d = document.createElement("div");
  d.className = "spot"; d.id = "spot-" + k; d.style.left = c.x; d.style.top = c.y;
  d.innerHTML = `<span class="em">${c.e}</span><span class="n">${c.n}</span>`;
  d.onclick = () => { cur = k; renderChat(); tab("chat"); };
  map.appendChild(d);
  const o = document.createElement("option"); o.value = k; o.textContent = "主謀：" + c.e + " " + c.n; $("#sus").appendChild(o);
  const o2 = document.createElement("option"); o2.value = k; o2.textContent = "共犯：" + c.e + " " + c.n; $("#accom").appendChild(o2);
}

function renderWho() {
  $("#who").innerHTML = "";
  for (const [k, c] of Object.entries(CH)) {
    const b = document.createElement("button");
    b.textContent = c.e + " " + c.n; b.className = k === cur ? "on" : "";
    b.onclick = () => { cur = k; renderChat(); };
    $("#who").appendChild(b);
  }
}
function add(role, text) {
  const m = document.createElement("div"); m.className = "msg " + (role === "user" ? "me" : "");
  m.innerHTML = '<div class="bubble"></div>'; m.firstChild.textContent = (role === "user" ? "" : CH[cur].e + " ") + text;
  $("#chat").appendChild(m); $("#chat").scrollTop = 1e9;
}
function renderChat() {
  renderWho(); $("#chat").innerHTML = ""; $("#file").textContent = "";
  add("char", CH[cur].hi);
  log[cur].forEach(h => add(h.role, h.text));
  Object.keys(CH).forEach(k => $("#spot-" + k).classList.toggle("done", log[k].length > 0));
}
async function post(url, body) {
  const r = await fetch(url, {method: "POST", body: JSON.stringify(body)}); return r.json();
}
async function send() {
  const q = $("#q").value.trim(); if (!q) return;
  $("#q").value = ""; add("user", q);
  const r = await post("/api/chat", {char: cur, message: q, history: log[cur]});
  const text = r.reply || ("（錯誤）" + (r.error || "角色暫時沒有回應，請再問一次"));
  add("char", text);
  log[cur].push({role: "user", text: q}, {role: "char", text, dst: r.dst || []});
  isSaved = false;
  $("#saveBtn").textContent = "💾 存檔";
  $("#dbg").textContent = "引擎：" + r.engine + "｜狀態：" + JSON.stringify(r.state) + "｜檢索：" + (r.retrieved || []).join(" / ");
  $("#spot-" + cur).classList.add("done");
}
$("#send").onclick = send; $("#q").onkeydown = e => { if (e.key === "Enter") send(); };
$("#dev").onchange = e => $("#devinfo").classList.toggle("hide", !e.target.checked);
const view = async f => $("#file").textContent = await (await fetch(`/api/files/${cur}/${f}`)).text();
$("#vA").onclick = () => view("agent"); $("#vK").onclick = () => view("knowledge");
$("#mkn").onclick = async () => { $("#notes").textContent = "整理中…"; $("#notes").textContent = (await post("/api/notes", {transcripts: log})).notes; };
$("#go").onclick = async () => {
  $("#verdict").textContent = "審判中…";
  const r = await post("/api/accuse", {suspect: $("#sus").value, accomplice: $("#accom").value, reason: $("#why").value, transcripts: log});
  $("#verdict").textContent = r.verdict || r.error;
};
fetch("/api/info").then(r => r.json()).then(i => $("#eng").textContent = "目前引擎：" + (i.engine === "llm" ? "LLM（Groq）" : "離線規則模式（設定 GROQ_API_KEY 可切換 LLM）"));
renderChat(); tab("map");
