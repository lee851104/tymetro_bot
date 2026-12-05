# Spec Delta

## Purpose

定義如何把專案的站務對話資料轉成 Qwen3.5 訓練樣本、在雲端 GPU 訓練 LoRA、評估成效，並產出可在本機 Ollama 執行的模型檔。

## ADDED Requirements

### Requirement: Turn-level training samples
系統 SHALL 將每筆訓練對話中的每個助理回合轉為一筆獨立樣本，樣本只包含該回合之前的對話與該回合本身。

#### Scenario: 多輪對話拆成多筆樣本
- **WHEN** 一筆對話含兩個助理回合（先追問起站、再呼叫工具）
- **THEN** 產生兩筆樣本，各自以對應的助理回合結尾，且樣本 ID 不重複

### Requirement: Training text matches inference format
每筆樣本的訓練文字 MUST 以「非思考模式下推論時送給模型的提示」為開頭，且分詞後提示與回答的邊界不得被切開；不符合者 MUST 使轉換失敗並指出樣本 ID。

#### Scenario: 提示是訓練文字的前綴
- **WHEN** 以 Qwen3.5 官方 chat template 轉換全部 87 筆對話
- **THEN** 120 筆樣本全部通過前綴與分詞邊界檢查

#### Scenario: 格式不符時中止
- **WHEN** 某筆樣本的推論提示不是訓練文字的前綴
- **THEN** 轉換拋出錯誤並包含該樣本 ID，不產生部分資料集

### Requirement: Loss only on the final assistant turn
訓練標籤 SHALL 只涵蓋樣本最後一個助理回合（含結尾標記），系統提示、使用者訊息、工具回傳與較早的助理回合 MUST 不計 loss。

#### Scenario: 工具呼叫回合
- **WHEN** 樣本最後一回合是工具呼叫
- **THEN** 計 loss 的內容以 `<tool_call>` 開始、以 `<|im_end|>` 結束，且不含先前助理回合的文字

### Requirement: Sample length limit
任何樣本超過設定的最大長度（預設 2048 tokens）時，轉換 MUST 失敗，不得截斷後訓練。

#### Scenario: 超長樣本
- **WHEN** 最大長度設為 10 tokens
- **THEN** 轉換拋出「exceeds」錯誤

### Requirement: Training outputs persist outside the runtime
雲端訓練 SHALL 把 checkpoint、LoRA adapter、訓練指標、驗證對照結果與 GGUF 模型存到使用者的雲端硬碟，執行環境中斷後仍可取得。

#### Scenario: 訓練完成
- **WHEN** 筆記本執行完訓練與匯出步驟
- **THEN** 雲端硬碟 `tymetro_qwen35/` 內有 `adapter/`、`train_metrics.json`、`val_compare.json` 與 `gguf/`（含 Q4_K_M 模型與 Modelfile）

### Requirement: Base versus fine-tuned comparison
評估 SHALL 在相同驗證樣本、相同提示、關閉思考、貪婪解碼下，分別報告原模型與微調後的「工具判斷正確數」與「完全正確數」。

#### Scenario: 評分器對標準答案
- **WHEN** 以標準答案的 chat template 輸出當作模型輸出評分
- **THEN** 120 筆樣本全部判定完全正確

### Requirement: Ollama-ready export
匯出 SHALL 產生 Q4_K_M GGUF 與 Modelfile，Modelfile MUST 指定 Qwen3.5 的工具呼叫解析方式並設定溫度 0。

#### Scenario: 本機匯入
- **WHEN** 使用者在下載的 `gguf/` 資料夾執行 `ollama create tymetro-qwen35 -f Modelfile`
- **THEN** Ollama 建立名為 `tymetro-qwen35` 的模型，可回應對話並回傳結構化工具呼叫
