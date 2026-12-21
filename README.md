# AI 智慧練習題生成系統

以文字型 PDF 講義產生繁體中文單選題、是非題、多選題或混合測驗。混合測驗三題以上涵蓋三種題型；多選題請勾選所有正確選項（2～4 個），全對才給分，少選、多選或未選皆為錯誤。學生交卷後可查看逐題解析、出處頁碼及教材引文。

## 本機安裝

需要 Python 3.11 以上。Windows PowerShell 可在專案根目錄執行以下指令，將版本號換成本機安裝的版本。

```powershell
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
Copy-Item .env.example .env
.venv/Scripts/python -m streamlit run app.py
```

依終端機顯示的本機網址開啟網頁，使用 Ctrl+C 結束服務。macOS 與 Linux 使用 `python3 -m venv .venv`、`cp .env.example .env` 及 `.venv/bin/python`。

## 模型設定

部署者可設定環境變數或編輯本機的 `.env`。正式出題需要可呼叫 Chat Completions 的 OpenAI 相容端點。每題至少有生成、校對、獨立驗答及解析審查四次呼叫，另可能產生重試費用。

| 變數 | 用途 |
|---|---|
| BASE_URL | API 基底網址，預設 https://openrouter.ai/api/v1 |
| API_KEY | 該端點授權金鑰，範本留白 |
| MODEL | 部署端提供的模型名稱，預設 deepseek/deepseek-v4.1-flash-1214 |

## 使用與展示

1. 側欄上傳 PDF，確認頁數和字數，再選擇範圍、題型、難度與題數。教材片段會傳送至設定的服務，請使用有權傳送的教材。
2. 按「產生練習題」。可看到品質檢查進度。每題最多額外修正或重生兩次。通過題數不足時會提示缺額與失敗階段。
3. 逐題選答，可前後切換。未作答計為錯誤。交卷後查看分數、正解及原文，亦可重新作答。
4. 離線展示可直接點「使用離線展示教材」，使用 [五頁統計學講義](demo/statistics.pdf) 與固定模擬回覆走完整驗證流程。第一題有錯字，第二題初稿有多個正解。畫面應顯示通過五題、修正一次及重生一次。[備用結果](demo/sample-result.json) 保留通過題目與處置紀錄，可在展示後核對。

![出題設定](demo/screenshots/settings.png)

[品質檢查](demo/screenshots/quality.png) · [作答畫面](demo/screenshots/quiz.png) · [成績與解析](demo/screenshots/results.png)

## 部署到 GitHub 與 Streamlit Community Cloud

1. 在專案根目錄初始化並檢查提交清單。已初始化的專案可略過第一行。

   ```sh
   git init -b main
   git add .
   git diff --cached --name-only
   git commit -m "Prepare pdf-quiz Streamlit demo"
   ```

2. 登入 GitHub CLI，建立公開的 pdf-quiz 儲存庫並推送。如果已在 GitHub 網站建立空的儲存庫，可改用第二組指令，使用自己的帳號時請替換 oMwEED。

   ```sh
   gh auth login
   gh repo create pdf-quiz --public --source=. --remote=origin --push
   ```

   ```sh
   git remote add origin https://github.com/oMwEED/pdf-quiz.git
   git push -u origin main
   ```

