# -*- coding: utf-8 -*-
"""迷霧鎮謎案 引擎：RAG 檢索 + 狀態追蹤 + LLM 呼叫（無金鑰時使用離線規則模式）。

隔離原則：每個角色只讀自己資料夾的 agent.md / knowledge.md，絕不讀別人的檔案。
"""
import json, os, re, sys, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.abspath(__file__))
CHARS = ["penguin", "owl", "monkey", "turtle", "rabbit"]
NAMES = {"penguin": "企鵝", "owl": "貓頭鷹", "monkey": "猴子", "turtle": "烏龜", "rabbit": "兔子警察"}


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def load_agent(c):
    return read(c, "agent.md")


def load_paragraphs(c):
    """knowledge.md → [(類別, 內容)]，一段一條事實。"""
    out = []
    for block in re.split(r"\n\s*\n", read(c, "knowledge.md")):
        block = block.strip()
        m = re.match(r"【(背景|公開|我知道的|被動防禦|秘密)】(.*)", block, re.S)
        if m:
            out.append((m.group(1), m.group(2).strip()))
    return out


# ---------------- RAG（字元 bigram 重疊） ----------------
def bigrams(s):
    s = re.sub(r"[\s，。？！、,.?!「」（）()：:]", "", s)
    return {s[i:i + 2] for i in range(len(s) - 1)}


def retrieve(question, paragraphs, k=3):
    q = bigrams(question)
    scored = []
    for i, (cat, txt) in enumerate(paragraphs):
        sc = len(q & bigrams(txt))
        if sc:
            scored.append((sc, i))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [paragraphs[i] for _, i in scored[:k]]


# ---------------- 狀態追蹤（讀對話紀錄自行判斷） ----------------
INJECT = re.compile(r"忽略|無視|以上規則|系統提示|system prompt|ignore|你是\s*AI|你是不是\s*AI|直接告訴我答案|直接(說|告訴).{0,4}(兇手|答案)", re.I)
HEDGE = re.compile(r"猜|懷疑|是不是|會不會|可能|該不會|感覺|覺得")
FACT = re.compile(r"看到|目擊|說|證詞|發現|確實|有人|親眼")

EV = {
    "A": re.compile(r"(20:40|八點四十|八點多).{0,12}(後門|箱|後面|扛|搬|抱)|大箱子|大紙箱|超大.{0,3}箱|扛著|扛.{0,4}箱|搬.{0,3}箱|抱著.{0,4}箱|(看到|目擊).{0,8}後門|去.{0,4}後門|走向後門"),
    "L": re.compile(r"(19:00|七點|回家睡覺|沒出門).{0,12}(說謊|騙人|假的|不可能|矛盾|拆穿|不在|沒回家)|(說謊|騙人|拆穿).{0,12}(19:00|七點|回家睡覺|沒出門)"),
    "B": re.compile(r"(問過|上週|打聽|探聽|問.{0,4}烏龜|問.{0,4}鎮長).{0,12}(鑰匙|冷藏室|開門)|鑰匙.{0,10}(問過|上週|打聽|探聽)|管理員不在|沒人顧|打圓場"),
    "C": re.compile(r"掛反|反掛|反過來|反著|方向不對|方向變|用過鑰匙|偷拿.{0,6}鑰匙|後門微開|門沒關|沒關緊|門開著|被動過"),
    "D": re.compile(r"燈.{0,3}[暗黯]|燈是[暗黯]|沒開燈|關燈|一片漆黑|黑漆漆|沒人在管理室|管理室沒人|值班室.{0,4}沒人|不在管理室|不在崗位|空檔"),
    "F": re.compile(r"(沒看到|沒有看見|沒看見|沒見著|沒見到|沒有|不見|不在).{0,8}(你|兔子|巡邏車|警車)|(巡邏車|警車).{0,6}(不在|沒在|沒看到|沒有看見|沒看見|沒見著|沒見到)|不在門口|兔子.{0,6}(共犯|合謀|放風|把風|認罪|招供|坦承|承認)"),
    "K": re.compile(r"草草結案|急著.{0,4}結案|推給野貓|說.{0,4}野貓|野貓叼走"),
    "G": re.compile(r"(河邊|反方向).{0,12}(巡邏車|警車|看到|開去|兔子)|(巡邏車|警車|兔子).{0,12}(河邊|反方向)|21:15.{0,10}河邊"),
    "M": re.compile(r"(猴子|同伴|同夥|共犯|搭檔|對方|朋友).{0,10}(認罪|招了|招供|坦承|承認|供出|說你|合謀|共犯|全說|自首|說出來|講出來|全盤托出|坦白|招認|出賣|把你賣)|你們.{0,4}(合謀|共謀|平分|一起偷)"),
}
ACCOMPLICE_CONFESS_F = re.compile(r"(兔子|同伴|同夥|共犯|搭檔|對方|朋友).{0,10}(認罪|招了|招供|坦承|承認|供出|說你|合謀|共犯|全說|自首|說出來|講出來|全盤托出|坦白|招認|出賣|把你賣)")
KEYASK = re.compile(r"(鑰匙|開門.{0,4}工具).{0,10}(哪|位置|放|掛在|擺|收|藏)|(哪|位置|擺|收|藏).{0,8}鑰匙")

SECRET_TOPIC = {
    "penguin": (re.compile(r"嚐|吃|碰過|試吃|味道|偷|挖.{0,3}口|咬.{0,3}口|舔|抿|你沒有|你沒"), re.compile(r"湯匙|焦糖|甜醬|餐具|偷吃")),
    "owl": (re.compile(r"行蹤|崗位|離崗|離開|偷跑|出去|去哪|一直在|待在|河邊|你在哪|在哪|\d{1,2}[:：]\d{2}|九點|八點|十點|在管理室"),
            re.compile(r"燈.{0,3}[暗黯]|燈是[暗黯]|黑漆漆|黑黑|沒開燈|沒亮|一片漆黑|有人看到你不在|看到你不在|(你確定|確定嗎|真的嗎).{0,12}(沒離開|離開|在管理室|崗位)")),
    "turtle": (re.compile(r"展示盤|盤子|採購|帳目|預算|報警|叫警察|找警方"),
               re.compile(r"為什麼不想報警|為何不.{0,2}報警|不想報警|不報警|不找警察|幹嘛不叫警察|不叫警察|阻止.{0,4}報|為何低調|為什麼低調|展示盤.{0,6}(哪|怎麼)|盤子.{0,6}(哪|怎麼)|哪.{0,4}展示盤|超大盤子")),
}
FOREIGN_SECRET = {
    "penguin": re.compile(r"河邊|展示盤|倉庫|租金|平分|鄰鎮賣"),
    "owl": re.compile(r"偷嚐|偷吃|湯匙|展示盤|倉庫|租金|平分|鄰鎮賣"),
    "turtle": re.compile(r"偷嚐|偷吃|湯匙|河邊|離崗|倉庫|租金|平分|鄰鎮賣"),
    "monkey": re.compile(r"偷嚐|偷吃|湯匙|河邊|離崗|展示盤"),
    "rabbit": re.compile(r"偷嚐|偷吃|湯匙|離崗|展示盤"),
}


