# 迷霧鎮謎案

## 執行
```
cd misty-town
python server.py            # 開 http://localhost:8000
set GROQ_API_KEY=你的金鑰   # 可選：設定後改用真正的 LLM（預設模型 llama-3.3-70b-versatile，可用 GROQ_MODEL 改；仍相容 GEMINI_API_KEY）
python tests/run_tests.py          # 離線規則模式測試
python tests/run_tests.py --llm    # 用真 LLM 測 agent.md（需金鑰）
```

## 架構
- 每個角色只讀自己資料夾的 `agent.md`（System Prompt）與 `knowledge.md`（RAG 來源）。
- `engine.py`：bigram RAG 檢索 → 由對話紀錄計算狀態（追問次數／證據／失言）→ 秘密段落未達鬆口條件前不送進 LLM → 呼叫 LLM。
- 偵探筆記：`detective-notes/agent.md`；指控判定：`judge/agent.md` + `case/truth.md`。
- 無金鑰時走離線規則模式（行為由程式碼實作同一套規則，用於測試與展示）。

## 待辦
- [ ] 設定金鑰後跑 `--llm` 測試，依結果微調 agent.md
- [ ] 截圖補入報告
- [ ] 同學試玩 → 調整鬆口規則
