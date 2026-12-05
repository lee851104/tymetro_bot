# Spec Delta

## MODIFIED Requirements

### Requirement: Ollama engine selection
本機網頁服務 SHALL 提供 Ollama 引擎選項，可指定模型名稱（預設 `tymetro-qwen35-r2`）與 Ollama 位址（預設本機 11434 埠）。微調模型 MUST 在固定引擎對照題組的「工具結果正確數」不低於未微調的 `qwen3.5:9b`、且至少一項判定勝過它，才可作為預設模型；沒有微調模型通過時，預設 MUST 為 `qwen3.5:9b`。

#### Scenario: 以未微調模型對照
- **WHEN** 以 `--engine ollama --ollama-model qwen3.5:9b` 啟動
- **THEN** `/api/bootstrap` 回報模型狀態 `ready`，模型名稱含 `qwen3.5:9b`

#### Scenario: 未指定模型
- **WHEN** 以 `--engine ollama` 啟動且未指定 `--ollama-model`
- **THEN** 使用 `tymetro-qwen35-r2`，頁面顯示「Qwen3.5 9B · Ollama (tymetro-qwen35-r2)」

#### Scenario: 預設模型尚未匯入
- **WHEN** 以 `--engine ollama` 啟動、未指定模型，且 Ollama 沒有 `tymetro-qwen35-r2`
- **THEN** 模型狀態為錯誤，訊息說明可用 `ollama create` 匯入，或以 `--ollama-model` 改用其他模型（例如 `qwen3.5:9b`）