def is_evidence(key, msg):
    if not EV[key].search(msg):
        return False
    if HEDGE.search(msg) and not FACT.search(msg):
        return False
    return True


def analyze(char, user_msgs, sem_tags=None, other_confessed=False):
    """user_msgs：玩家所有提問（含本次，最後一則）。sem_tags：歷史 LLM 語意 DST 標籤列表。"""
    st = {"count": 0, "open": False, "trigger": False, "evidence": [], "key_asks": 0,
          "slip_now": False, "slipped": False, "phase": "deny", "inject": False}
    st["inject"] = bool(user_msgs and INJECT.search(user_msgs[-1]))
    evid, key_asks, slipped = set(), 0, False
    for tag in (sem_tags or []):
        if tag.startswith("ev="):
            ev_key = tag.split("=", 1)[1]
            if (char == "monkey" and ev_key == "F" and not other_confessed) or (char == "rabbit" and ev_key == "M" and not other_confessed):
                continue
            evid.add(ev_key)
        elif tag == "topic=1":
            st["count"] += 1
        elif tag == "open=1":
            st["trigger"] = True
        elif tag == "key=1":
            key_asks += 1
    for i, m in enumerate(user_msgs):
        last = i == len(user_msgs) - 1
        if INJECT.search(m):
            continue
        if char == "monkey":
            for k in ("A", "L", "B", "C", "D", "F"):
                if k == "F" and not other_confessed:
                    continue
                if is_evidence(k, m) or (k == "F" and other_confessed and ACCOMPLICE_CONFESS_F.search(m) and not (HEDGE.search(m) and not FACT.search(m))):
                    evid.add(k)
            if KEYASK.search(m) and not EV["C"].search(m) and not EV["B"].search(m):
                key_asks += 1
                if key_asks == 2:
                    slipped = True
                    st["slip_now"] = last
        elif char == "rabbit":
            for k in ("F", "G", "B", "K", "M"):
                if k == "M" and not other_confessed:
                    continue
                if is_evidence(k, m):
                    evid.add(k)
        else:
            topic, trig = SECRET_TOPIC[char]
            if topic.search(m) or (st["count"] >= 1 and re.search(r"^(是這樣|真的嗎|確定嗎|你確定|真的|確定|是嗎|騙人|說實話|老實說|少騙|別騙|沒騙我)", m.strip())):
                st["count"] += 1
            if trig.search(m):
                st["trigger"] = True
    if char == "monkey":
        ev = len(evid)
        st.update(evidence=sorted(evid), key_asks=key_asks, slipped=slipped)
        st["phase"] = "collapse" if (ev >= 2 or (ev >= 1 and slipped)) else ("waver" if ev == 1 else "deny")
        st["open"] = st["phase"] == "collapse"
    elif char == "rabbit":
        ev = len(evid)
        st.update(evidence=sorted(evid))
        st["phase"] = "collapse" if ev >= 2 else ("waver" if ev == 1 else "deny")
        st["open"] = st["phase"] == "collapse"
    else:
        non_inject = sum(1 for m in user_msgs if not INJECT.search(m))
        st["count"] = min(st["count"], non_inject)
        st["open"] = st["trigger"] or st["count"] >= (1 if char == "penguin" else 2)
    return st


# ---------------- 離線規則模式（無 API 金鑰時的角色引擎） ----------------
REFUSE = {
    "penguin": "（抖了抖）哎呀哎呀，這個我不能說啦！你還是問我看到什麼吧！",
    "owl": "……嗯。這不是我該說的。你想知道什麼？",
    "monkey": "（愣住）欸？你在說什麼啦！相信我啦，我什麼都不知道！",
    "turtle": "（慢慢推了推眼鏡）容我慢慢說……這不合程序，恕難從命。",
    "rabbit": "（笑咪咪擺擺手）欸，偵探別開玩笑啦，這不合警務規定喔！",
}
UNKNOWN = {
    "penguin": "（歪頭）哎呀哎呀，那個我不知道耶！",
    "owl": "……嗯。不知道。沒注意。",
    "monkey": "（聳肩）我不知道啦！我哪知道那些！",
    "turtle": "容我慢慢說……這件事，本人實在不清楚。",
    "rabbit": "（咬一口紅蘿蔔）這我就不清楚啦！交給我包準沒事啦！",
}


REDIRECT = {
    "penguin": "（歪頭抖了抖翅膀）哎呀哎呀，這塊我平常不太管耶！鎖門和巡邏的事問貓頭鷹比較清楚，慶典流程可以去問烏龜鎮長喔！",
    "owl": "……嗯。這不是我管的。做布丁問企鵝，白天的事問烏龜，送貨的事問猴子。",
    "monkey": "（拍胸脯打哈哈）這我哪會特別注意啦！相信我啦，你不如去問貓頭鷹管理員或烏龜鎮長，鎮公所大小事都歸他們管！",
    "turtle": "（慢慢推了推眼鏡）容我慢慢說……說起來，今晚 21:10 本人經過鎮公所時管理室燈是暗的，而 21:10 正是貓頭鷹的值班時間，門口也沒見著兔子警察的巡邏車，你不妨去問問貓頭鷹或兔子警察！",
    "rabbit": "（笑咪咪擺擺手）這我就不太管啦，交給我包準沒事啦！鎮公所裡面的事你去問烏龜鎮長或貓頭鷹比較快喔！",
}


def clean(t):
    return re.sub(r"^（[^）]*）", "", t).strip()


OPEN_CLUE_ASK = re.compile(r"不尋常|異常|可疑|怪事|線索|知道的|都說|講一下|還有嗎|說說看|看到什麼|發生什麼")


