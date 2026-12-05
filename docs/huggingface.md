# Hugging Face Space 部署

目標：[lee851104/tymetro-bot](https://huggingface.co/spaces/lee851104/tymetro-bot)。

## 執行方式

- 使用 PRO 帳號的 Gradio SDK + ZeroGPU；不需要讓本機持續開機。
- `gradio.Server` 提供原本的 HTML/CSS/JavaScript 介面；前端用固定版本的 Gradio client 進入排隊系統。
- `src/hf_model.py` 以 Transformers + PEFT 載入官方 Qwen3-4B-Instruct-2507 BF16 與同一份第二輪 LoRA。
- GPU 只在 `@spaces.GPU` 推論期間分配，佇列同時處理一筆請求。
- `QwenChat` 的對話狀態保留在 CPU 服務程序，模型生成在 ZeroGPU 執行，回到原有班表核對流程。
- 雲端不寫入本機版的 `requests.jsonl`；對話只在記憶體中保存有限輪次，重啟會清除。

## 檔案與模型版本

執行下列指令產生可上傳資料夾：

```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_hf_space
```

輸出：`outputs/huggingface_space/`。只複製明列的 31 個檔案，含程式、前端、班表、模型 tokenizer 及 LoRA；不含本機憑證、聊天紀錄、訓練資料或整份模型快取。`deployment_manifest.json` 列出各檔大小及 SHA-256。

- LoRA SHA-256：`30e0383836b9c0e7da4ccfc99c852632b4ab70791bb51a5b942c87e0de594979`
- 基礎模型 revision：`cdbee75f17c01a7cc42f958dc650907174af0554`
- 本機使用 Unsloth 4-bit；雲端使用官方基礎模型 BF16。權重精度與推論引擎不同，不能宣稱原始模型輸出逐字相同。

上傳使用 Hugging Face 官方 CLI／SDK 的已登入憑證；本次部署登入儲存在被 Git 排除的 `.hf-deploy/`，不得上傳該資料夾。可在 Hugging Face 帳號設定撤銷 CLI 授權。

## 使用限制

- ZeroGPU 受使用者額度與排隊情形影響，PRO 並不是無限 GPU。
- 未登入的訪客也有其額度限制。從 Space 主頁使用可讓 Hugging Face 辨識登入身分。
- 時刻表只涵蓋 2026-09-21 至 2026-10-04；超過範圍會明確告知。後續需更新班表與日曆，不能直接把舊班表日期往後延伸。
- `Private`：只有擁有者／協作者可見。`Protected`：介面公開、程式私有。`Public`：介面與儲存庫內容公開。

## 驗證

使用隔離的 `.venv-hf` 安裝 Gradio 6.28.0 後：

```powershell
.\.venv-hf\Scripts\python.exe -m unittest tests.test_hf_space -v
.\.venv\Scripts\python.exe -m unittest tests.test_qwen_chat tests.test_service_boundary tests.test_training_bundle -q
```

`test_hf_space` 的假模型只驗證 API、佇列、對話延續、靜態檔案界線與班次核對，不代表真正雲端 GPU 推論成功。部署後仍需在 Space 確認模型載入與實際查詢，驗證紀錄另見 `reports/huggingface_deployment.md`。

## 官方參考

- [ZeroGPU 與模型載入規範](https://huggingface.co/docs/hub/spaces-zerogpu)
- [自訂前端與 Gradio Server](https://huggingface.co/blog/introducing-gradio-server)
- [Space 可見性](https://huggingface.co/docs/hub/spaces-overview#space-visibility)
