# Qwen3.5-9B：Colab 訓練、Ollama 部署、接回網頁

更新日期：2026-12-05（第二輪完成，`tymetro-qwen35-r2` 已設為 Ollama 預設模型）。原本的 Qwen3 4B 流程（本機 RTX 4060、`scripts/train_lora.py`）維持不變；本文件是另一條並行路線。

## 總覽

```
[Colab L4]  unsloth/Qwen3.5-9B（16-bit）──► LoRA 訓練（87 筆對話 → 120 筆回合樣本）
                                           ├─► adapter、指標、驗證對照 → Drive tymetro_qwen35/round2/
                                           └─► 合併 + GGUF Q4_K_M + Modelfile → Drive tymetro_qwen35/round2/gguf/
[本機]      下載 GGUF ──► ollama create tymetro-qwen35-r2 ──► compare_ollama 對照 ──► serve_demo --engine ollama
```

| 檔案 | 用途 |
| --- | --- |
| `notebooks/train_qwen35_colab.ipynb` | Colab 筆記本，從上往下執行 |
| `scripts/build_qwen35_notebook.py` | 產生上面的筆記本；改筆記本請改這支再執行 `python scripts/build_qwen35_notebook.py` |
| `scripts/prepare_qwen35.py` | 把對話轉成 Qwen3.5 格式；`--check` 可在本機用 CPU 驗證 |
| `scripts/compare_ollama.py` | 用固定題組比較多個 Ollama 模型（題組在 `data/eval/engine_comparison.jsonl`） |
| `src/ollama_model.py` | 網頁助理的 Ollama 後端 |
| `scripts/serve_demo.py --engine ollama` | 用 Ollama 模型啟動網頁（預設 `tymetro-qwen35-r2`） |

## 第一輪結果與原因（2026-12-05）

第一輪模型 `tymetro-qwen35` 在 Colab L4 訓練完成，GGUF（Q4_K_M，5,831,992,544 bytes）也成功匯入 Ollama，但網頁實測**比未微調的 `qwen3.5:9b` 差**：

- 明確起訖站的 3 題，起訖站碼全都填錯，例如「第二航廈 → 台北車站」填成 A12→A1，「林口 → 新北產業園區」填成 A1→A2。原模型把站名直接交給工具，3 題都查對。
- 寵物題答成「A12 動物園站有寵物專用電梯」，但訓練資料裡其實有正確答案（寵物要裝在籠內）。

用 `scripts/compare_ollama.py` 跑固定題組（查詢時間 2026-09-21 10:00）重現了同樣的結果，結果檔為 `outputs/eval/engine_comparison_20261205-181639.json`：

| 題目 | 預期 | `qwen3.5:9b` | `tymetro-qwen35`（第一輪） |
| --- | --- | --- | --- |
| E01 我在第二航廈，要去台北車站 | A13→A1 | ✓ 傳「第二航廈→台北車站」 | ✗ A12→A1 |
| E02 從高鐵桃園站到機場第一航廈，只搭普通車 | A18→A12 | ✓ | ✗ A12→A1 |
| E03 林口到新北產業園區最近的車 | A9→A3 | ✓ | ✗ A1→A2 |
| E04 我要去台北車站 | 追問起站 | ✓ | ✓（但說航廈是「A1 或 A2」） |
| E05 （接 E04）我在A3 | A3→A1 | ✗ 沒查班，又問一次時間 | ✓ |
| E06 機場捷運可以帶寵物嗎？ | 不呼叫工具 | ✓（體型限制等細節是猜的） | ✓（但答案是亂編的） |
| **工具結果正確** | | **5/6** | **3/6** |

**原因**：系統提示要求「把站名交給工具辨識，不猜造站碼」，但訓練集 22 筆工具呼叫中有 11 筆自己把站名轉成站碼，5 筆照抄站碼，6 筆照抄站名。模型學到「要填站碼」，可是每站只出現 1～2 次，記不住對應關係，結果就填最常見的 A1、A12、A13。第一輪的評分也用參數完全比對，傳「第二航廈」會被判錯，等於鼓勵了錯的寫法。

