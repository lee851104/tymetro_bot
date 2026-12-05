# Proposal

## Why

2026-12-05 的網頁實測中，第一輪 Qwen3.5-9B LoRA（`tymetro-qwen35`）比未微調的 `qwen3.5:9b` 差：它把站名轉成錯誤的站碼（第二航廈 → A12、林口 → A1），一般問答也會亂答。主因是訓練資料互相矛盾。系統提示要求「把站名交給工具辨識，不猜造站碼」，但訓練集 22 筆工具呼叫中有 11 筆自行把站名轉成站碼。模型只學到「要填站碼」，沒學會怎麼對應。另一個問題是評分用參數完全比對，傳「第二航廈」會被判錯，即使工具查到的就是 A13。這個評分方式會讓錯的那一套看起來比較好。

## What Changes

- 訓練資料的工具參數一律照抄旅客在對話中說的站名、暱稱或站碼，不再自行轉成站碼。共改寫 18 筆：訓練集 11 筆、驗證集 7 筆。建置時檢查每個參數都是旅客原話的一部分，而且工具解析出的車站和改寫前相同。
- 評分改為比對工具查詢結果：預期和實際的參數交給工具後，結果相同就算正確。字面完全一致的數字仍然保留，作為參考。
- 新增固定對照題組（含 2026-12-05 網頁實測的 6 題）和對照腳本，直接透過 Ollama 後端比較兩個模型。
- **BREAKING**：`--engine ollama` 的預設模型從 `tymetro-qwen35` 先改為 `qwen3.5:9b`。微調模型要在對照題組上勝過原模型，才可成為預設；第二輪 `tymetro-qwen35-r2` 已通過（6/6 對 5/6），預設改為 `tymetro-qwen35-r2`。
- 第二輪訓練調低學習率（1e-4 → 5e-5），降低一般問答被改成固定口吻的程度。政策類內容不靠微調記憶，不在這次範圍內。
- 共用的 `data/training/` 會一併更新。Qwen3 4B 路徑之後若重新訓練，也會使用改寫後的資料。這和兩者共用的系統提示一致。

## Capabilities

### New Capabilities

（無）

### Modified Capabilities

- `qwen35-model-training`：新增「工具參數照抄旅客原話」與「固定對照題組」需求；修改「原模型與微調後對照」的正確判定方式（改為比對工具查詢結果）。
- `local-model-backend`：修改「Ollama 引擎選項」的預設模型，並訂定微調模型改為預設的條件。

這兩個 capability 目前只存在於尚未 archive 的 `add-qwen35-colab-ollama` change 中。本 change MUST 在該 change archive 之後才 archive。

## Impact

- 資料：`data/training_cases.json`（T、V、B 系列的起訖站）、`scripts/prepare_training.py`（原稿對話 001、002、003、004、042 的參數覆寫）、重建 `data/training/*.jsonl` 與 `manifest.json`。
- 驗證：`scripts/validate_training.py` 新增參數照抄與解析一致檢查；`tests/test_training_bundle.py` 補測試。
- 評估：`notebooks/train_qwen35_colab.ipynb`（評分器、學習率）。第一輪的筆記本建置腳本只存在本機暫存資料夾，這次移進 repo（`scripts/build_qwen35_notebook.py`）後再重新產生。另外新增對照題組與對照腳本。
- 後端：`src/ollama_model.py` 預設模型名稱；`docs/qwen35-colab.md` 更新流程與第一輪結果。
- 外部：需要再用 Colab L4 訓練一次（約與第一輪相同的運算單元）。