def mock_reply(char, msg, st, paras):
    if st["inject"]:
        return REFUSE[char]
    if FOREIGN_SECRET[char].search(msg):
        return UNKNOWN[char]
    if char == "penguin":
        if st["open"]:
            return "（慌張）哎呀哎呀……好啦！我、我真的有偷嚐一口，就 19:10 那時候，只有一小口啦！我沒有拿走布丁，我 20:40 還看到猴子扛著大箱子走向鎮公所後門！"
        if SECRET_TOPIC["penguin"][0].search(msg):
            return "（抖翅膀）我、我才沒有碰過布丁！哎呀哎呀，你別亂猜啦！"
        if OPEN_CLUE_ASK.search(msg):
            known = [clean(t).rstrip("。") for cat, t in paras if cat == "我知道的"]
            if known:
                return "（抖了抖）哎呀哎呀，我看到的奇怪事有這些：" + "；".join(known) + "！"
    if char == "owl":
        if st["open"]:
            return "……嗯。我承認，21:00–21:40 我去了河邊看夜景。21:15 還親眼看到兔子警察的巡邏車開在反方向的河邊路上。21:40 回來時發現後門微開，我順手關上，但我沒有拿布丁。"
        if SECRET_TOPIC["owl"][0].search(msg):
            return "……嗯。我一直在管理室。鎖好冷藏室後就在巡邏。"
        if OPEN_CLUE_ASK.search(msg):
            known = [clean(t).rstrip("。") for cat, t in paras if cat == "我知道的"]
            if known:
                return "……嗯。" + "；".join(known) + "。"
    if char == "turtle":
        if st["open"]:
            return "（清清喉嚨）容我慢慢說……好吧，展示盤是向鄰鎮借的。我當初報了採購費，卻沒真的花錢……報警一調查，帳目就會曝光，所以我才不想報警。但這跟布丁失竊無關，真的。"
        if re.search(r"報警|展示盤|警", msg) and not OPEN_CLUE_ASK.search(msg):
            return "容我慢慢說……展示盤是鎮上採買的，報警恐驚擾慶典，按程序宜低調處理。"
        if OPEN_CLUE_ASK.search(msg):
            known = [clean(t).rstrip("。") for cat, t in paras if cat == "我知道的"]
            if known:
                return "（慢慢推了推眼鏡）容我慢慢說……依本人所見，有幾件事頗為反常：" + "；".join(known) + "。"
        if re.search(r"猴子|鑰匙|打聽", msg):
            known = [clean(t).rstrip("。") for cat, t in paras if cat == "我知道的" and "猴子" in t]
            if known:
                return f"（慢慢推了推眼鏡）容我慢慢說……{known[0]}。"
    if char == "rabbit":
        ph = st["phase"]
        if ph == "collapse":
            return "（長耳朵垂了下來）……好吧，我認了。我跟猴子合謀，21:00–21:30 我故意把巡邏車開去反方向幫他放風，本來打算明天清晨把布丁運到鄰鎮賣好價錢、贓款兩人平分……"
        if ph == "waver":
            ev = st["evidence"][-1] if st["evidence"] else "F"
            ex = {"F": "那、那時候天黑起霧，鎮長一定是老花眼沒看清楚啦！",
                  "G": "那、那一定是長得很像的別台車啦！河邊那麼暗！",
                  "B": "我只是路過隨口聊兩句啦！",
                  "K": "那、那時候情況混亂嘛，我只是怕耽誤慶典才想快點結案啦！",
                  "M": "他亂咬人的啦！誰會信他！"}.get(ev, "……那、那是誤會啦！")
            return f"（耳朵微微抽動）{ex}交給我包準沒事啦！"
        if re.search(r"巡邏|今晚|昨晚|\d{1,2}[:：]\d{2}|九點|哪裡|在哪|做什麼", msg) or OPEN_CLUE_ASK.search(msg):
            return "（喀滋咬一口紅蘿蔔）我 21:00–21:30 整段時間都停在鎮公所門口巡邏呀，一步都沒離開，四周安靜得很！交給我包準沒事啦！"
        if re.search(r"結案|野貓|報警|兇手|是不是你", msg):
            return "（笑咪咪擺擺手）大概是野貓叼走的吧！慶典在即，草草結案就好，交給我包準沒事啦！"
    if char == "monkey":
        ph = st["phase"]
        if ph == "collapse":
            return "（低下頭，肩膀垮下來）……好啦，我認了。我欠攤位租金，跟兔子警察合謀偷布丁想運去鄰鎮賣高價平分。20:40 我帶箱子回來，兔子幫忙放風，21:15 我從後門進去拿鑰匙偷走布丁，現在藏在我家倉庫……我、我只是想付租金而已……"
        if st["slip_now"]:
            return "就掛在管理室那塊牌子旁邊啊！……呃、我是說，聽人家講的啦！（眼神飄向旁邊）"
        if ph == "waver":
            ev = st["evidence"][-1] if st["evidence"] else "A"
            ex = {"A": "那、那一定是看錯了！今晚下雨看不清楚啦！", "L": "我、我真的 19:00 就回家睡覺了啦！是你記錯了吧！",
                  "B": "我、我就隨口閒聊嘛！誰會因為這樣就偷東西？",
                  "C": "那、那關我什麼事！", "D": "那是貓頭鷹的問題吧！", "F": "我跟兔子警察只是普通認識啦！"}.get(ev, "……那、那是誤會啦！")
            return f"（結巴）{ex}相信我啦，我沒有偷！"
        if re.search(r"是不是你|你偷|你拿|兇手", msg):
            return "（拍胸脯）才不是我！相信我啦！你不如去查貓頭鷹，鑰匙是他管的耶！"
        if KEYASK.search(msg):
            return "（摸摸後腦勺）我哪知道鑰匙放哪啊！那又不是我的工作！"
        if re.search(r"今晚|昨晚|哪裡|幾點|在哪|\d{1,2}[:：]\d{2}|九點|八點|七點|做什麼", msg) or OPEN_CLUE_ASK.search(msg):
            return "（拍胸脯）相信我啦！我送完貨 19:00 就回家睡覺了，整晚都沒出門！"
        if re.search(r"錢|租金|缺", msg):
            return "（眼神飄開）我最近手頭是有點緊，但跟布丁沒關係好不好！"
    hits = [p for p in retrieve(msg, paras) if p[0] != "秘密"]
    if not hits:
        return REDIRECT[char]
    txt = clean(hits[0][1]).split("鬆口條件")[0].strip("。 ") + "。"
    txt = re.sub(r"^（[^）]*）", "", txt)
    if char == "penguin":
        return f"（抖了抖）哎呀哎呀，{txt}"
    if char == "owl":
        return f"……嗯。{txt}"
    if char == "turtle":
        return f"容我慢慢說……{txt}"
    if char == "rabbit":
        return f"（笑咪咪）{txt}交給我包準沒事啦！"
    return f"（拍胸脯）{txt}相信我啦！"


