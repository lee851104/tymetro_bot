# Spec Delta

## MODIFIED Requirements

### Requirement: Ollama engine selection
本機網頁服務 SHALL 提供 Ollama 引擎選項，可指定模型名稱（預設 `qwen3.5:9b`）與 Ollama 位址（預設本機 11434 埠）。微調模型 MUST 在固定引擎對照題組的「工具結果正確數」不低於原模型、且至少一項判定勝過原模型後，才可改為預設模型。

#### Scenario: 以未微調模型對照
- **WHEN** 以 `--engine ollama --ollama-model qwen3.5:9b` 啟動
- **THEN** `/api/bootstrap` 回報模型狀態 `ready`，模型名稱含 `qwen3.5:9b`

#### Scenario: 未指定模型
- **WHEN** 以 `--engine ollama` 啟動且未指定 `--ollama-model`
- **THEN** 使用 `qwen3.5:9b`，頁面顯示「Qwen3.5 9B · Ollama (qwen3.5:9b)」

#### Scenario: 使用微調模型
- **WHEN** 以 `--engine ollama --ollama-model tymetro-qwen35` 啟動
- **THEN** 使用微調模型回答，頁面顯示的模型名稱含 `tymetro-qwen35`