## 第二輪改了什麼

- **工具參數一律照抄旅客原話**（18 筆改寫：訓練 11、驗證 7）。規則與檢查方式見 `data/training/README.md`；`python -m scripts.validate_training` 會擋下非原話或解析錯站的參數。
- **評分看工具查到的結果**：筆記本報告「工具判斷正確」「工具結果正確」「完全一致」三個數字。模型填「A13」、標準答案是「第二航廈」時，仍算工具結果正確。
- **學習率 1e-4 → 5e-5**，其他超參數不變。
- **成果存到 Drive 的 `tymetro_qwen35/round2/`**，不覆蓋第一輪；模型以 `tymetro-qwen35-r2` 匯入。
- **修正筆記本第 2 格（安裝）的語法錯誤**：第一輪後加入的提示訊息中混入換行，整格會在安裝前就報 SyntaxError。

## 第二輪結果（2026-12-05）：改為預設模型

第二輪 GGUF（Q4_K_M，5,831,992,544 bytes，與第一輪大小相同但內容不同）以 `tymetro-qwen35-r2` 匯入。三個模型跑同一組對照題（查詢時間 2026-09-21 10:00），結果檔為 `outputs/eval/engine_comparison_20261205-224711.json`：

| 題目 | 預期 | `qwen3.5:9b` | `tymetro-qwen35`（第一輪） | `tymetro-qwen35-r2`（第二輪） |
| --- | --- | --- | --- | --- |
| E01 我在第二航廈，要去台北車站 | A13→A1 | ✓ | ✗ A12→A1 | ✓ 傳「第二航廈→台北車站」 |
| E02 從高鐵桃園站到機場第一航廈，只搭普通車 | A18→A12 | ✓ | ✗ | ✓ 傳「高鐵桃園站→機場第一航廈」 |
| E03 林口到新北產業園區最近的車 | A9→A3 | ✓ | ✗ | ✓ 傳「林口→新北產業園區」 |
| E04 我要去台北車站 | 追問起站 | ✓ | ✓ | ✓ |
| E05 （接 E04）我在A3 | A3→A1 | ✗ 沒查班 | ✓ | ✓ 傳「A3→台北車站」 |
| E06 機場捷運可以帶寵物嗎？ | 不呼叫工具 | ✓ | ✓ | ✓ |
| **工具結果正確** | | **5/6** | **3/6** | **6/6** |

依規則（工具結果正確數不低於原模型，且至少一題勝過它），第二輪 6/6、原模型 5/6，並在 E05 勝出，因此 `--engine ollama` 的預設改為 `tymetro-qwen35-r2`。

人工檢查回答原文：
- 第二輪的工具參數全部照抄旅客原話。E01–E03、E05 最終回答的發車時間與車種，和直接查工具的結果一致（例如 E05：10:11 尖峰增停直達車、10:17 普通車）。
- 寵物題回答「寵物應裝在寵物籠或寵物袋中」，方向和訓練資料第 019 題一致，沒有編造規定。但少了「頭、尾、四肢不能露出」「每位旅客限帶一件」，而「寵物袋」原稿沒有。原模型則編出「體長不超過 60 公分」等規定。
- E04 追問時要旅客提供「含時區的 ISO 8601 時間」，對旅客來說太技術；原模型問得比較自然。
- 原模型在 E05 把 A3 說成「板橋站」，這是錯的（A3 是新北產業園區）。
- 只有 6 題，樣本很小；Colab 26 筆驗證樣本的分數見下方「尚未確認」。

## 與 4B 版本的差異（為什麼這樣做）