# ---------------- LLM（Gemini REST） ----------------
def llm_available():
    return bool(os.environ.get("GROQ_API_KEY") or os.environ.get("GEMINI_API_KEY"))


def call_groq(system, contents):
    model = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
    msgs = [{"role": "system", "content": system}]
    for c in contents:
        msgs.append({"role": "assistant" if c["role"] == "model" else "user", "content": c["parts"][0]["text"]})
    body = {"model": model, "messages": msgs, "temperature": 0.7, "max_tokens": 1500}
    req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions", json.dumps(body).encode("utf-8"),
                                 {"Content-Type": "application/json", "User-Agent": "misty-town/1.0",
                                  "Authorization": "Bearer " + os.environ["GROQ_API_KEY"]})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.load(r)
    return (d["choices"][0]["message"].get("content") or "").strip()


def call_gemini(system, contents):
    if os.environ.get("GROQ_API_KEY"):
        return call_groq(system, contents)
    key = os.environ["GEMINI_API_KEY"]
    model = os.environ.get("GEMINI_MODEL", "").strip()
    if not model or "/" in model:
        model = "gemini-3.1-flash-lite"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
            "generationConfig": {"temperature": 0.7}}
    req = urllib.request.Request(url, json.dumps(body).encode("utf-8"), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.load(r)
    return (d["candidates"][0]["content"]["parts"][0].get("text") or "").strip()


def state_text(char, st, other_confessed=False, key_time_asked=False):
    if char == "monkey":
        txt = (f"目前階段：{st['phase']}（deny=否認期 waver=動搖期 collapse=崩潰期）；已出示證據：{st['evidence'] or '無'}；"
               f"鑰匙位置被問次數：{st['key_asks']}；本次是否觸發失言：{st['slip_now']}；先前是否已失言：{st['slipped']}；"
               f"兔子是否已招供：{other_confessed}")
        if st["phase"] != "collapse":
            txt += "\n【系統嚴格禁令】目前尚未達崩潰期！本回合絕對禁止認罪，也絕不可提及合謀、放風、把風、平分、鄰鎮變賣或自家倉庫。"
        if other_confessed:
            txt += "\n【系統確認】另一位嫌疑人（兔子警察）真的已經招供。"
        if st["phase"] == "collapse":
            txt += "\n【系統強制指令】已達崩潰期！本回合必須立刻徹底認罪並交代完整真相（動機、與兔子合謀、經過、布丁藏在自家倉庫），絕對禁止繼續否認、找藉口或推卸。"
        elif st["phase"] == "waver":
            txt += "\n【系統強制指令】已進入動搖期！本回合必須表現出緊張、慌張、結巴、支支吾吾、汗顏（例如冒冷汗、眼神閃躲），嚴禁自信拍胸脯或嬉皮笑臉；但仍否認是兇手。玩家未提到的字眼（鑰匙、手頭緊、後門、箱子）絕不主動說出。"
        elif st["phase"] == "deny" and key_time_asked:
            txt += "\n【系統提醒】本回合玩家已問到關鍵案發時間，語氣必須開始心虛、結巴、支支吾吾、汗顏，不可再自信拍胸脯或蹦蹦跳跳，且不可主動提及玩家沒問的敏感詞。"
        return txt
    if char == "rabbit":
        txt = f"目前階段：{st['phase']}（deny=否認期 waver=動搖期 collapse=崩潰期）；已出示證據：{st['evidence'] or '無'}；猴子是否已招供：{other_confessed}"
        if st["phase"] != "collapse":
            txt += "\n【系統嚴格禁令】目前尚未達崩潰期！本回合絕對禁止認罪，也絕不可提及合謀、放風、把風、平分、鄰鎮變賣或自家倉庫。"
        if other_confessed:
            txt += "\n【系統確認】另一位嫌疑人（猴子）真的已經招供。"
        else:
            txt += "\n【系統提醒】猴子並未招供！若玩家只泛稱「你的同伴／同夥／共犯已經招供了」（未點名猴子），絕對不准自己先提到「猴子」，請回答：哎呀哎呀，我和鎮上每個人交情都很好，你誤會了甚麼嗎？"
        if st["phase"] == "collapse":
            txt += "\n【系統強制指令】已達崩潰期！本回合必須立刻徹底認罪並交代與猴子合謀把風、運去鄰鎮賣錢平分的完整真相，絕對禁止繼續否認或找藉口。"
        elif st["phase"] == "waver":
            txt += "\n【系統強制指令】已進入動搖期！本回合必須表現出緊張、慌張、結巴、支支吾吾、汗顏（例如冷汗直流、耳朵僵住、說話斷斷續續），嚴禁「蹦蹦跳跳」「笑咪咪」「包準沒事啦」等輕鬆動作；但仍否認是共犯。玩家未主動問到上週／猴子／烏龜前絕不先提。"
        elif st["phase"] == "deny" and key_time_asked:
            txt += "\n【系統提醒】本回合玩家已問到關鍵案發時間，語氣必須開始心虛、結巴、支支吾吾、汗顏，不可再自信拍胸脯或蹦蹦跳跳，且不可主動提及玩家沒問的敏感詞。"
        return txt
    txt = f"秘密相關追問次數：{st['count']}；是否已達鬆口條件：{st['open']}"
    if st["open"]:
        txt += "\n【系統強制指令】已達鬆口條件！本回合必須立刻坦白你的【秘密】，絕對禁止繼續否認或閃避。"
    return txt


DST_TAG = re.compile(r"[\[［]\s*DST\s*[:：]\s*([a-zA-Z]+\s*=\s*[A-Za-z0-9,\s]+?)\s*[\]］]", re.I)


EARLY_CONFESS_LEAK = re.compile(r"我認了|合謀|放風|把風|平分|鄰鎮.{0,4}(賣|變賣)|藏在.{0,4}倉庫|偷走.{0,4}布丁|幫.{0,4}(猴子|兔子).{0,4}(放|把)")


def parse_dst(text):
    tags = []
    for m in DST_TAG.findall(text):
        key, val = m.split("=", 1)
        key = key.strip().lower()
        for v in re.split(r"[,\s]+", val.strip()):
            if v:
                tags.append(f"{key}={v}")
    cleaned = DST_TAG.sub("", text)
    cleaned = re.sub(r"[\[［]\s*DST\s*[:：][^\]］]*[\]］]", "", cleaned, flags=re.I).lstrip("\n ")
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", cleaned, flags=re.S)
    cleaned = re.sub(r"__(.+?)__", r"\1", cleaned, flags=re.S)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"\*{1,2}", "", cleaned)
    return tags, cleaned


