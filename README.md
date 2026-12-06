**English** | [繁體中文](README.zh-TW.md)

# Taoyuan Airport MRT AI Assistant

**A LoRA fine-tuned assistant paired with deterministic timetable verification so travelers can check Airport MRT departures through simple conversation — without hallucinated schedules.**

**[▶ Try Live Demo on Hugging Face Spaces](https://huggingface.co/spaces/lee851104/tymetro-bot)**

![Dark-mode UI: interactive 22-station route map on the left, showing the 23:58 Commuter last train from A12 Terminal 1 to A18 THSR Taoyuan and Chinese chat history on the right](docs/assets/operation-screenshot.png)

---

## 1. Project Goals & Core Features

Checking a train schedule requires aligning origin, destination, train type (Commuter vs. Express), and weekday/holiday calendars. When travelers ask *"Next commuter train from Taipei Main Station to Terminal 2?"*, a pure LLM can easily misread station aliases, mix up train types, or confuse a train's terminus with the passenger's destination.

This system solves that with four core features:
- **Frictionless Input:** Interactive 22-station visual route map plus natural Chinese chat supporting vetted station aliases.
- **Grounded Schedule Data:** Departures are verified against curated, audited local timetables rather than memorized by the LLM.
- **First & Last Train Queries:** Handles full operating-day queries including post-midnight departures (e.g., *"Last train from A12 to A18"*).
- **Explicit Guardrails:** Asks clarifying questions when parameters are missing and flags departures within 3 minutes so travelers aren't encouraged to rush.

*Example:* Querying **2026-09-22 10:00 (Taiwan Time)** for `A1 Taipei Main Station → A13 Terminal 2` (Commuter) returns **10:08** and **10:23**, confirming direct arrival with no transfer.

> **Data Scope:** Covers regular weekday/holiday scheduled departures from **2026-09-21 to 2026-10-04**. Excludes special events, live delays, arrival times, fares, and transfer routing; out-of-range queries are explicitly disclosed.

---

## 2. User Experience

Designed after real station departure boards, the responsive UI supports **Warm Light / Midnight Dark** themes across desktop and mobile, color-coding Commuter (blue) and Express (purple) trains. Users can either click stations directly on the full route map or type natural-language questions and expand the verification trace to inspect the exact query parameters used.

---

## 3. Tech Stack & Rationale

| Technology | Role | Rationale |
|---|---|---|
| **Qwen3-4B-Instruct-2507** | Base model for Chinese dialogue & tool calling | Unsloth 4-bit quantized build runs locally, enabling direct pre/post fine-tuning comparison |
| **LoRA / QLoRA** | Parameter-efficient fine-tuning (`0.41%` trainable params) | Fits comfortably within 8 GB VRAM (RTX 4060) while keeping adapters modular (~33 MB) |
| **Unsloth, PyTorch, Transformers, TRL, PEFT** | Training, saving & reloading pipeline | Reproducible workflow with full config, version, and evaluation tracking |
| **Python + JSON / JSONL** | Timetables, dialogue datasets, deterministic engine & server | Human-auditable schedule data with exact rule verification and Git versioning |
| **Vanilla HTML / CSS / JS** | Interactive route map, query form & departure cards | Zero frontend build step for instant local launch |
| **Automated Tests** | Split integrity, tool schema, train-type filtering & UI consistency | Locks past bugs into regression checks |

---

## 4. System Architecture

```mermaid
flowchart TB
    subgraph TRAIN[Data Preparation & Fine-Tuning]
        A[Curate Q&A & Station Aliases] --> B[Group-Isolated Train / Val Split]
        B --> C[Local QLoRA Training on RTX 4060]
        C --> D[Save, Reload & Evaluate Adapter]
    end
    subgraph APP[Inference & Schedule Verification]
        E[Route Map Picker or Chinese Chat] --> F[Backend Receives Origin, Dest, Type & Time]
        F --> G[Qwen3-4B + Fine-Tuned LoRA Adapter]
        G --> H[Deterministic Rule & Timetable Verification]
        F --> H
        I[Audited Local Timetable] --> H
        H --> J[Render Departure Cards or Request Clarification]
    end
    D --> G
```

**Design Separation:** The LLM learns conversation flow and tool calling, while **all departure times, train types, and stopping rules are verified deterministically in code**. Updating timetables requires updating only JSON data — never retraining the LLM.

---

## 5. Training Results & Verification

### Reproducible Local QLoRA Training (Round 2 — `2026-09-22`)

| Metric | Result |
|---|---|
| Hardware | NVIDIA RTX 4060 (8 GB VRAM) |
| Train / Val Split | 70 / 17 dialogues (group-isolated by scenario to prevent leakage) |
| Training Setup | 1 epoch, 18 steps, LoRA rank 8 |
| Validation Loss | **2.7883 → 1.6856** *(lower prediction error on val set; not task accuracy)* |
| Training Time | ~**62 seconds** (including end-of-epoch validation) |
| Artifact | ~**33 MB** LoRA adapter, verified for clean reload in a separate process |

### Pre vs. Post Fine-Tuning Comparison (8 Fixed Dev Scenarios)

| Check | Base Model | Round 2 LoRA |
|---|---:|---:|
| Correct tool call (7 tool-required cases) | 1 / 7 | **4 / 7** |
| End-to-end response check passed (8 cases) | 0 / 8 | **2 / 8** |

**Transparent Evaluation Scope:** This dev benchmark tracks incremental progress and keeps a separate 20-case holdout test set strictly isolated. Because the 4B model still makes tool/interpretation errors on its own, the application enforces deterministic timetable verification for every schedule answer. See [reports/training_round2.md](reports/training_round2.md) for the per-case breakdown.

### Key Engineering Safeguards
- **Bug-to-Rule Conversion:** Fixed an early bug where `A1 → A13` wrongly reported no commuter trains by explicitly separating passenger destination from train terminus ([reports/commuter_query_fix.md](reports/commuter_query_fix.md)).
- **UI-to-Backend Echo Verification:** The backend echoes back the exact station codes, train type, and timestamp used; the frontend refuses to render cards if parameters mismatch ([reports/visual_station_picker.md](reports/visual_station_picker.md)).
- **Data Provenance:** SHA-256 hashes track dataset and weight versions; raw model outputs are logged separately from rule-verified results.

---

## 6. Quick Start

### Cloud Demo (Hugging Face Spaces)
Deployed with the Round 2 LoRA adapter on [Hugging Face Spaces (ZeroGPU)](https://huggingface.co/spaces/lee851104/tymetro-bot) — no local GPU required. *(Note: ZeroGPU runs BF16 base weights vs. local 4-bit, so phrasing may vary slightly; see [reports/huggingface_deployment.md](reports/huggingface_deployment.md).)*

### Local Timetable Demo (No GPU Required — Python 3.11)

```powershell
git clone https://github.com/lee851104/tymetro_bot.git
cd tymetro_bot
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m scripts.serve_demo --engine timetable --port 8765
```

Open <http://127.0.0.1:8765/> and test `A1 → A13` on **2026-09-22 10:00** (uses Python standard library only; does not load Qwen/LoRA).

### Local Qwen + LoRA Mode (NVIDIA GPU)

Requires an NVIDIA GPU with base weights cached in `models/huggingface/` and adapter in `outputs/airport_mrt_adapter/adapter/` (see [docs/development.md](docs/development.md) and [config/README.md](config/README.md)):

```powershell
.\.venv\Scripts\python.exe -m scripts.serve_demo --engine qwen --port 8765
```

---

## 7. Documentation Index

| Topic | Document |
|---|---|
| Intended use, evaluation & limitations | [MODEL_CARD.md](MODEL_CARD.md) |
| Round 2 training report & JSON metrics | [reports/training_round2.md](reports/training_round2.md) · [metrics.json](reports/training_round2_metrics.json) |
| Reproduction guide & Windows env setup | [docs/development.md](docs/development.md) · [config/README.md](config/README.md) |
| Timetable provenance & station aliases | [data/timetable/README.md](data/timetable/README.md) · [data/station_aliases.json](data/station_aliases.json) |
| Bug fixes, UI checks & HF deployment logs | [commuter_query_fix.md](reports/commuter_query_fix.md) · [first_last_query.md](reports/first_last_query.md) · [huggingface_deployment.md](reports/huggingface_deployment.md) |

---

## 8. Scope & Licensing

Intended for portfolio demonstration, technical review, and local experimentation. Always consult official Taoyuan Metro announcements for actual travel.

**No open-source license is granted for original source code.** Public visibility does not authorize reuse or redistribution; please contact the copyright holder for licensing inquiries. Base models, third-party libraries, and official schedules remain subject to their respective licenses. This is an independent project not endorsed by Taoyuan Metro Corporation.
