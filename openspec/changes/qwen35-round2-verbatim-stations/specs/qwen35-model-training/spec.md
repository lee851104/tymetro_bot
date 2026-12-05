# Spec Delta

## ADDED Requirements

### Requirement: Tool station arguments copy the traveler's wording
訓練與驗證資料中，每筆工具呼叫的起站與目的站 SHALL 照抄旅客在該對話中說過的站名、暱稱或站碼，不得改寫成旅客沒說過的站碼或站名。不符合者 MUST 使資料建置失敗並指出樣本 ID。

#### Scenario: 旅客說站名
- **WHEN** 旅客問「第一航廈到老街溪，現在有不必換車的班次嗎？」
- **THEN** 工具呼叫的起站為「第一航廈」、目的站為「老街溪」，而非 A12、A22

#### Scenario: 旅客說站碼
- **WHEN** 旅客問「A8 去 A10，最近兩班可以搭的車是幾點？」
- **THEN** 工具呼叫的起站為「A8」、目的站為「A10」

#### Scenario: 參數不是旅客原話
- **WHEN** 某筆樣本的旅客只說「第二航廈」，工具參數卻是「A13」
- **THEN** 資料建置失敗，錯誤訊息包含該樣本 ID

### Requirement: Rewritten arguments keep the same tool outcome
改寫後的工具參數交給查班工具時，查詢結果 MUST 與改寫前相同（相同的解析車站、班次或釐清狀態）；不同時資料建置 MUST 失敗並指出樣本 ID。

#### Scenario: 改寫前後結果一致
- **WHEN** 樣本 T003 的參數由 A12、A22 改為「第一航廈」、「老街溪」
- **THEN** 工具回傳的起訖站仍為 A12、A22，班次與改寫前相同

### Requirement: Fixed engine comparison set
系統 SHALL 提供固定的引擎對照題組，至少包含 2026-12-05 網頁實測的 6 題（明確起訖站 3 題、缺起站追問 1 題、接續補起站 1 題、非查班問答 1 題），並能對兩個 Ollama 模型以相同查詢時間逐題執行，記錄模型的工具呼叫、工具結果是否與預期相同、回答來源與耗時。

#### Scenario: 執行對照
- **WHEN** 對 `qwen3.5:9b` 與微調模型執行對照題組
- **THEN** 產出一份結果檔，逐題列出兩個模型的工具呼叫與判定，並彙總各模型的「工具結果正確數」

#### Scenario: 接續題沿用同一段對話
- **WHEN** 題組中的「我在A3」標記為接續上一題
- **THEN** 該題與上一題使用同一個對話 session 送出

## MODIFIED Requirements

### Requirement: Base versus fine-tuned comparison
評估 SHALL 在相同驗證樣本、相同提示、關閉思考、貪婪解碼下，分別報告原模型與微調後的「工具判斷正確數」、「工具結果正確數」與「完全一致數」。「工具結果正確」指模型的工具參數與預期參數交給查班工具後得到相同結果；查詢失敗或站名無效的結果 MUST 不算正確。

#### Scenario: 評分器對標準答案
- **WHEN** 以標準答案的 chat template 輸出當作模型輸出評分
- **THEN** 120 筆樣本全部判定完全一致，工具結果亦全部正確

#### Scenario: 站名與站碼等價
- **WHEN** 預期參數為「第二航廈」，模型輸出「A13」
- **THEN** 該筆計為工具結果正確，但不計為完全一致

#### Scenario: 錯誤站碼
- **WHEN** 預期起站為「第二航廈」，模型輸出「A12」
- **THEN** 該筆不計為工具結果正確
