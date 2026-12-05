# Qwen3.5-9B：Colab 訓練、Ollama 部署、接回網頁

更新日期：2026-12-05。原本的 Qwen3 4B 流程（本機 RTX 4060、`scripts/train_lora.py`）維持不變；本文件是另一條並行路線。

## 總覽

```
[Colab L4]  unsloth/Qwen3.5-9B（16-bit）──► LoRA 訓練（87 筆對話 → 120 筆回合樣本）
                                           ├─► adapter、指標、驗證對照 → Google Drive
                                           └─► 合併 + GGUF Q4_K_M + Modelfile → Google Drive
[本機]      下載 GGUF ──► ollama create tymetro-qwen35 ──► serve_demo --engine ollama
```

| 檔案 | 用途 |
| --- | --- |
| `notebooks/train_qwen35_colab.ipynb` | Colab 筆記本，從上往下執行 |
| `scripts/prepare_qwen35.py` | 把對話轉成 Qwen3.5 格式；`--check` 可在本機用 CPU 驗證 |
| `src/ollama_model.py` | 網頁助理的 Ollama 後端 |
| `scripts/serve_demo.py --engine ollama` | 用 Ollama 模型啟動網頁 |

## 與 4B 版本的差異（為什麼這樣做）

- **16-bit LoRA，不用 QLoRA**：[Unsloth Qwen3.5 微調文件](https://unsloth.ai/docs/models/qwen3.5/fine-tune)不建議以 4-bit 訓練 Qwen3.5。9B 約需 22 GB，選 L4（24 GB）；記憶體不足改 A100。
- **模型名稱**：Qwen3.5 沒有另外的 Instruct 版，`Qwen/Qwen3.5-9B` 就是對話版（`-Base` 才是底模）。筆記本用 Unsloth 鏡像 `unsloth/Qwen3.5-9B`。
- **工具呼叫格式改變**：Qwen3 是 `<tool_call>{JSON}</tool_call>`，Qwen3.5 是 XML（`<function=...><parameter=...>`）。訓練一律用模型自己的 chat template 轉換，不沿用 `config/qwen3_instruct_chat_template.jinja`。
- **每個助理回覆一筆樣本**：Qwen3.5 只在「最後一個使用者訊息之後」的回覆加空的 `<think></think>`，整段多輪對話一起遮罩會讓前面回合用推論時不會出現的格式訓練。因此每個回覆拆成一筆（只含它之前的對話），只對該回覆算 loss，格式與 `enable_thinking=False` 推論完全一致。
- **關閉思考模式**：訓練資料沒有推理過程，Ollama 端也以 `think: false` 呼叫。

本機已用真實 Qwen3.5 tokenizer 驗證：120 筆樣本全部通過前綴與遮罩檢查（最長 1,068 tokens），筆記本的工具呼叫評分對 120 筆標準答案全數判定正確。

## 步驟

### 1. 把專案推上 GitHub
筆記本會 `git clone` 公開儲存庫取得資料與 `scripts/prepare_qwen35.py`，所以這些檔案要先 commit 並 push。

### 2. 在 Colab 執行筆記本
1. 用 Colab 開啟 `notebooks/train_qwen35_colab.ipynb`（可從 GitHub 開，或上傳）。
2. 執行階段類型選 **L4 GPU**。
3. 逐格執行。成果在 Drive 的 `MyDrive/tymetro_qwen35/`：

| 路徑 | 內容 |
| --- | --- |
| `adapter/` | LoRA adapter（保底，可重新合併） |
| `train_metrics.json` | 訓練前後驗證 loss、顯存尖峰、耗時 |
| `val_compare.json` | 原模型與微調後在 26 筆驗證樣本的逐筆輸出 |
| `gguf/*.gguf`、`gguf/Modelfile` | 給 Ollama 的模型與設定 |

### 3. 匯入本機 Ollama
把 Drive 的 `tymetro_qwen35/gguf/` 下載到專案的 `outputs/qwen35_gguf/`（`outputs/` 不進 Git），然後：

```powershell
cd outputs\qwen35_gguf
ollama create tymetro-qwen35 -f Modelfile
ollama run tymetro-qwen35 "你好，請自我介紹"
```

### 4. 啟動網頁助理

```powershell
python -m scripts.serve_demo --engine ollama
```

開 <http://127.0.0.1:8765>。預設模型名稱 `tymetro-qwen35`；要換模型用 `--ollama-model`，例如拿未微調的 `qwen3.5:9b` 對照：

```powershell
python -m scripts.serve_demo --engine ollama --ollama-model qwen3.5:9b
```

網頁的班表答案仍經 `timetable_guard` 依核對資料產生，模型原始輸出在「查詢依據」裡。

## 已確認與未確認

**已在本機確認**
- Ollama 後端搭配未微調的 `qwen3.5:9b`（Ollama 0.40.21）可完成「呼叫工具 → 取得班表 → 回答」整個流程。未微調模型會把「第二航廈」對成 A2（應為 A13），追問時舉了不在機捷上的「板橋站」——這正是微調要修正的。
- 資料轉換、遮罩、評分程式（見上）。

**尚未確認（要等第一次 Colab 執行）**
- 目前 Colab 環境安裝最新 Unsloth 後能否順利載入 Qwen3.5（文件中的版本需求為 transformers v5）。
- L4 的實際顯存是否足夠。
- **自製 Qwen3.5 GGUF 能否被 Ollama 匯入。** Unsloth 文件（2026 年 3 月）寫到 Qwen3.5 GGUF 因視覺模組分檔而無法在 Ollama 使用；本機 Ollama 已能執行官方 `qwen3.5:9b`，但自製純文字 GGUF 是否可用仍須實測。

## 匯入 Ollama 失敗時的備案

1. **先確認 Ollama 是最新版**後重試 `ollama create`。
2. **用 llama.cpp 執行**：`llama-server -m <模型>.gguf --jinja -c 4096 --port 8080` 可提供 OpenAI 相容 API 並解析 Qwen3.5 工具呼叫；網頁後端目前只接 Ollama 原生 API，需另外加一個小轉接層。
3. **不經 GGUF**：Drive 上的 `adapter/` 可在有足夠顯存的機器用 transformers + PEFT 載入（RTX 4060 8 GB 跑 16-bit 9B 不夠）。
