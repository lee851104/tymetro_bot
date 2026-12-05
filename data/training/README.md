# 目前的 SFT 資料

`train.jsonl` 70 筆、`val.jsonl` 17 筆，共 87 筆；由 `python -m scripts.prepare_training` 重建。修改原稿請至 [`data/raw/qa/`](../raw/qa/README.md)，補充案例請編輯上層的 `training_cases.json`，再重建與檢查，不直接修改輸出的 JSONL。

來源：45 筆原稿的靜態／追問對話、29 筆一般班表工具對話、2 筆可重現的工具故障、11 筆新增行為對話。靜態原稿保留追溯 ID，並標示仍需核對當前政策。各筆 `provenance` 是稽核資料，不放進模型提示詞。

訓練集有 22 筆工具對話：成功 14、站名需澄清 3、未快取日期 2、已無不需換車班次 1、快取無法讀取 1、停靠規則無法取得 1。案例涵蓋直達車停靠限制、短途列車篩選、跨午夜與當日最後一班。

`manifest.json` 記錄來源檔與輸出檔的 SHA-256，`python -m scripts.validate_training` 會逐一比對，來源改過就要重建。雜湊是把 CRLF 換成 LF 之後才算，等於 Git 裡存的內容；Windows 的 `core.autocrlf` 會把工作目錄的檔案換成 CRLF，這樣 Windows 和 Linux／Colab 算出來才會一樣。

## 工具參數的站名規則

工具呼叫的 `起站`、`目的站` 一律照抄旅客說的站名、暱稱或站碼，由工具辨識，不自行轉成站碼。例如旅客說「第一航廈到老街溪」，參數就是「第一航廈」、「老街溪」，不是 A12、A22。這和系統提示「把站名交給工具辨識，不猜造站碼」一致。第一輪 Qwen3.5 微調曾因資料混用兩種寫法，學到亂填站碼（見 `docs/qwen35-colab.md`）。

- 自編案例：`training_cases.json` 的 `origin`、`destination` 填旅客原話；會解析到車站的案例另填 `route_codes`（預期站碼）。
- 原稿對話：原稿保留審閱時的站碼，改寫寫在 `scripts/prepare_training.py` 的 `TOOL_ARGUMENT_WORDING`。
- `route_codes` 寫進 `provenance`，不放進模型提示詞。`python -m scripts.validate_training` 會檢查兩件事：參數必須出現在旅客訊息中；參數經工具辨識後必須等於 `route_codes`。工具辨識不出車站的案例（站名需澄清）不填 `route_codes`。

此資料量用來驗證流程與行為，不能代表各種旅客問法或全線營運例外均已覆蓋。不要將大量班次逐筆改成相似問答灌入訓練；班次更新應更新快取。20 題最終測試在 `data/eval/`，未併入此資料。
