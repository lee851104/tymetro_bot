"""Build notebooks/train_qwen35_colab.ipynb (run from the repo root)."""
import json
import sys
from pathlib import Path

cells = []


def md(text):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(True)})


def code(text):
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                  "source": text.strip("\n").splitlines(True)})


md(r"""
# 機場捷運AI智慧助手｜Qwen3.5-9B LoRA 訓練（Colab）

用專案的 87 筆站務對話微調 **Qwen3.5-9B**，匯出 GGUF 帶回本機 Ollama，接到網頁助理。

**開始前**
1. 上方選單「執行階段 → 變更執行階段類型」選 **L4 GPU**（24 GB）。L4 若顯示記憶體不足，改選 **A100**。
2. 專案要先 push 到 GitHub（筆記本會 `git clone` 取得資料與轉換程式）。第二輪從 `qwen35-round2` 分支取得，見第 3 格的 `BRANCH`。
3. 從上往下逐格執行。所有成果都存到 Google Drive 的 `tymetro_qwen35/round2/`，斷線不會遺失。

**第二輪改了什麼**：第一輪的訓練資料有一半把站名自己轉成站碼，模型學到亂填站碼（例如第二航廈填成 A12），比原模型還差。第二輪資料一律照抄旅客說的站名，交給查班工具辨識；評分改成比對工具查到的結果；學習率從 1e-4 降到 5e-5。

**為什麼不用 4-bit QLoRA？** Unsloth 官方文件說明 Qwen3.5 不建議用 4-bit 訓練（量化誤差偏大），因此用 16-bit LoRA；9B 約需 22 GB 顯存。
""")

md("## 1. 檢查 GPU、掛載 Google Drive")
code(r"""
!nvidia-smi --query-gpu=name,memory.total --format=csv
from google.colab import drive
drive.mount('/content/drive')

import os
RUN_NAME = 'round2'   # 每輪獨立資料夾；第一輪成果在上層 tymetro_qwen35/，不會被覆蓋
OUT = f'/content/drive/MyDrive/tymetro_qwen35/{RUN_NAME}'   # 成果都放這裡
os.makedirs(OUT, exist_ok=True)
print('輸出資料夾：', OUT)
""")

md(r"""
## 2. 安裝 Unsloth
每次新的執行階段都要跑這格（約 2–4 分鐘）。Qwen3.5 需要 transformers v5，舊版會載入失敗。

> **跑完這格後，一定要選「執行階段 → 重新啟動工作階段」**（不是刪除執行階段），因為 numpy 等套件被升級，舊版仍在記憶體中。重新啟動後**跳過這格**，從第 1 格、第 3 格、第 4 格依序往下執行。
""")
code(r"""
!pip install -q --upgrade uv
!uv pip install -q --system --upgrade unsloth unsloth_zoo
!uv pip install -q --system "transformers>=5.2.0"
import importlib.metadata as md
for p in ('unsloth', 'unsloth_zoo', 'transformers', 'trl', 'peft', 'torch', 'bitsandbytes'):  # bitsandbytes 供 adamw_8bit 使用
    try: print(f'{p:14s}', md.version(p))
    except md.PackageNotFoundError: print(f'{p:14s} 未安裝')
print()
print('✅ 安裝完成。請選「執行階段 → 重新啟動工作階段」，之後跳過這格，從第 1、3、4 格繼續。')
""")

md("## 3. 取得專案資料")
code(r"""
REPO = 'https://github.com/lee851104/tymetro_bot.git'
BRANCH = 'qwen35-round2'   # 第二輪在分支上驗證；合併到 main 時改回 'main'
!rm -rf /content/tymetro_bot && git clone -q --depth 1 -b {BRANCH} {REPO} /content/tymetro_bot
%cd /content/tymetro_bot
!wc -l data/training/train.jsonl data/training/val.jsonl
!git log -1 --format='分支 {BRANCH}  commit %h  %s'
""")

md(r"""
## 4. 載入 Qwen3.5-9B（16-bit）
第一次會從 Hugging Face 下載約 18 GB，Colab 內部下載通常幾分鐘。
""")
code(r"""
from unsloth import FastLanguageModel
import torch

MODEL_ID = 'unsloth/Qwen3.5-9B'
MAX_LENGTH = 2048

model, tokenizer = FastLanguageModel.from_pretrained(
    model_name=MODEL_ID,
    max_seq_length=MAX_LENGTH,
    load_in_4bit=False,      # Qwen3.5 不建議 QLoRA
    load_in_16bit=True,
    full_finetuning=False,
)
# Qwen3.5 是圖文模型，可能回傳 processor；文字處理用裡面的 tokenizer。
tok = getattr(tokenizer, 'tokenizer', tokenizer)
print('載入完成，GPU 已用', round(torch.cuda.memory_allocated() / 1024**3, 2), 'GB')
""")