- **16-bit LoRA，不用 QLoRA**：[Unsloth Qwen3.5 微調文件](https://unsloth.ai/docs/models/qwen3.5/fine-tune)不建議以 4-bit 訓練 Qwen3.5。9B 約需 22 GB，選 L4（24 GB）；記憶體不足改 A100。
- **模型名稱**：Qwen3.5 沒有另外的 Instruct 版，`Qwen/Qwen3.5-9B` 就是對話版（`-Base` 才是底模）。筆記本用 Unsloth 鏡像 `unsloth/Qwen3.5-9B`。
- **工具呼叫格式改變**：Qwen3 是 `<tool_call>{JSON}</tool_call>`，Qwen3.5 是 XML（`<function=...><parameter=...>`）。訓練一律用模型自己的 chat template 轉換，不沿用 `config/qwen3_instruct_chat_template.jinja`。
- **每個助理回覆一筆樣本**：Qwen3.5 只在「最後一個使用者訊息之後」的回覆加空的 `<think></think>`，整段多輪對話一起遮罩會讓前面回合用推論時不會出現的格式訓練。因此每個回覆拆成一筆（只含它之前的對話），只對該回覆算 loss，格式與 `enable_thinking=False` 推論完全一致。
- **關閉思考模式**：訓練資料沒有推理過程，Ollama 端也以 `think: false` 呼叫。

本機已用真實 Qwen3.5 tokenizer 驗證第二輪資料：120 筆樣本全部通過前綴與遮罩檢查（最長 1,069 tokens）；評分器對 120 筆標準答案三項皆 120/120，去掉換行的版本也是。

## 步驟

### 1. 把專案推上 GitHub
筆記本會 `git clone` 公開儲存庫取得資料與 `scripts/prepare_qwen35.py`，所以這些檔案要先 commit 並 push。

筆記本第 3 格的 `BRANCH` 決定 clone 哪個分支，預設 `main`。第二輪曾先放在 `qwen35-round2` 分支驗證，對照通過後才合併到 main。之後要在分支上試新一輪時，改 `scripts/build_qwen35_notebook.py` 的 `BRANCH` 並重新產生筆記本；**合併前要改回 `'main'` 再重新產生一次**，否則 main 上的筆記本仍會去抓分支。

### 2. 在 Colab 執行筆記本
1. 用 Colab 開啟筆記本：<https://colab.research.google.com/github/lee851104/tymetro_bot/blob/main/notebooks/train_qwen35_colab.ipynb>（也可以從 GitHub 下載後上傳）。
2. 執行階段類型選 **L4 GPU**。
3. 逐格執行。第 2 格安裝完要選「執行階段 → 重新啟動工作階段」，之後跳過第 2 格，從第 1、3、4 格繼續。成果在 Drive 的 `MyDrive/tymetro_qwen35/round2/`：

| 路徑 | 內容 |
| --- | --- |
| `adapter/` | LoRA adapter（保底，可重新合併） |
| `train_metrics.json` | 學習率、訓練前後驗證 loss、顯存尖峰、耗時 |
| `val_compare.json` | `summary`（三項分數）與原模型、微調後在 26 筆驗證樣本的逐筆輸出 |
| `gguf/*.gguf`、`gguf/Modelfile` | 給 Ollama 的模型與設定 |

### 3. 匯入本機 Ollama
把 Drive `tymetro_qwen35/round2/gguf/` 裡的 `.gguf` 和 `Modelfile` 下載到專案的 `outputs\qwen35_r2_gguf\`（`outputs/` 不進 Git）。兩個檔要在同一個資料夾；Drive 打包下載若在檔名加上 `-001`，請改回 Modelfile 裡 `FROM` 寫的檔名。然後：

```powershell
cd outputs\qwen35_r2_gguf
ollama create tymetro-qwen35-r2 -f Modelfile
ollama run tymetro-qwen35-r2 "你好，請自我介紹"
```

`ollama run` 直接對話時沒有站務提示和查班工具，會開思考模式、用一般口吻回答，這是正常的；實際效果要看下一步的對照。

### 4. 對照三個模型
回專案根目錄：

```powershell
.venv\Scripts\python.exe -m scripts.compare_ollama --models qwen3.5:9b tymetro-qwen35 tymetro-qwen35-r2
```

結果寫到 `outputs/eval/engine_comparison_<時間>.json`，畫面會印出各模型的「工具結果正確數」。**微調模型的工具結果正確數不低於 `qwen3.5:9b`、且至少一題判定勝過它，才改成預設模型**；否則維持 `qwen3.5:9b`。回答原文也在結果檔裡，請人工看一下有沒有亂答。第二輪已通過（見「第二輪結果」）；之後若有新的微調模型，要和 `qwen3.5:9b` 及目前預設一起比較，同樣依這條規則決定。不指定 `--models` 時，腳本預設比較 `qwen3.5:9b` 與目前預設模型。

### 5. 啟動網頁助理

```powershell
.venv\Scripts\python.exe -m scripts.serve_demo --engine ollama
```

開 <http://127.0.0.1:8765>。預設模型是 `tymetro-qwen35-r2`。這個模型的 GGUF 不在 Git 裡，別台電腦要先照第 3 步匯入；沒有的話，改用未微調模型：

```powershell
.venv\Scripts\python.exe -m scripts.serve_demo --engine ollama --ollama-model qwen3.5:9b
```

網頁的班表答案仍經 `timetable_guard` 依核對資料產生，模型原始輸出在「查詢依據」裡。

## 已確認與未確認

**已確認**
- Colab L4 可用 16-bit 載入並訓練 Qwen3.5-9B（第一輪完成）。
- 自製 Qwen3.5 GGUF（Q4_K_M）可以用 `ollama create` 匯入 Ollama，網頁可收到結構化工具呼叫（第一輪，Ollama 0.40.21）。
- Ollama 後端搭配 `qwen3.5:9b` 可完成「呼叫工具 → 取得班表 → 回答」整個流程。
- 第二輪的資料轉換、遮罩、評分程式（見上）。
- 第二輪模型在固定對照題組勝過 `qwen3.5:9b`（6/6 對 5/6），已設為預設。

**尚未確認**
- 第二輪的顯存尖峰、訓練前後驗證 loss 與 26 筆驗證樣本的三項分數：在 Drive `tymetro_qwen35/round2/train_metrics.json`、`val_compare.json`，尚未下載記錄。
- 第一輪的同一組數字：在 Drive `tymetro_qwen35/train_metrics.json`、`val_compare.json`，尚未下載記錄。

**已知限制（與模型無關）**
- `timetable_guard` 有些問法解析不出起訖站，例如「林口到新北產業園區最近的車」、「A9到A3最近的車」，以及先問目的地、下一句才補起站的情況。這時就算模型查對了，網頁也只會顯示追問，需要另外修正。
- 問題裡出現「機場捷運」時，例如「機場捷運可以帶寵物嗎？」，`timetable_guard` 會當成查班問題，顯示「請提供起站與目的站」，模型的回答不會出現在網頁上；改問「機捷可以帶寵物嗎？」則不會被擋。對照題組中 E03、E05（上一點）與 E06（這一點）在網頁上都只顯示追問，三個模型都一樣。

## 匯入 Ollama 失敗時的備案

1. **先確認 Ollama 是最新版**後重試 `ollama create`。
2. **用 llama.cpp 執行**：`llama-server -m <模型>.gguf --jinja -c 4096 --port 8080` 可提供 OpenAI 相容 API 並解析 Qwen3.5 工具呼叫；網頁後端目前只接 Ollama 原生 API，需另外加一個小轉接層。
3. **不經 GGUF**：Drive 上的 `adapter/` 可在有足夠顯存的機器用 transformers + PEFT 載入（RTX 4060 8 GB 跑 16-bit 9B 不夠）。
