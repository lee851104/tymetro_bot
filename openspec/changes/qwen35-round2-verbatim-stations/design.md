# Design

## Context

- 訓練資料由 `scripts/prepare_training.py` 產生，來源有兩種：
  - `data/raw/qa/*.md` 審閱過的原稿。原稿保留供稽核，不直接修改，差異以程式內的覆寫表處理，例如現有的 `CAPABILITY_REPLACEMENTS`。
  - `data/training_cases.json` 自編案例，以 `origin`、`destination` 欄位產生工具呼叫。
- 工具結果在建置時由 `dispatch_tool` 實際查詢產生；最終回答由 `render_answer(result)` 產生。回答裡的站碼來自工具解析結果，不受參數寫法影響。
- 2026-12-05 已驗證：19 組改寫後的原話（如「A8 長庚醫院站」、「機場第二航廈」、「二航」、「老街溪站」）交給 `dispatch_tool`，回傳結果和原本的站碼參數逐欄完全相同。
- `src/model_inference.py` 已有 `calls_equivalent`：兩組參數各自查詢後比較結果，查詢失敗或站名無效時不算相等。4B 評估流程已在使用。
- 第一輪筆記本由本機暫存資料夾的建置腳本產生，repo 內沒有這支腳本。
- `qwen35-model-training` 與 `local-model-backend` 的現行需求只存在於尚未 archive 的 `add-qwen35-colab-ollama`。

## Goals / Non-Goals

**Goals:**
- 訓練資料的工具參數寫法只有一種規則，並在建置時自動檢查，避免再次混用。
- 評分、對照與預設模型的決定，都以「工具查到什麼」為準，不看參數字面。
- 第二輪訓練、評估、匯入可以從 repo 重現，不依賴本機暫存檔。

**Non-Goals:**
- 不修正 `timetable_guard` 的語法覆蓋（如「林口到新北產業園區最近的車」解析失敗），另案處理。
- 不讓模型記住票務或政策內容，也不新增知識查詢工具。
- 不增加訓練資料筆數，不調整 LoRA rank 或目標模組。
- 不修改共用的 `SYSTEM_PROMPT` 與 `TOOL_SCHEMA`。

## Decisions

1. **照抄旅客對該站的完整說法。** 旅客寫「A8 長庚醫院站」就傳「A8 長庚醫院站」，寫「二航」就傳「二航」。規則是「參數是旅客訊息的子字串」，可以機械檢查，模型也不用判斷要保留哪一段。替代方案「只留站碼或只留站名」需要多一條判斷規則，又會讓模型練習轉換，正是這次要消除的行為。
2. **改寫位置。** 自編案例直接改 `data/training_cases.json` 的 `origin`、`destination`。原稿對話 001、002、003、004、042 在 `prepare_training.py` 新增 `TOOL_ARGUMENT_WORDING` 覆寫表，原稿不動。這和既有的 `CAPABILITY_REPLACEMENTS` 作法一致，也保留稽核追溯。
3. **用 `route_codes` 記錄預期車站，作為改寫前後一致的依據。** 每筆會成功查班的工具案例都加上 `route_codes`（如 `["A12","A22"]`），原稿對話的站碼寫在覆寫表內。`validate_training.py` 用 `route_codes` 查一次，比較結果和樣本中的工具結果是否完全相同。預期需要釐清的案例（A005–A008）不設 `route_codes`。替代方案「只在實作時跑一次比對」沒辦法防止日後改資料時又出錯。
4. **原話檢查。** 先把參數和該樣本所有 user 訊息做 NFKC 正規化，參數必須是其中一則訊息的子字串。比對時不去除空白，避免把「A8 林口站」這類刻意不一致的案例誤判為合格。
5. **評分重用 `calls_equivalent`。** 筆記本 clone repo 後直接 import，不在筆記本內重寫一份。同時保留字面完全一致數，方便和第一輪比較。`src/model_inference.py` 的頂層 import 只有標準函式庫和 `src.bot_tools`；Unsloth 只在 `load_generator` 內部 import，所以在 Colab 直接 import 沒有問題。
6. **對照腳本直接呼叫後端，不經網頁服務。** 新增 `scripts/compare_ollama.py`：用 `QwenChat` 加上 `load_ollama_generator` 走跟網頁完全相同的流程（含時刻表核對），不需要先啟動兩個網頁服務。題組放在 `data/eval/engine_comparison.jsonl`，每題的預期是 `route`、`clarify` 或 `no_tool` 其中一種，接續題用 `follow_up_of` 指向上一題。結果寫到 `outputs/eval/`。為避免顯示卡反覆切換模型，同一個模型的題目跑完再換下一個。
7. **判定規則。** 預期為 `route` 時，模型的工具呼叫查到的起訖站要等於預期；預期為 `clarify` 或 `no_tool` 時，模型不得呼叫工具。回答內容不自動判分，原文寫進結果檔供人工檢查。這次寵物題的問題靠人工檢查發現，自動判分容易誤判。
8. **學習率 1e-4 → 5e-5，其他不變。** 第一輪的問題主要出在資料矛盾，先只改資料和一個超參數，才看得出哪個改動有效。替代方案「拿掉一般問答」會失去追問與拒答行為的訓練，所以不採用。
9. **第二輪模型以新名稱匯入：`tymetro-qwen35-r2`。** 保留第一輪模型方便三方對照。預設模型改為 `qwen3.5:9b`；要等第二輪通過對照規則，才另外決定是否改預設。2026-12-05 對照結果：第二輪 6/6、`qwen3.5:9b` 5/6、第一輪 3/6，依規則把預設改為 `tymetro-qwen35-r2`；`qwen3.5:9b` 保留為 `BASE_OLLAMA_MODEL`，作為之後對照的基準。
10. **筆記本建置腳本移進 repo：`scripts/build_qwen35_notebook.py`。** 第一輪的腳本從暫存資料夾複製進 repo 後再修改。

## Risks / Trade-offs

- [資料修正後，微調模型可能只和原模型打平] → 依規則維持原模型為預設，這是可接受的結果；文件記錄結論。
- [共用資料改變，4B 路徑若重訓會得到不同結果] → 規則和共用的系統提示一致；4B 既有 adapter 與報告不受影響；manifest 雜湊會隨重建更新。
- [對照題組只有 6 題起跳，變異大] → 結果檔保留逐題原文；題組可以擴充，但判定規則不變。
- [時刻表核對機制本身會漏判部分問法] → 對照只看模型的工具呼叫，不看最終顯示的答案來源，避免把核對機制的問題算到模型頭上。
- [需要再花一次 Colab 運算單元] → 先在本機完成資料、評分器、對照腳本與測試，確認無誤才上 Colab。

## Migration Plan

1. `add-qwen35-colab-ollama` 補完任務 2.4 後先 archive，讓兩個 capability 進入主 spec。
2. 本機完成資料改寫、驗證、評分器、對照腳本、預設模型變更並通過測試，然後 push 到 `qwen35-round2` 分支（main 不動）。筆記本第 3 格的 `BRANCH` 指向該分支。
3. Colab 重新執行筆記本，產出第二輪 GGUF，以 `tymetro-qwen35-r2` 匯入 Ollama。
4. 執行對照腳本，比較 `qwen3.5:9b`、`tymetro-qwen35`、`tymetro-qwen35-r2`；依規則決定是否變更預設。
5. 依對照結論合併分支到 main；合併前把 `BRANCH` 改回 `'main'` 並重新產生筆記本。
6. 回滾：啟動時以 `--ollama-model` 指定任一模型即可，不需改程式；分支尚未合併前，main 完全不受影響。