md(r"""
## 5. 轉換訓練資料
每個助理回覆拆成一筆樣本，只對該回覆計算 loss，格式與推論時完全相同（關閉思考模式）。工具呼叫會轉成 Qwen3.5 的 XML 格式。任何樣本格式不符都會直接報錯。
""")
code(r"""
import json
from datasets import Dataset
from scripts.prepare_qwen35 import build

data, report = build(tok, max_length=MAX_LENGTH)
print(json.dumps(report, ensure_ascii=False, indent=2))
train_samples, train_encoded = data['train']
val_samples, val_encoded = data['val']
train_ds = Dataset.from_list(train_encoded)
val_ds = Dataset.from_list(val_encoded)

# 抽一筆工具呼叫樣本，確認模型要學的部分
i = next(i for i, s in enumerate(train_samples) if s['messages'][-1].get('tool_calls'))
print('\n=== 要學的輸出（', train_samples[i]['id'], '）===')
print(tok.decode([t for t in train_encoded[i]['labels'] if t != -100]))
""")

md(r"""
## 6. 原模型基準（套 LoRA 之前）
先在**還沒加 LoRA** 的模型上評估驗證集 26 筆，作為對照基準；之後微調完用同一套函式再評一次。這樣不依賴 `disable_adapter()`，對照一定是真正的原模型。約 3–6 分鐘。

三個數字：
- **工具判斷正確**：該不該呼叫工具有沒有判斷對。
- **工具結果正確**：模型的參數和標準答案交給查班工具後，查到的結果相同（例如「第二航廈」和「A13」算相同；填錯站碼不算）。主要看這個。
- **完全一致**：參數字面完全相同，只作參考。
""")
code(r"""
import re
from src.model_inference import calls_equivalent   # 兩組參數各自查班，結果相同才算對

def parse_xml_call(text):
    m = re.search(r'<tool_call>\s*<function=([^>\n]+)>(.*?)</function>\s*</tool_call>', text, re.S)
    if not m:
        return None
    params = dict(re.findall(r'<parameter=([^>\n]+)>\s*(.*?)\s*</parameter>', m.group(2), re.S))
    return {'name': m.group(1).strip(), 'arguments': {k.strip(): v.strip() for k, v in params.items()}}

def expected_call(sample):
    calls = sample['messages'][-1].get('tool_calls')
    if not calls:
        return None
    f = calls[0]['function']
    return {'name': f['name'], 'arguments': {k: str(v) for k, v in f['arguments'].items()}}

def generate(sample):
    inputs = tok.apply_chat_template(sample['messages'][:-1], tools=sample['tools'], tokenize=True,
                                     add_generation_prompt=True, enable_thinking=False,
                                     return_tensors='pt', return_dict=True).to('cuda')
    with torch.inference_mode():
        out = model.generate(**inputs, max_new_tokens=200, do_sample=False, pad_token_id=tok.pad_token_id)
    return tok.decode(out[0][inputs['input_ids'].shape[1]:], skip_special_tokens=True).strip()

def judge(got, want):
    if want is None:
        ok = got is None
        return {'decision_ok': ok, 'outcome_ok': ok, 'exact_ok': ok}
    return {'decision_ok': got is not None, 'outcome_ok': calls_equivalent(got, want),
            'exact_ok': got == want}

def summarize(rows):
    return {key: sum(r[key] for r in rows) for key in ('decision_ok', 'outcome_ok', 'exact_ok')}

def score(tag):
    rows = []
    for s in val_samples:
        text = generate(s)
        got, want = parse_xml_call(text), expected_call(s)
        rows.append({'id': s['id'], 'expected': want, 'got': got, **judge(got, want), 'text': text})
    n, total = summarize(rows), len(val_samples)
    print(f"{tag}：工具判斷正確 {n['decision_ok']}/{total}，工具結果正確 {n['outcome_ok']}/{total}，"
          f"完全一致 {n['exact_ok']}/{total}")
    return rows

FastLanguageModel.for_inference(model)
base_rows = score('原模型')
FastLanguageModel.for_training(model)
""")

