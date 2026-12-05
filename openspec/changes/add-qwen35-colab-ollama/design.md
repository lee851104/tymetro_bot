# Design

## Context

- 現行推論流程：`QwenChat` 以 `loader(adapter) -> (generate, evidence)` 取得 `generate(messages, tools) -> 文字`，`run_turn` 解析 Qwen3 格式 `<tool_call>{JSON}</tool_call>` 並執行工具，`timetable_guard` 再以時刻表核對答案。
- Qwen3.5-9B 是圖文模型（`Qwen3_5ForConditionalGeneration`），chat template 使用 XML 工具呼叫，且只對「最後使用者訊息之後」的助理回合加入空 `<think></think>`。
- 本機 Ollama 0.40.21 已可執行官方 `qwen3.5:9b`，其 Modelfile 使用 `RENDERER qwen3.5`、`PARSER qwen3.5`。
- 動機見 proposal.md。

## Goals / Non-Goals

**Goals:**
- 不改動 `run_turn`、`QwenChat` 對話邏輯與時刻表核對即可接上 Ollama。
- 訓練格式與推論格式逐 token 一致，並可在本機 CPU 驗證。

**Non-Goals:**
- 不更新 Hugging Face ZeroGPU 部署。
- 不支援 llama.cpp / OpenAI 相容 API（列為備案）。
- 不訓練思考模式、不使用視覺功能。

## Decisions

1. **16-bit LoRA，非 QLoRA。** Unsloth 文件不建議以 4-bit 訓練 Qwen3.5；9B 約需 22 GB，選 L4（24 GB），不足改 A100。替代方案 QLoRA 省顯存但有量化誤差風險。
2. **每個助理回合一筆樣本。** 整段對話一次遮罩時，前面回合會以推論時不會出現的格式（缺 think 區塊）被訓練；拆回合後每筆都等於真實推論情境。代價是 87 筆變 120 筆、提示重複計算，訓練時間略增，可接受。
3. **使用模型自帶 chat template，不維護自訂模板。** 避免與 Ollama `RENDERER qwen3.5` 分歧。
4. **以 transformers `Trainer` + `DataCollatorForSeq2Seq` 訓練預先分詞的資料。** 避免 TRL 版本間對 labels 欄位處理的差異；替代方案 `SFTTrainer` + `assistant_only_loss` 依賴模板支援 generation 標記。
5. **原模型基準在套 LoRA 前評估。** Unsloth 推論加速下 `disable_adapter()` 是否完全生效無法保證；先評原模型再加 LoRA，對照必然是真正的原模型。代價是評估分成兩格。
6. **Checkpoint 存 Drive、每次執行獨立資料夾。** 斷線不遺失是使用者明確要求；以時間戳記子資料夾避免與舊執行混用。替代方案存本機磁碟較快，但斷線即遺失。
7. **Ollama 原生 `/api/chat`，回覆轉回 Qwen3 文字格式。** Ollama 已解析 XML 工具呼叫為結構化資料；轉成 `<tool_call>{JSON}</tool_call>` 後可直接沿用 `run_turn` 與既有評估程式。只用標準函式庫 `urllib`，不增加依賴。
8. **Ollama context 4096。** Qwen3.5 工具說明約 700 tokens，加上最多三輪歷史，2048 不足。

## Risks / Trade-offs

- [自製 Qwen3.5 GGUF 可能無法匯入 Ollama（Unsloth 2026-03 文件提及視覺模組分檔問題）] → 筆記本同時保存 adapter；文件列出 llama.cpp 與 transformers 備案；首次匯入列為待驗證任務。
- [Colab 套件版本漂移導致 Qwen3.5 載入失敗] → 安裝格印出版本；文件註明需 transformers v5。
- [L4 顯存不足] → 改選 A100；最長樣本 1,068 tokens 已壓低需求。
- [驗證集僅 26 筆，結果變異大] → 報告同時列原模型對照，避免單看 loss。
- [筆記本依賴 GitHub 公開儲存庫] → 使用前須 push；替代為上傳資料到 Drive（未實作）。

## Migration Plan

並行新增，不取代既有 4B 路徑：`--engine qwen` 行為不變；確認 9B 成效後再決定是否改預設引擎或更新雲端部署。回滾只需改回 `--engine qwen`。
