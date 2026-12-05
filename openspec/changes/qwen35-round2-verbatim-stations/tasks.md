# Tasks

## 1. 訓練資料改寫與檢查

- [x] 1.1 `data/training_cases.json`：把 T001、T003–T008、T011、B001、V001–V003、B002 的 `origin`/`destination` 改成旅客原話，並在所有會成功查班的工具案例加上 `route_codes`；驗證：逐筆用 `dispatch_tool` 比對原話與 `route_codes` 的結果完全相同
- [x] 1.2 `scripts/prepare_training.py`：新增 `TOOL_ARGUMENT_WORDING` 覆寫原稿對話 001、002、003、004、042 的參數（原稿 `data/raw/qa/` 不動，覆寫表內附站碼）；驗證：`python -m scripts.prepare_training` 重建後，這 5 筆的工具參數為原話，最終回答與重建前相同
- [x] 1.3 `scripts/validate_training.py`：新增原話檢查（NFKC 後須為 user 訊息子字串）與 `route_codes` 結果一致檢查，錯誤訊息含樣本 ID；驗證：`tests/test_training_bundle.py` 新增「參數改回站碼會失敗」「route_codes 不符會失敗」兩個測試並通過
- [x] 1.4 重建 `data/training/` 並更新 `data/training/README.md` 的工具參數規則說明；驗證：`python -m scripts.validate_training` 無錯誤，22 筆訓練集工具呼叫中無任何參數不是旅客原話
- [x] 1.5 確認 Qwen3.5 轉換仍正常；驗證：`python -m scripts.prepare_qwen35 --check --model Qwen/Qwen3.5-9B` 120 筆全部通過，`python -m unittest tests.test_prepare_qwen35` 通過

## 2. 評分與筆記本

- [x] 2.1 把暫存資料夾的筆記本建置腳本移進 `scripts/build_qwen35_notebook.py`，並確認用它重新產生的筆記本和目前的 `notebooks/train_qwen35_colab.ipynb` 程式格相同；驗證：比對兩者程式格內容一致
- [x] 2.2 評分器改用 `src.model_inference.calls_equivalent`，報告「工具判斷正確」「工具結果正確」「完全一致」三個數字；學習率改為 5e-5 並寫進 `train_metrics.json`；結尾匯入說明改為 `tymetro-qwen35-r2`；驗證：本機以真實 Qwen3.5 tokenizer 跑評分器，標準答案三項皆 120/120，另將一筆預期改成等價站碼時計入工具結果正確、不計完全一致
- [x] 2.3 重新產生筆記本並更新 `docs/qwen35-colab.md`（第一輪結果與原因、第二輪改動、`tymetro-qwen35-r2` 匯入步驟）；驗證：筆記本所有程式格可被 Python 解析，文件中的指令可照抄執行

## 3. 對照題組與預設模型

- [x] 3.1 新增 `data/eval/engine_comparison.jsonl`，收錄 2026-12-05 的 6 題（預期分別為 route、route、route、clarify、route（接續）、no_tool）；驗證：每題 `route` 的預期站碼以 `dispatch_tool` 查詢為 ok
- [x] 3.2 新增 `scripts/compare_ollama.py`：以 `QwenChat` 加 `load_ollama_generator` 依序跑多個模型，接續題沿用同一 session，結果寫到 `outputs/eval/engine_comparison_<時間>.json` 並印出各模型工具結果正確數；新增測試以假 generator 驗證判定規則（route 正確／錯站碼／clarify 不應呼叫工具）；驗證：`python -m unittest` 對應測試通過
- [x] 3.3 `src/ollama_model.py` 預設模型改為 `qwen3.5:9b`，同步更新 `tests/test_ollama_model.py` 與 `scripts/serve_demo.py` 說明；驗證：`--engine ollama` 未指定模型時，`/api/bootstrap` 顯示 `qwen3.5:9b`（4.4 之後預設改為 `tymetro-qwen35-r2`）
- [x] 3.4 以本機 Ollama 對 `qwen3.5:9b` 與 `tymetro-qwen35` 執行對照腳本，作為第一輪基準並記錄在 `docs/qwen35-colab.md`；驗證：結果與 2026-12-05 網頁實測一致（第一輪模型 3 題明確起訖站的站碼錯誤）

## 4. 整合

- [x] 4.1 全部測試通過；驗證：`python -m unittest discover -s tests` OK
- [x] 4.2 commit 到 `qwen35-round2` 分支並 push（main 不動），筆記本第 3 格 `BRANCH` 指向該分支，使 Colab 可 clone 到新資料與筆記本；驗證：GitHub 上該分支的 `notebooks/train_qwen35_colab.ipynb` 學習率為 5e-5、`BRANCH = 'qwen35-round2'`
- [x] 4.3 在 Colab L4 執行第二輪，將 GGUF 以 `ollama create tymetro-qwen35-r2 -f Modelfile` 匯入；驗證：Drive 有新的 `val_compare.json`，`ollama run tymetro-qwen35-r2` 可對話。結果：GGUF 5,831,992,544 bytes，內容與第一輪不同，已匯入（Ollama ID `8a0d865cdcbc`），對照腳本經 Ollama API 完成 6 題對話。GGUF 由筆記本第 11 格產生，`val_compare.json` 由先執行的第 10 格寫入 Drive；本機尚未下載核對
- [x] 4.4 對三個模型執行對照腳本，依規則決定預設模型並把結論寫進 `docs/qwen35-colab.md` 與 `MODEL_CARD.md`；驗證：結果檔存在，文件寫明各模型工具結果正確數與採用的預設模型。結果：`outputs/eval/engine_comparison_20261205-224711.json`，第二輪 6/6、`qwen3.5:9b` 5/6、第一輪 3/6；預設改為 `tymetro-qwen35-r2`（`src/ollama_model.py`、spec delta 同步更新）

## Workflow follow-up

- 依 4.4 的結論決定是否把 `qwen35-round2` 合併到 main；合併前先把 `scripts/build_qwen35_notebook.py` 的 `BRANCH` 改回 `'main'` 並重新產生筆記本。（2026-12-05 第二輪通過對照，`BRANCH` 已改回 `'main'` 並合併）
- 本 change archive 前，先補完 `add-qwen35-colab-ollama` 任務 2.4 並 archive 該 change，讓 `qwen35-model-training` 與 `local-model-backend` 進入主 spec。
- 審查通過後 archive 本 change。