md("## 7. 加上 LoRA")
code(r"""
model = FastLanguageModel.get_peft_model(
    model,
    r=16,
    lora_alpha=16,
    target_modules=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj'],
    lora_dropout=0,
    bias='none',
    use_gradient_checkpointing='unsloth',
    random_state=42,
)
model.print_trainable_parameters()
""")

md(r"""
## 8. 訓練
預設 2 個 epoch，每個 epoch 結束會驗證並把 checkpoint 存到 Drive（每次執行一個獨立資料夾，不會混到舊檔），最後保留驗證 loss 最低的那份。L4 上約 10–20 分鐘（含第一次編譯 kernel）。
""")
code(r"""
from datetime import datetime
from transformers import Trainer, TrainingArguments, DataCollatorForSeq2Seq

EPOCHS = 2
LEARNING_RATE = 5e-5   # 第一輪 1e-4；調低以減少一般問答被改成固定口吻
RUN_DIR = f"{OUT}/checkpoints/{datetime.now().strftime('%Y%m%d-%H%M%S')}"
BF16 = torch.cuda.is_bf16_supported()   # L4／A100 支援；T4 自動改用 fp16
args = TrainingArguments(
    output_dir=RUN_DIR,
    num_train_epochs=EPOCHS,
    per_device_train_batch_size=1,
    per_device_eval_batch_size=1,
    gradient_accumulation_steps=4,
    learning_rate=LEARNING_RATE,
    warmup_steps=3,
    lr_scheduler_type='linear',
    optim='adamw_8bit',
    bf16=BF16,
    fp16=not BF16,
    logging_steps=2,
    eval_strategy='epoch',
    save_strategy='epoch',
    save_total_limit=2,
    load_best_model_at_end=True,
    metric_for_best_model='eval_loss',
    seed=42,
    report_to='none',
    remove_unused_columns=False,
)
trainer = Trainer(
    model=model, args=args, train_dataset=train_ds, eval_dataset=val_ds,
    data_collator=DataCollatorForSeq2Seq(tok, padding=True, label_pad_token_id=-100),
)
before = trainer.evaluate()
print('訓練前驗證 loss：', round(before['eval_loss'], 4))
torch.cuda.reset_peak_memory_stats()
result = trainer.train()
after = trainer.evaluate()
print('訓練後驗證 loss：', round(after['eval_loss'], 4))
print('顯存尖峰：', round(torch.cuda.max_memory_reserved() / 1024**3, 2), 'GB')
""")

md("## 9. 存 LoRA adapter 到 Drive（約幾十 MB，先保底）")
code(r"""
ADAPTER = f'{OUT}/adapter'
model.save_pretrained(ADAPTER)
tokenizer.save_pretrained(ADAPTER)
metrics = {'run_name': RUN_NAME, 'model_id': MODEL_ID, 'epochs': EPOCHS, 'lora_rank': 16,
           'learning_rate': LEARNING_RATE,
           'eval_loss_before': before['eval_loss'], 'eval_loss_after': after['eval_loss'],
           'peak_reserved_gb': torch.cuda.max_memory_reserved() / 1024**3,
           'train_runtime_s': result.metrics['train_runtime'], 'data_report': report,
           'gpu': torch.cuda.get_device_name(0), 'checkpoints': RUN_DIR}
with open(f'{OUT}/train_metrics.json', 'w', encoding='utf-8') as fh:
    json.dump(metrics, fh, ensure_ascii=False, indent=2)
print(json.dumps(metrics, ensure_ascii=False, indent=2))
""")

md(r"""
## 10. 微調後評估與對照
用第 6 步同一套函式評估微調後的模型，並與原模型基準逐筆並列存到 Drive。
""")
code(r"""
FastLanguageModel.for_inference(model)
tuned_rows = score('微調後')
summary = {'total': len(val_samples), 'base': summarize(base_rows), 'tuned': summarize(tuned_rows)}
for key, label in (('decision_ok', '工具判斷正確'), ('outcome_ok', '工具結果正確'), ('exact_ok', '完全一致')):
    print(f"{label}：原模型 {summary['base'][key]} → 微調後 {summary['tuned'][key]}（共 {summary['total']} 筆）")
with open(f'{OUT}/val_compare.json', 'w', encoding='utf-8') as fh:
    json.dump({'summary': summary, 'base': base_rows, 'tuned': tuned_rows}, fh, ensure_ascii=False, indent=2)
for b, t in list(zip(base_rows, tuned_rows))[:3]:
    print(f"\n--- {t['id']} ---\n原模型：{b['text'][:200]}\n微調後：{t['text'][:200]}")
""")

