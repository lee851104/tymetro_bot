# Proposal

## Why

現行 Qwen3 4B 第二輪 LoRA 在固定 8 題中工具呼叫只對 4/7、完整回答 2/8，未達實用標準；本機 RTX 4060 8 GB 無法訓練更大模型。改以 Colab Pro 訓練 Qwen3.5-9B，並在本機以 Ollama 推論、接回現有網頁助理，以較大模型改善站名對應與工具使用。

## What Changes

- 新增 Qwen3.5 訓練資料轉換：沿用 `data/training/` 的 87 筆對話，改以 Qwen3.5 自身 chat template（XML 工具呼叫、非思考模式）產生每個助理回合一筆的樣本，只對該回合計算 loss。
- 新增 Colab 筆記本：16-bit LoRA 訓練 `unsloth/Qwen3.5-9B`、成果存 Google Drive、原模型與微調後同條件比較、匯出 GGUF Q4_K_M 與 Ollama Modelfile。
- 新增網頁助理的 Ollama 推論後端，`serve_demo` 增加 `--engine ollama`；班表答案仍由既有時刻表核對機制產生。
- 網頁顯示的模型名稱改由後端提供，不再寫死「Qwen3 4B」。
- 既有 Qwen3 4B 訓練與 Hugging Face ZeroGPU 部署不變（非 **BREAKING**）。

## Capabilities

### New Capabilities
- `qwen35-model-training`: 以 Qwen3.5 格式準備訓練樣本、在雲端 GPU 訓練 LoRA、評估並匯出可於本機 Ollama 執行的模型。
- `local-model-backend`: 網頁助理透過本機 Ollama 模型回答，含工具呼叫往返、錯誤處理與模型識別資訊。

### Modified Capabilities
（無：專案尚無既有 spec。）

## Impact

- 新增：`scripts/prepare_qwen35.py`、`notebooks/train_qwen35_colab.ipynb`、`src/ollama_model.py`、`docs/qwen35-colab.md`、`tests/test_prepare_qwen35.py`、`tests/test_ollama_model.py`。
- 修改：`scripts/serve_demo.py`（新引擎選項）、`src/qwen_chat.py`（模型名稱可設定）、`web/app.js`（顯示後端提供的名稱）。
- 依賴：本機僅需 Ollama（標準函式庫 HTTP，無新 Python 套件）；Colab 端需 Unsloth 與 transformers v5。
- 外部服務：Google Colab、Google Drive、Hugging Face（下載基礎權重）、GitHub（筆記本 clone 公開儲存庫）。
