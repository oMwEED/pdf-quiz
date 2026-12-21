# PDF 練習題系統維護指南

本專案以繁體中文 Streamlit 介面將文字型 PDF 講義轉為附教材引文的測驗。功能異動請同步維護 `spec.md`、`README.md` 與 `tests/` 回歸案例。

## 程式架構

- `app.py` 管理上傳、出題設定、作答狀態及成績卡。
- `src/pdf_reader.py` 擷取教材，`content_selector.py` 切分區塊並選取來源。
- `llm_client.py` 處理供應商、憑證與 JSON 回應；`schemas.py`、`prompts.py`、`quiz_generator.py` 定義契約、指令與出題排程。
- `repair.py` 串接 `validators.py`、`proofreader.py` 與 `reviewer.py`。只有完整通過驗證的題目能進入測驗。
- `grading.py` 執行 Python 決定性計分；`demo.py` 搭配 `demo/` 提供離線展示；`tests/` 涵蓋模型替身、資料管線與 Streamlit 互動。

## 本機驗證（Windows）

建立虛擬環境並安裝開發依賴，再從專案根目錄執行：

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest -v
.venv/Scripts/python -c "import app"
.venv/Scripts/python -m streamlit run app.py --server.headless true
```

檢查啟動埠的 `/_stcore/health` 回傳 HTTP 200 與 `ok`，完成後停止本次啟動的伺服器。

## 驗證與安全界線

- 交卷前隱藏答案與解析。多選題限 A/B/C/D 四項、2～4 個正解，完整集合相同才計分，未選視為未作答。
- M3 獨立驗答第一輪只提供教材、題型、題幹與選項。第二輪核對解析。低風險校對只能修改題幹、選項文字與解析，保護標準答案、來源欄位與引文。修正後完整重驗，重生時傳回失敗原因。
- 跨檔查核須同時對齊檔名、區塊、原始頁碼與引文。維持現有 LLM JSON 容錯；缺漏檔名可依指定區塊補值，路徑取檔名後仍須相符。多選代號可正規化排序與去重，未知代號應拒收。
- 禁用 `unsafe_allow_html`。外部文字以純文字呈現，進入 Markdown 時跳脫特殊字元與 `$`。
- BYOK 金鑰僅在本次連線使用，禁止寫檔或回填伺服器金鑰。部署端金鑰限用部署端設定的端點。絕不提交 `.env`、`.streamlit/secrets.toml`、`.venv/` 或 `plan.md`。