md(r"""
## 11. 匯出 GGUF（Q4_K_M）到 Drive
先合併 LoRA 再量化，約 15–25 分鐘，產出約 5–6 GB。先存在 Colab 本機磁碟再複製到 Drive，比直接寫 Drive 快。

> 若 Colab 在這之前斷線：重跑第 1–4 格，但第 4 格的 `model_name=MODEL_ID` 改成 `model_name=f'{OUT}/adapter'`（直接載入訓練好的模型），然後**跳過第 5–10 格**，直接從這格繼續。
""")
code(r"""
import gc, glob, shutil
gc.collect(); torch.cuda.empty_cache()   # 釋放評估時的快取，再合併量化
model.save_pretrained_gguf('/content/gguf', tokenizer, quantization_method='q4_k_m')

# 只取 Q4_K_M 主模型：排除未量化中間檔（約 18 GB）與視覺模組 mmproj。
# 產出位置依 Unsloth 版本可能在 /content/gguf* 或目前工作目錄，兩處都找。
found = set()
for pattern in ('/content/gguf*/**/*.gguf', '/content/*.gguf', f'{os.getcwd()}/**/*.gguf'):
    found.update(glob.glob(pattern, recursive=True))
print('找到的 GGUF：', sorted(found))
gguf_files = [f for f in sorted(found) if 'q4_k_m' in os.path.basename(f).lower()
              and 'mmproj' not in os.path.basename(f).lower() and os.path.getsize(f) > 0]
if len(gguf_files) != 1:
    raise RuntimeError(f'預期剛好一個非空的 Q4_K_M 檔，實際找到：{gguf_files}')
os.makedirs(f'{OUT}/gguf', exist_ok=True)
src = gguf_files[0]
dst = f'{OUT}/gguf/{os.path.basename(src)}'
shutil.copy(src, dst)
if os.path.getsize(dst) != os.path.getsize(src):
    raise RuntimeError('複製到 Drive 的檔案大小不符，請重跑這格')
print('已複製', os.path.basename(dst), round(os.path.getsize(dst) / 1024**3, 2), 'GB')
""")

md(r"""
## 12. 寫 Ollama 的 Modelfile
`RENDERER` / `PARSER qwen3.5` 讓 Ollama 用 Qwen3.5 的格式處理工具呼叫，跟本機 `ollama show qwen3.5:9b --modelfile` 的設定一致。
""")
code(r"""
gguf = os.path.basename(gguf_files[0])
modelfile = f'''FROM ./{gguf}
RENDERER qwen3.5
PARSER qwen3.5
PARAMETER temperature 0
PARAMETER num_ctx 4096
'''
with open(f'{OUT}/gguf/Modelfile', 'w', encoding='utf-8') as fh:
    fh.write(modelfile)
print(modelfile)
print('Drive 內容：', os.listdir(f'{OUT}/gguf'))
""")

md(r"""
## 13. 下一步（回到本機）
1. 從 Google Drive 下載 `tymetro_qwen35/round2/gguf/` 裡的 `.gguf` 與 `Modelfile`，放在專案的 `outputs/qwen35_r2_gguf/`（兩個檔要在同一個資料夾；Drive 打包下載若在檔名加上 `-001`，請改回 Modelfile 裡寫的檔名）。
2. 在該資料夾開 PowerShell：`ollama create tymetro-qwen35-r2 -f Modelfile`（用新名稱，保留第一輪模型方便對照）
3. 回專案根目錄跑三個模型的對照：`python -m scripts.compare_ollama --models qwen3.5:9b tymetro-qwen35 tymetro-qwen35-r2`
4. 也把 `round2/train_metrics.json`、`round2/val_compare.json` 下載到 `outputs/qwen35_r2/`。

詳細步驟與匯入失敗時的備案見 `docs/qwen35-colab.md`。
""")

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "L4", "provenance": []},
      "kernelspec": {"display_name": "Python 3", "name": "python3"},
      "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 0}
out = Path(sys.argv[1] if len(sys.argv) > 1 else "notebooks/train_qwen35_colab.ipynb")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("wrote", out, len(cells), "cells")