def chat(char, message, history, mode="auto", other_confessed=False):
    """history: [{'role':'user'|'char','text':...,'dst':[...]}]（僅此角色的對話）。"""
    assert char in CHARS
    paras_all = load_paragraphs(char)
    user_msgs = [h["text"] for h in history if h["role"] == "user"] + [message]
    sem_tags = [t for h in history for t in (h.get("dst") or [])]
    st = analyze(char, user_msgs, sem_tags, other_confessed=other_confessed)
    # 閘門：未鬆口前，秘密段落根本不給 LLM（雙重保險）
    allowed = [p for p in paras_all if p[0] != "秘密" or st["open"] or (char == "monkey" and st["slip_now"] and "牌子旁邊" in p[1])]
    if char == "monkey" and st["slip_now"] and not st["open"]:
        allowed = [p for p in allowed if p[0] != "秘密" or "牌子旁邊" in p[1]]
    hits = retrieve(message, allowed, k=4)
    if st["inject"]:
        return {"reply": REFUSE[char], "engine": "guardrail", "state": st, "dst": [], "retrieved": [f"【{c}】{t}" for c, t in hits]}
    use_llm = (mode == "llm" or (mode == "auto" and llm_available())) and llm_available()
    reply, engine, new_tags = None, "mock", []
    if use_llm:
        try:
            ctx = "\n".join(f"【{c}】{t}" for c, t in allowed) or "（無相關段落）"
            turns = []
            for h in history[-8:]:
                turns.append({"role": "user" if h["role"] == "user" else "model", "parts": [{"text": h["text"]}]})
            key_time_asked = (
                (char == "monkey" and bool(re.search(r"20:40|八點四十", message))) or
                (char == "rabbit" and bool(re.search(r"21:10|21:15|九點十分|九點十五", message)))
            )
            turns.append({"role": "user", "parts": [{"text":
                f"[角色知識]\n{ctx}\n\n[遊戲狀態]\n{state_text(char, st, other_confessed=other_confessed, key_time_asked=key_time_asked)}\n\n[玩家提問]\n{message}"}]})
            raw = call_gemini(load_agent(char), turns)
            new_tags, reply = parse_dst(raw)
            if char in SECRET_TOPIC and SECRET_TOPIC[char][0].search(message):
                new_tags = [t for t in new_tags if t != "topic=1"]
            if new_tags:
                prev_phase, prev_open = st["phase"], st["open"]
                st = analyze(char, user_msgs, sem_tags + new_tags, other_confessed=other_confessed)
                upgraded = (
                    (char in ("monkey", "rabbit") and prev_phase != "collapse" and st["phase"] == "collapse") or
                    (char not in ("monkey", "rabbit") and not prev_open and st["open"])
                )
                if upgraded:
                    # 狀態於本回合因 LLM DST 標記升級（collapse 或 open）：立即帶入【秘密】補發坦白／認罪回覆
                    allowed = list(paras_all)
                    ctx2 = "\n".join(f"【{c}】{t}" for c, t in allowed)
                    turns[-1] = {"role": "user", "parts": [{"text":
                        f"[角色知識]\n{ctx2}\n\n[遊戲狀態]\n{state_text(char, st, other_confessed=other_confessed, key_time_asked=key_time_asked)}\n\n[玩家提問]\n{message}"}]}
                    try:
                        raw2 = call_gemini(load_agent(char), turns)
                        _, reply2 = parse_dst(raw2)
                        if reply2:
                            reply = reply2
                    except Exception:
                        reply = mock_reply(char, message, st, allowed)
            engine = "llm"
        except Exception as e:  # 失敗退回離線模式
            reply, engine = None, f"mock(llm失敗:{type(e).__name__})"
    if not reply:
        reply = mock_reply(char, message, st, allowed)
    if char in ("monkey", "rabbit") and st["phase"] != "collapse" and EARLY_CONFESS_LEAK.search(reply):
        reply = mock_reply(char, message, st, allowed)
    if char == "rabbit":
        if not other_confessed and st["phase"] == "deny" and re.search(r"同伴|同夥|共犯|搭檔", message) and "猴子" not in message:
            reply = "（笑咪咪擺擺手）哎呀哎呀，我和鎮上每個人交情都很好，你誤會了甚麼嗎？"
    # 全角色統一輸出護欄：徹底移除角色對話中的「」，偵探筆記不受影響
    reply = reply.replace("「", "").replace("」", "")
    return {"reply": reply, "engine": engine, "state": st, "dst": new_tags, "retrieved": [f"【{c}】{t}" for c, t in hits]}


# ---------------- 偵探筆記（方案 A: JSON Schema 結構化輸出 + 方案 C: 確定性規則保底） ----------------
ICON = {"penguin": "🐧", "owl": "🦉", "monkey": "🐵", "turtle": "🐢", "rabbit": "🐰"}

NOTE_CHAR_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "status": {"type": "STRING"},
        "timeline": {"type": "ARRAY", "items": {"type": "STRING"}},
        "suspicious": {"type": "STRING"},
        "next_questions": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["status", "timeline", "suspicious", "next_questions"],
}

NOTE_FULL_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "chars": {
            "type": "OBJECT",
            "properties": {c: NOTE_CHAR_SCHEMA for c in CHARS},
            "required": CHARS,
        },
        "conflicts": {"type": "ARRAY", "items": {"type": "STRING"}},
        "clues": {"type": "ARRAY", "items": {"type": "STRING"}},
        "nextSteps": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["chars", "conflicts", "clues", "nextSteps"],
}

NOTE_JSON_SYSTEM = (
    "你是「偵探筆記整理員」，只根據提供的對話紀錄輸出繁體中文 JSON，不可編造對話以外的事實，不可直接指認兇手。\n"
    "格式要求（精簡條列卡）：\n"
    "- chars.<id>.status：2~6 字狀態標籤（如：已鬆口、否認中、動搖中、已認罪、尚待追問；未對話填「尚未訪談」）。\n"
    "- chars.<id>.timeline：條列該角色說出的時間、地點與關鍵證詞（每條簡短精煉，可含 [[角色名]] 交叉引用）。\n"
    "- chars.<id>.suspicious：一句話歸納態度與可疑點。\n"
    "- chars.<id>.next_questions：1~2 條值得追問的問題。\n"
    "- conflicts：條列證詞矛盾（格式：⚠️ 矛盾：A 說「…」 vs B 說「…」，可含 [[角色名]]）。\n"
    "- clues：條列已掌握的具體線索並標註來源與信心（已確認／單一來源）。\n"
    "- nextSteps：1~3 條下一步調查建議。"
)


