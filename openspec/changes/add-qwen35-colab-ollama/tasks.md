# Tasks

## 1. Qwen3.5 訓練資料轉換

- [x] 1.1 實作 `scripts/prepare_qwen35.py` 回合拆分、前綴與分詞邊界檢查、只對最後回合計 loss；以 `python -m scripts.prepare_qwen35 --check --model Qwen/Qwen3.5-9B` 驗證 120 筆全部通過（最長 1,068 tokens）
- [x] 1.2 新增 `tests/test_prepare_qwen35.py`（回合數、loss 範圍、超長拒絕），`python -m unittest tests.test_prepare_qwen35` 通過

## 2. Colab 筆記本

- [x] 2.1 撰寫 `notebooks/train_qwen35_colab.ipynb`（Drive、安裝、16-bit 載入、轉換、LoRA、訓練、存 adapter、對照評估、GGUF、Modelfile），驗證所有程式格可被 Python 解析
- [x] 2.2 以真實 Qwen3.5 tokenizer 驗證筆記本評分器：120 筆標準答案全數判定完全正確
- [x] 2.3 依程式審查修正筆記本：原模型改在套 LoRA 前評估（不依賴 `disable_adapter()`）、GGUF 只複製單一非空 Q4_K_M（排除未量化中間檔與 mmproj，並掃描工作目錄）、寫檔改 `with open(..., encoding='utf-8')`、版本檢查含 bitsandbytes、bf16 自動偵測、checkpoint 存 Drive 的每次執行獨立資料夾、XML 參數解析容許無換行、續跑說明改寫實際路徑並在量化前釋放顯存；驗證：程式格皆可解析、評分器對 120 筆標準答案及去除換行版本皆 120/120、GGUF 篩選以假檔測試三種情境
- [ ] 2.4 在 Colab L4 實際執行一次完整筆記本，確認 Drive 產出 `adapter/`、`train_metrics.json`、`val_compare.json`、`gguf/`，並記錄顯存尖峰與原模型／微調後分數

## 3. Ollama 後端與網頁

- [x] 3.1 實作 `src/ollama_model.py`（`/api/chat`、`think:false`、溫度 0、context 4096、結構化工具呼叫轉回 Qwen3 文字、載入時檢查模型）
- [x] 3.2 新增 `tests/test_ollama_model.py`（工具往返、字串參數、context 超限、模型不存在、無法連線），`python -m unittest tests.test_ollama_model` 通過
- [x] 3.3 `serve_demo` 加 `--engine ollama`／`--ollama-model`／`--ollama-url`，`QwenChat` 模型名稱可設定，`web/app.js` 顯示後端名稱；以 `qwen3.5:9b` 啟動並查詢 A8→A13，確認回答來源為時刻表、顯示 10:07／10:08
- [x] 3.4 將 Colab 產出的 GGUF 以 `ollama create tymetro-qwen35 -f Modelfile` 匯入，確認可對話並回傳結構化工具呼叫；失敗時依 `docs/qwen35-colab.md` 備案處理並記錄結果（2026-12-05：Q4_K_M 5,831,992,544 bytes 匯入成功，網頁查詢可收到工具呼叫）
- [x] 3.5 以 `python -m scripts.serve_demo --engine ollama` 使用微調模型，對驗證情境實測並與 `qwen3.5:9b` 對照（例如「第二航廈」應對應 A13）（2026-12-05，6 題：微調模型都改用站碼，但站碼錯誤，例如第二航廈→A12、高鐵桃園→A12→A1、林口→A1→A2，寵物題也亂答；原模型把站名直接傳給工具，前 3 題都查對。顯示的答案靠時刻表核對保住了 2 題。結論：這版微調不如原模型，需要第二輪調整）

## 4. 文件與整合

- [x] 4.1 撰寫 `docs/qwen35-colab.md`（流程、與 4B 差異、步驟、已確認／未確認、備案）
- [x] 4.2 全部測試 `python -m unittest discover -s tests` 通過（120 tests, OK）
- [x] 4.3 將變更 commit 並 push 到 GitHub，使筆記本可 clone 取得最新資料與轉換程式

## Workflow follow-up

- 完成 2.3、3.4、3.5 後，依結果更新 `MODEL_CARD.md` 與訓練報告。
- 審查通過後 archive 此 change。
