# Spec Delta

## Purpose

讓網頁助理以本機 Ollama 上的模型回答旅客問題，同時保留既有的工具查班與時刻表核對行為。

## ADDED Requirements

### Requirement: Ollama engine selection
本機網頁服務 SHALL 提供 Ollama 引擎選項，可指定模型名稱（預設 `tymetro-qwen35`）與 Ollama 位址（預設本機 11434 埠）。

#### Scenario: 以未微調模型對照
- **WHEN** 以 `--engine ollama --ollama-model qwen3.5:9b` 啟動
- **THEN** `/api/bootstrap` 回報模型狀態 `ready`，模型名稱含 `qwen3.5:9b`

### Requirement: Tool call round trip
模型回傳工具呼叫時，系統 SHALL 執行查班工具、把結果交回模型取得最終回答；送往模型的思考模式 MUST 關閉、溫度 MUST 為 0。

#### Scenario: 起訖站明確的查班
- **WHEN** 旅客於 2026-09-21 10:00 問「我在A8，要去A13，下一班幾點？」
- **THEN** 模型呼叫 `get_next_trains`（A8、A13、該時間），回答來源為時刻表，列出 10:07 直達車與 10:08 普通車

### Requirement: Grounded timetable answers
使用 Ollama 引擎時，顯示給旅客的班次內容 SHALL 與其他引擎相同，由核對過的時刻表產生；模型原始輸出 MUST 保留於查詢依據供檢查。

#### Scenario: 模型文字與班表不符
- **WHEN** 模型最終回答的班次與工具結果不一致
- **THEN** 顯示的答案採用時刻表產生的內容，原始模型文字仍可在回應的 `raw_output` 看到

### Requirement: Startup failure reporting
Ollama 無法連線或指定模型不存在時，系統 MUST 在載入階段回報錯誤狀態，查詢 MUST 回覆模型未就緒，而非改用固定答案。

#### Scenario: 模型未建立
- **WHEN** 指定的 Ollama 模型不存在
- **THEN** 模型狀態為 `error`，錯誤訊息提示先執行 `ollama create`

#### Scenario: Ollama 未啟動
- **WHEN** Ollama 服務無法連線
- **THEN** 模型狀態為 `error`，錯誤訊息說明無法連線的位址

### Requirement: Context limit handling
提示加上生成長度超過設定的 context（4096 tokens）時，系統 MUST 回覆「對話過長，請開新對話」類型的錯誤。

#### Scenario: 對話過長
- **WHEN** Ollama 回報的提示 token 數加上生成上限超過 4096
- **THEN** 查詢回覆 context_limit 錯誤

### Requirement: Model identity shown to users
網頁顯示的模型名稱 SHALL 來自目前使用的後端，不得固定顯示其他模型名稱。

#### Scenario: Ollama 引擎回應
- **WHEN** 以 Ollama 引擎回答一次查詢
- **THEN** 回應與頁面查詢依據顯示「Qwen3.5 9B · Ollama (模型名稱)」