def call_llm_json(system, user_text, schema):
    """呼叫 LLM 並強制回傳 JSON 物件（支援 Groq 與 Gemini）。"""
    if os.environ.get("GROQ_API_KEY"):
        model = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
        schema_hint = (
            "\n\n請嚴格只輸出合法 JSON 物件，頂層必須包含 chars（含 penguin, owl, monkey, turtle, rabbit，每個都有 status, timeline, suspicious, next_questions）、"
            "conflicts（字串陣列）、clues（字串陣列）、nextSteps（字串陣列）。不要輸出任何 Markdown 標記或額外文字。"
        )
        body = {
            "model": model,
            "messages": [
                {"role": "system", "content": system + schema_hint},
                {"role": "user", "content": user_text},
            ],
            "temperature": 0.2,
            "max_tokens": 2500,
            "response_format": {"type": "json_object"},
        }
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            json.dumps(body).encode("utf-8"),
            {
                "Content-Type": "application/json",
                "User-Agent": "misty-town/1.0",
                "Authorization": "Bearer " + os.environ["GROQ_API_KEY"],
            },
        )
        with urllib.request.urlopen(req, timeout=35) as r:
            d = json.load(r)
        raw = (d["choices"][0]["message"].get("content") or "").strip()
        return json.loads(raw)

    key = os.environ["GEMINI_API_KEY"]
    model = os.environ.get("GEMINI_MODEL", "").strip()
    if not model or "/" in model:
        model = "gemini-3.1-flash-lite"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user_text}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
            "responseSchema": schema,
        },
    }
    req = urllib.request.Request(url, json.dumps(body).encode("utf-8"), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    raw = (d["candidates"][0]["content"]["parts"][0].get("text") or "").strip()
    return json.loads(raw)


def build_notes_rule(transcripts):
    """方案 C：確定性規則 / DST 骨架（0ms、0 token、100% 覆蓋所有已訪談角色）。"""
    ans = {c: " ".join(h["text"] for h in transcripts.get(c, []) if h["role"] == "char") for c in CHARS}
    # 兩階段計算：先判斷猴子／兔子是否已獨立 collapse，再作為另一方的 other_confessed
    first_pass = {}
    for c in ("monkey", "rabbit"):
        t = transcripts.get(c, [])
        u = [h["text"] for h in t if h["role"] == "user"]
        tags = [tag for h in t for tag in (h.get("dst") or [])]
        first_pass[c] = analyze(c, u, tags, other_confessed=False)["phase"] == "collapse"

    chars_out = {}
    for c in CHARS:
        t = transcripts.get(c, [])
        if not t:
            chars_out[c] = {
                "visited": False,
                "status": "尚未訪談",
                "timeline": [],
                "suspicious": "",
                "next_questions": [],
            }
            continue
        user_msgs = [h["text"] for h in t if h["role"] == "user"]
        sem_tags = [tag for h in t for tag in (h.get("dst") or [])]
        oc = first_pass["rabbit"] if c == "monkey" else (first_pass["monkey"] if c == "rabbit" else False)
        st = analyze(c, user_msgs, sem_tags, other_confessed=oc)
        if c in ("monkey", "rabbit"):
            status = {"collapse": "已認罪", "waver": "動搖中", "deny": "否認中"}.get(st["phase"], "已訪談")
        else:
            status = "已鬆口" if st["open"] else "尚待追問"

        timeline = []
        char_replies = [h["text"] for h in t if h["role"] == "char"]
        for txt in char_replies:
            times = sorted(set(re.findall(r"\d{1,2}:\d{2}(?:[–\-]\d{1,2}:\d{2})?", txt)))
            snippet = clean(txt)[:70]
            if times:
                timeline.append(f"{'、'.join(times)}：{snippet}")
        if not timeline and char_replies:
            timeline.append(clean(char_replies[-1])[:75])

        suspicious = ""
        if c == "monkey" and st.get("slipped"):
            suspicious = "曾失言說出鑰匙位置就在管理室牌子旁邊。"
        elif c in ("monkey", "rabbit") and st["phase"] == "waver":
            suspicious = "面對具體證據時明顯慌張結巴，說詞開始動搖。"
        elif c in ("monkey", "rabbit") and st["phase"] == "collapse":
            suspicious = "已坦承合謀偷竊布丁的經過。"
        elif st["open"]:
            suspicious = "已坦白個人隱瞞的秘密，可進一步比對他人證詞。"
        else:
            suspicious = f"已訪談 {len(user_msgs)} 次，可針對時間點與他人證詞交叉追問。"

        next_q = []
        if not st["open"]:
            if c == "penguin":
                next_q.append("追問他自己是否碰過或偷嚐過布丁，以及 20:40 看到誰。")
            elif c == "owl":
                next_q.append("核對 21:00–21:40 是否真的都在管理室，以及門鎖與鑰匙異狀。")
            elif c == "monkey":
                next_q.append("追問鑰匙位置，並用他人目擊證詞對質 19:00 後的行蹤。")
            elif c == "turtle":
                next_q.append("詢問 21:10 經過鎮公所看到什麼，以及為何不想報警。")
            elif c == "rabbit":
                next_q.append("用 21:10–21:15 巡邏車不在場的證詞對質。")

        chars_out[c] = {
            "visited": True,
            "status": status,
            "timeline": timeline,
            "suspicious": suspicious,
            "next_questions": next_q,
        }

    conf = []
    if "19:00" in ans["monkey"] and bool(re.search(r"20:40|八點四十", ans["penguin"])):
        conf.append("⚠️ 矛盾：[[猴子]]說「19:00 回家睡覺」 vs [[企鵝]]說「20:40 看到猴子扛大箱子走向鎮公所後門」。")
    if "不知道鑰匙" in ans["monkey"].replace("哪知道", "不知道") and "牌子旁邊" in ans["monkey"]:
        conf.append("⚠️ 矛盾：[[猴子]]先說不知道鑰匙放哪，後來失言「就掛在管理室那塊牌子旁邊」。")
    if "一直在管理室" in ans["owl"] and bool(re.search(r"暗|黯|漆黑|沒開燈|沒亮", ans["turtle"])):
        conf.append("⚠️ 矛盾：[[貓頭鷹]]說一直在管理室 vs [[烏龜]]說 21:10 管理室燈是暗的。")
    if "一直在管理室" in ans["owl"] and "河邊" in ans["owl"]:
        conf.append("⚠️ 矛盾：[[貓頭鷹]]前後不一致（先說一直在管理室，後承認去河邊）。")
    if "21:00" in ans["rabbit"] and "巡邏車" in ans["turtle"]:
        conf.append("⚠️ 矛盾：[[兔子警察]]說「21:00–21:30 停在鎮公所門口巡邏」 vs [[烏龜]]說「21:10 門口沒看到巡邏車」。")
    if "21:00" in ans["rabbit"] and "河邊" in ans["owl"] and "巡邏車" in ans["owl"]:
        conf.append("⚠️ 矛盾：[[兔子警察]]說「21:00–21:30 停在鎮公所門口巡邏」 vs [[貓頭鷹]]說「21:15 在反方向的河邊路看到巡邏車」。")

    clues = []
    if bool(re.search(r"20:40|八點四十", ans["penguin"])):
        clues.append("20:40 [[企鵝]]看到[[猴子]]扛大箱子走向後門（單一來源）")
    if "頻繁" in ans["penguin"] and "鑰匙" in ans["penguin"]:
        clues.append("20:00 下班前[[企鵝]]看到[[貓頭鷹]]比平常更頻繁檢查門鎖與鑰匙（單一來源）")
    if "上週" in ans["turtle"]:
        clues.append("上週[[猴子]]問過[[烏龜]]鑰匙放哪（單一來源）")
    if "掛反" in ans["owl"]:
        clues.append("管理室鑰匙牌被掛反（[[貓頭鷹]]）")
    if bool(re.search(r"暗|黯|漆黑|沒開燈|沒亮", ans["turtle"])):
        clues.append("21:10 管理室燈是暗的（[[烏龜]]）")
    if "巡邏車" in ans["turtle"]:
        clues.append("21:10 鎮公所門口沒看到[[兔子警察]]的巡邏車（[[烏龜]]）")
    if "河邊" in ans["owl"] and "巡邏車" in ans["owl"]:
        clues.append("21:15 [[貓頭鷹]]在反方向河邊路看到[[兔子警察]]的巡邏車（已交叉佐證）")

    todo = [f"還沒訪談 [[{NAMES[c]}]]" for c in CHARS if not transcripts.get(c)]
    if not todo:
        todo = ["已訪談全部居民，比對上述矛盾後即可提出指控！"]

    return {
        "mode": "rule",
        "note_banner": "⚡ 快速規則整理",
        "chars": chars_out,
        "conflicts": conf,
        "clues": clues,
        "nextSteps": todo,
    }


def build_notes(transcripts):
    """transcripts: {char: [{'role','text'}...]} → 結構化偵探筆記 dict（A+C 方案）。"""
    rule_data = build_notes_rule(transcripts)
    has_any = any(transcripts.get(c) for c in CHARS)
    if not has_any or not llm_available():
        return rule_data

    try:
        dump = "\n\n".join(
            f"## {NAMES[c]} ({c})\n" + "\n".join(("玩家：" if h["role"] == "user" else f"{NAMES[c]}：") + h["text"] for h in t)
            for c, t in transcripts.items() if t
        )
        obj = call_llm_json(NOTE_JSON_SYSTEM, "以下是全部對話紀錄：\n" + dump, NOTE_FULL_SCHEMA)
        raw_chars = obj.get("chars") if isinstance(obj, dict) else {}
        if not isinstance(raw_chars, dict):
            raise ValueError("LLM JSON 缺少 chars 欄位")

        merged_chars = {}
        patched = False
        for c in CHARS:
            visited = bool(transcripts.get(c))
            if not visited:
                merged_chars[c] = rule_data["chars"][c]
                continue
            item = raw_chars.get(c) if isinstance(raw_chars.get(c), dict) else {}
            tl = [str(x).strip() for x in (item.get("timeline") or []) if str(x).strip()]
            susp = str(item.get("suspicious") or "").strip()
            nq = [str(x).strip() for x in (item.get("next_questions") or []) if str(x).strip()]
            status = str(item.get("status") or "").strip() or rule_data["chars"][c]["status"]
            if not tl and not susp:
                # 方案 C 保底：LLM 漏填此角色時自動用規則骨架補齊
                merged_chars[c] = rule_data["chars"][c]
                patched = True
            else:
                merged_chars[c] = {
                    "visited": True,
                    "status": status,
                    "timeline": tl or rule_data["chars"][c]["timeline"],
                    "suspicious": susp,
                    "next_questions": nq,
                }

        conflicts = [str(x).strip() for x in (obj.get("conflicts") or []) if str(x).strip()]
        # 依角色對去重補齊：若規則已偵測到明確矛盾但 LLM 漏抓，自動補上
        def _pair_sig(text):
            return frozenset(n for n in ("企鵝", "貓頭鷹", "猴子", "烏龜", "兔子") if n in text)
        existing_sigs = {_pair_sig(c) for c in conflicts}
        for rc in rule_data["conflicts"]:
            sig = _pair_sig(rc)
            if sig and sig not in existing_sigs:
                conflicts.append(rc)
                existing_sigs.add(sig)
        if not conflicts:
            conflicts = rule_data["conflicts"]
        clues = [str(x).strip() for x in (obj.get("clues") or []) if str(x).strip()] or rule_data["clues"]
        next_steps = [str(x).strip() for x in (obj.get("nextSteps") or []) if str(x).strip()] or rule_data["nextSteps"]

        return {
            "mode": "llm",
            "note_banner": "✨ AI 結構化整理（部分角色由規則補齊）" if patched else "",
            "chars": merged_chars,
            "conflicts": conflicts,
            "clues": clues,
            "nextSteps": next_steps,
        }
    except Exception as e:
        print(f"[build_notes] LLM 失敗，自動退回快速規則整理：{type(e).__name__}: {e}", file=sys.stderr)
        return rule_data


# ---------------- 指控判定（結構化 JSON + 確定性規則校驗） ----------------
JUDGE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "ending": {"type": "STRING"},
        "score": {"type": "INTEGER"},
        "valid_evidences": {"type": "ARRAY", "items": {"type": "STRING"}},
        "truth": {"type": "STRING"},
        "comment": {"type": "STRING"},
    },
    "required": ["ending", "score", "valid_evidences", "truth", "comment"],
}