3. 登入 [Streamlit Community Cloud](https://share.streamlit.io)，選 **Create app → Yup, I have an app**。Repository 選 `oMwEED/pdf-quiz`，Branch 填 `main`，Main file path 填 `app.py`。在 **Advanced settings** 選 Python 3.13，再按 **Deploy**。[官方部署指南](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

4. **免金鑰展示**可將 Secrets 留白。開啟部署網址，點「使用離線展示教材」，即可用內建教材體驗出題、品質檢查、作答、計分與解析。

5. **啟用真實 LLM 出題**時，到該 App 的 **Settings → Secrets** 貼上下列頂層 TOML，換成供應商提供的端點、金鑰與模型後儲存。實際金鑰只填在後台或本機私有設定檔。

   ```toml
   BASE_URL = "https://openrouter.ai/api/v1"
   API_KEY = "填入供應商金鑰"
   MODEL = "deepseek/deepseek-v4.1-flash-1214"
   ```

側欄「API 與模型設定（BYOK）」可選 OpenRouter、OpenAI 或自訂 HTTPS 端點，並選擇或輸入模型 ID。訪客的非空設定最優先。切換至不同端點時請輸入自己的金鑰，部署端金鑰只用於部署端指定的網址。訪客金鑰僅保留於本次連線。

應用程式逐項讀取設定。先載入本機 `.env`（保留既有環境變數），再取執行時環境中的非空值，缺值時讀取同名 Streamlit Secret。字串會去除前後空白。Streamlit 本身也會將頂層 Secrets 匯入程序環境，建議同一部署只在一處設定同一鍵值。

## 限制

支援多份可選取文字的 PDF，每份上限 20 MB，合計上限 50 MB、500 頁。逐段優先依段落及句末切分。掃描檔、影像、複雜公式與表格可能無法擷取。每段最多 1,800 字元，各題分散選取來源，長講義可能僅涵蓋部分內容。獨立驗答與來源查核可攔截部分錯誤，最後請以教材原文為準。上傳內容與題庫只在本次工作階段使用。離線展示使用固定教材，未設定供應商金鑰時仍可操作。

## 測試與驗收

雲端只安裝 requirements.txt 的執行依賴。本機測試使用 requirements-dev.txt，另含 pytest。

```powershell
.venv/Scripts/python -m pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest -v
.venv/Scripts/python -c "import app"
```

另有三頁多段落中文教材 tests/fixtures/閱讀策略.pdf，用於驗證句中換行的引文核對。

測試以固定回覆與記憶體內的 HTTP 模擬傳輸執行。啟動測試會短暫綁定本機隨機連接埠，確認健康檢查後關閉服務。

| 里程碑 | 驗收與主要檔案 |
|---|---|
| M0 | app.py 與 tests/test_startup.py 檢查初始畫面及真實啟停 |
| M1 | pdf_reader、content_selector 與 test_pdf_reader 檢查空白、損毀、實際頁碼、長文切分及範圍 |
| M2 | schemas、prompts、llm_client、quiz_generator 分離資料契約與模型端點，test_quiz_pipeline 驗證五題 JSON |
| M3 | validators、proofreader、reviewer、repair 分別處理結構與來源、定位校對、獨立驗答及限次重驗。test_validators 與 test_repair_pipeline 覆蓋拒絕與排除 |
| M4 | grading 與 app.py 管理作答、鎖定及分數，test_quiz_view 驗證換題、保留選項、交卷與重作 |
| M5 | test_upload_flow 實際模擬上傳至交卷，test_acceptance 覆蓋四種題型、三種難度及四種題數，test_service 檢查缺金鑰、逾時、HTTP 故障與 JSON 格式 |


### 多份 PDF 共同出題

側欄依供應商記住本次連線的模型選擇與自訂 ID。請填入完整模型 ID（例如 `qwen/qwen3-32b:free`）後直接按「產生練習題」。多檔全部頁面的摘要顯示總頁數與區塊數，可展開各檔明細；指定頁碼時僅列所選講義與範圍。開始產生後隱藏擷取摘要。

側欄可一次選取多份文字型 PDF，每檔上限 20 MB，合計上限 50 MB、500 頁。相同檔名會加上序號。多檔測驗標題顯示份數，展開清單可查看完整檔名。系統優先略過封面、目錄與參考書目，再輪流從各份講義選題；若某檔在指定範圍只有短文或非核心頁，仍保留該檔作為候選，摘要會列出檔名、頁數與選取的區塊數。指定頁碼時請先選講義，可設定起迄頁或輸入不連續頁碼（例如 `1-3, 5`）。交卷後可依每題的來源檔名、原始頁碼與引文回查教材。變更上傳檔案會清除該次上傳測驗的作答，離線展示測驗可繼續作答。

## OpenRouter 推理模型

自訂模型可填入 `z-ai/glm-5.3:free`。OpenRouter 上的 GLM 5.3 預設使用低推理強度，端點不支援時會移除該參數再試。模型回應前的完整 `<think>` 區塊會略過。請求逾時預設 90 秒，可用環境變數 `LLM_TIMEOUT_SECONDS` 調整。遇到 429 會分別等待 1、2 秒重試，仍失敗時顯示速率限制提示。

出題時每份講義優先取用實質內文；短講義依序回退至非封面的短教材、其他非雜訊區塊與原始區塊。考章序、拆章名或僅重述標題的題目會退件，有其他來源時改用同份講義的其他區塊重生。