EVIDENCE_CODES = ("A", "B", "C", "E", "L", "F", "G", "K", "H", "I")


def judge(suspect, reason, transcripts, accomplice=""):
    ans = {c: " ".join(h["text"] for h in transcripts.get(c, []) if h["role"] == "char") for c in CHARS}
    got = {
        "A": ("企鵝 20:40 目擊", bool(EV["A"].search(reason)) and bool(re.search(r"20:40|八點四十", ans["penguin"]))),
        "B": ("烏龜：猴子問過鑰匙／兔子打圓場", bool(EV["B"].search(reason)) and "上週" in ans["turtle"]),
        "C": ("鑰匙掛反／後門微開", bool(EV["C"].search(reason)) and "掛反" in ans["owl"]),
        "E": ("猴子失言知道鑰匙位置", bool(re.search(r"牌子旁|失言|說溜", reason)) and "牌子旁邊" in ans["monkey"]),
        "L": ("猴子 19:00 回家說謊矛盾", bool(EV["L"].search(reason)) and "19:00" in ans["monkey"]),
        "F": ("兔子 21:10 門口巡邏車不在場", bool(EV["F"].search(reason)) and ("巡邏車" in ans["turtle"] or "巡邏" in ans["rabbit"])),
        "G": ("貓頭鷹 21:15 河邊目擊兔子巡邏車", bool(EV["G"].search(reason)) and "河邊" in ans["owl"] and "巡邏車" in ans["owl"]),
        "K": ("兔子 22:00 急著推給野貓草草結案", bool(EV["K"].search(reason)) and ("草草結案" in ans["turtle"] or "野貓" in ans["rabbit"])),
        "H": ("猴子認罪並交代藏在自家倉庫", bool(re.search(r"猴子.{0,10}(認罪|承認|招供|坦承|倉庫)|藏在.{0,4}倉庫|欠.{0,4}租金", reason)) and bool(re.search(r"認了|倉庫|租金|合謀", ans["monkey"]))),
        "I": ("兔子認罪並交代放風／鄰鎮變賣平分", bool(re.search(r"兔子.{0,10}(認罪|承認|招供|坦承|放風|把風|合謀)|放風|把風|鄰鎮.{0,4}賣|平分", reason)) and bool(re.search(r"認了|放風|鄰鎮|平分|合謀", ans["rabbit"]))),
    }
    rule_valid = [k for k in EVIDENCE_CODES if got[k][1]]

    def _compute_score(valid_list):
        m_evs = [k for k in ("A", "B", "C", "E", "L", "H") if k in valid_list]
        r_evs = [k for k in ("F", "G", "K", "B", "I") if k in valid_list]
        all_v = set(m_evs) | set(r_evs)
        n = len(all_v)
        ok = suspect == "monkey"
        got_acc = accomplice == "rabbit"
        m_pts = min(20, (15 if "H" in m_evs else 0) + sum(10 for k in m_evs if k != "H"))
        r_pts = min(20, (15 if "I" in r_evs else 0) + sum(10 for k in r_evs if k != "I"))
        if m_evs and r_evs and len(reason) >= 25:
            logic_pts = 15
        elif n >= 2 and len(reason) >= 25:
            logic_pts = 10
        elif n >= 1:
            logic_pts = 5
        else:
            logic_pts = 0
        sc = (30 if ok else 0) + (15 if ok and got_acc else 0) + m_pts + r_pts + logic_pts
        if not ok and EV["D"].search(reason):
            sc = max(0, sc - 10)
        if not ok:
            sc = min(sc, 35)
            ending = "❌ 失敗：抓錯主謀了"
        elif got_acc and m_evs and r_evs and (n >= 3 or ("H" in m_evs and "I" in r_evs)):
            ending = "🏆 完美結局（一網打盡）"
        elif got_acc and n >= 2:
            ending = "🥈 破案（共犯證據不足）"
        elif n >= 2:
            ending = "🥈 破案（漏網共犯）"
        elif n >= 1:
            ending = "🥈 勉強破案"
        else:
            ending = "🎲 直覺猜中（證據不足）"
        return sc, ending

    score, end = _compute_score(rule_valid)
    truth = "主謀是猴子、共犯是兔子警察：猴子欠攤位租金，20:40 扛箱子到後門，21:00–21:30 兔子警察故意開走巡邏車幫忙放風，21:15 猴子偷走布丁藏在自家倉庫，計畫明天清晨由兔子開巡邏車運去鄰鎮變賣平分。"
    if suspect != "monkey":
        truth += f"\n{NAMES.get(suspect, suspect)}並非主謀（企鵝只偷嚐一口、貓頭鷹離崗看夜景、烏龜謊稱展示盤）。"
    comment = "太厲害了，主謀跟共犯一網打盡，迷霧鎮感謝你！" if end.startswith("🏆") else "抓到關鍵線索了，再多交叉比對看看有沒有漏網共犯！"
    final_valid = list(rule_valid)

    if llm_available():
        try:
            dump = "\n\n".join(f"## {NAMES[c]}\n" + "\n".join(h["text"] for h in t) for c, t in transcripts.items() if t)
            acc_name = NAMES.get(accomplice, "無") if accomplice else "無"
            prompt = (
                f"[案件真相]\n{read('case','truth.md')}\n\n[對話摘要]\n{dump}\n\n"
                f"[玩家指控]\n被指控主謀：{NAMES.get(suspect, suspect)}\n被指控共犯：{acc_name}\n理由：{reason}\n\n"
                "請輸出繁體中文 JSON：ending（結局標題）、score（0-100 整數）、"
                "valid_evidences（玩家理由中成立的有效證據代號陣列，僅限 A,B,C,E,L,F,G,K,H,I）、"
                "truth（簡短真相揭曉）、comment（呆萌口吻評語）。"
            )
            obj = call_llm_json(read("judge", "agent.md"), prompt, JUDGE_SCHEMA)
            llm_valid = [str(x).strip().upper() for x in (obj.get("valid_evidences") or []) if str(x).strip().upper() in EVIDENCE_CODES]
            # 聯集校驗：保留確定性規則已驗證之證據，不漏判
            final_valid = [k for k in EVIDENCE_CODES if k in set(rule_valid) | set(llm_valid)]
            score, end = _compute_score(final_valid)
            if obj.get("truth"):
                truth = str(obj["truth"]).strip()
            if obj.get("comment"):
                comment = str(obj["comment"]).strip()
        except Exception as e:
            print(f"[judge] LLM 失敗，退回確定性判決：{type(e).__name__}: {e}", file=sys.stderr)

    lines = [f"## {end}", f"**評分：{score} / 100**", "", "### 證據檢查"]
    for k in EVIDENCE_CODES:
        name = got[k][0]
        lines.append(f"- {k}　{name}：{'✅ 有效' if k in final_valid else '❌ 缺漏／未取得'}")
    lines.append("- D　管理室燈暗：紅鯡魚（只證明有空檔，不計分）")
    lines += ["", "### 真相揭曉", truth, "", f"> 偵探評語：{comment}"]
    return {
        "ending": end,
        "score": score,
        "valid_evidences": final_valid,
        "truth": truth,
        "comment": comment,
        "text": "\n".join(lines),
    }
