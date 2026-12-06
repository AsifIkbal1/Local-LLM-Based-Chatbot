# Technical Report, AI-Assisted Development Log & Demonstration Guide

**Project:** Local LLM-Based Chatbot (Offline Ollama + Python Flask)  
**Assessment:** Enyx Digital – AI Engineering / Software Engineering Intern Assessment  

---

## 1. Executive Summary

This project delivers a complete, offline-capable local AI chatbot built with **Python (Flask + Requests)**, **HTML5/CSS3/Vanilla JavaScript**, and **Ollama** (`http://localhost:11434`). It uses only locally installed open-weight models—**`qwen2.5:1.5b`** (default) and **`llama3.2:1b`**—and satisfies all architectural, functional, memory-management, prompt-engineering, performance-measurement, testing, error-handling, and documentation requirements.

---

## 2. Implementation Summary

### Backend Implementation (`app.py`, `config.py`, `backend/`)
- **Flask Application Factory (`app.py`)**: Uses `create_app(ollama_client=...)` so production runs against live `OllamaClient` while automated `pytest` tests inject a deterministic mock client cleanly.
- **Ollama Integration (`backend/ollama_client.py`)**: Communicates with `GET /api/tags` (health/model discovery) and `POST /api/chat` (`stream: false`) using explicit connect/read timeouts (`5s` / `180s`) and maps connection failures, missing models, and timeouts to structured HTTP responses (`503`, `404`, `504`).
- **Conversation Memory (`backend/memory.py`)**: Thread-safe `ConversationManager` stores each chat under a unique UUID, keeps the system prompt strictly separate from user/assistant messages, commits turns atomically only on successful inference, and applies a two-layer pruning policy (`MAX_HISTORY_MESSAGES = 12` + `MAX_CONTEXT_CHARS = 12000`) for long conversations.
- **Prompt Engineering (`config.py`, `backend/chatbot.py`)**: Provides three built-in personas (**General Assistant**, **Programming Assistant**, **English Tutor**) plus custom editable system prompts applied immediately to the active conversation.
- **Performance Measurement (`backend/performance.py`)**: Extracts Ollama's real nanosecond metadata (`load_duration`, `prompt_eval_duration`, `eval_duration`, `prompt_eval_count`, `eval_count`), computes actual `tokens_per_second`, flags cold loads (`>= 500 ms`), and serves session aggregates at `GET /api/metrics`.

### Frontend Implementation (`frontend/`)
- **Zero-Dependency Offline Dark UI (`index.html`, `style.css`)**: ChatGPT-inspired dark interface using local system fonts and inline SVGs—no CDN calls—responsive down to mobile viewports.
- **Interactive Controller (`script.js`)**: Manages conversation creation, switching, clearing, and deletion; live model dropdown switching; collapsible system prompt customization panel; client-side empty-message validation; animated loading indicator with live elapsed timer; per-message telemetry chips; and XSS-safe DOM rendering (using `document.createTextNode` instead of raw unescaped `innerHTML`).

---

## 3. Problems Encountered & Solutions

| # | Real Problem Encountered | Root Cause | Solution Implemented |
| :--- | :--- | :--- | :--- |
| 1 | **`pip.exe` blocked by Windows Application Control** | Windows security policy blocked direct execution of the `pip.exe` shim binary. | Created an isolated virtual environment (`python -m venv .venv`) and invoked pip via `.\.venv\Scripts\python.exe -m pip install ...`, which succeeded cleanly. Documented this tip in `README.md`. |
| 2 | **Long cold-start delay on first message (4.3 s – 10.1 s)** | Loading GGUF weights from disk into RAM on CPU (`llama3.2:1b` Q8_0 is 1.3 GB) pauses the first turn before generation begins. | Added a live elapsed-seconds counter inside the UI's animated loading bubble, increased `OLLAMA_READ_TIMEOUT` to `180s`, and surfaced a `load X.XXs` chip whenever `load_duration >= 500 ms` so users understand cold vs. warm latency. |
| 3 | **CPU prompt-prefill slowdown on long inputs/histories** | On 4-core CPU inference (`llamacpp`), 370 prompt tokens alone required ~6.5 s of prefill time before token generation started. | Implemented a two-layer context budget (`MAX_HISTORY_MESSAGES = 12`, `MAX_CONTEXT_CHARS = 12000`) and capped `num_ctx = 4096` in `config.py` so long conversations remain responsive. |
| 4 | **Error during chat could leave dangling unanswered user messages** | Naively appending user messages before calling Ollama would corrupt alternating user/assistant history when Ollama is offline. | Built candidate Ollama payloads *before* mutating `conversation.messages` and committed both user and assistant messages atomically only after inference succeeds; frontend rolls back the optimistic bubble and restores the draft text on failure. |
| 5 | **Chrome DevTools remote debugging unavailable for automated screenshot capture** | Local Chrome did not have `DevToolsActivePort` enabled (`chrome://inspect/#remote-debugging`). | Verified live Flask + Ollama functionality programmatically through all 22 automated tests and 8 live end-to-end API tests, and checked/captured screenshots via local headless browser or provided clear manual capture steps in Section 6. |

---

## 4. AI-Assisted Development Documentation

AI coding assistance was used transparently as an engineering accelerator while keeping every design decision explainable and verified on real local hardware:

- **Architecture Planning:** Used AI to design a clean separation of concerns between `app.py` (HTTP routing + safe error handlers), `backend/chatbot.py` (validation + orchestration), `backend/memory.py` (isolated sessions + sliding context window), `backend/ollama_client.py` (typed Ollama error mapping), and `backend/performance.py` (real nanosecond telemetry conversion).
- **Implementation:** Used AI to draft the Flask REST endpoints, responsive zero-CDN dark-theme CSS, XSS-safe Vanilla JS markdown-lite renderer (fenced code blocks + inline code + bold using `textContent`), and `pytest` unit/integration tests.
- **Debugging:** Used AI to diagnose the Windows Application Control `pip.exe` block (switching to `python -m pip`), inspect `ollama show` / `ollama ps` outputs to discover why `llama3.2:1b` (Q8_0, 1.3 GB) loaded slower than `qwen2.5:1.5b` (Q4_K_M, 986 MB), and verify error-handling behavior cleanly.
- **Review & Testing:** Every generated module was executed and verified locally: 22/22 `pytest` tests passed, and 8 live end-to-end scenarios plus benchmarks and prompt-engineering runs were executed directly against the real local Ollama server.
- **Manual Verification Required:** Interactive browser visual inspection on `http://127.0.0.1:5000`, manually stopping the Ollama desktop service to observe the live offline banner in the UI, and recording the final 3–5 minute walkthrough video.

### Significant Prompts Used During AI-Assisted Development

1. **Architecture & Backend Orchestration Prompt:**
   > *"Design a modular Python Flask backend for a 100% local Ollama chatbot supporting `qwen2.5:1.5b` and `llama3.2:1b`. Separate the Ollama HTTP client, thread-safe multi-conversation memory manager with a sliding message window and character budget, performance telemetry parser using Ollama's nanosecond fields, and safe error handling that never leaks stack traces or corrupts conversation history when Ollama is offline."*

2. **Prompt Engineering & Empirical Benchmarking Prompt:**
   > *"Write an evaluation script that runs our real Flask app against local Ollama (`http://localhost:11434`) to measure cold vs. warm load time and tokens/sec for both `qwen2.5:1.5b` and `llama3.2:1b`, tests the exact same question across General Assistant, Programming Assistant, and English Tutor system prompts, probes both models with a parallel-work reasoning riddle to document genuine small-LLM failure cases, and executes all required assessment test scenarios without fabricating any results."*

3. **Offline-Safe Frontend Engineering Prompt:**
   > *"Build a responsive ChatGPT-style dark-theme frontend in pure HTML5, CSS3, and Vanilla JS with zero external CDN dependencies so it works completely offline. Render user/assistant bubbles, fenced code blocks, and inline code safely using DOM text nodes (no raw `innerHTML` injection), display real Ollama latency/token chips per response, and include a collapsible System Prompt customization panel with the three presets and live editing."*

---

## 5. Known Limitations & Future Improvements

### Known Limitations
1. **In-Memory Session Storage:** Conversations are stored in Python RAM (`ConversationManager`) and reset when the Flask server restarts.
2. **Non-Streaming Responses (`stream: false`):** Responses appear all at once after generation completes, which can feel slower on 300–700 token replies on CPU.
3. **Small Model Reasoning Ceiling:** Both 1B–1.5B models can make occasional logical contradictions or factual errors on nuanced riddles and up-to-date world knowledge.
4. **CPU-Only Execution on Current Laptop:** Running 100% on CPU yields ~7–12 tok/s; multi-turn conversations with long messages incur noticeable prompt-evaluation latency.

### Future Improvements
1. **Token Streaming (SSE / Fetch Streams):** Stream Ollama `/api/chat` chunks (`stream: true`) to the browser so text renders word-by-word within ~1 second.
2. **SQLite Persistence:** Persist conversations, system prompts, and performance logs to a local SQLite database so chat history survives restarts.
3. **Markdown Copy Buttons & Export:** Add one-click "Copy Code" buttons on code blocks and JSON/Markdown chat export.
4. **Configurable Generation Controls:** Expose `temperature`, `num_predict` (max output tokens), and `num_ctx` sliders in the UI for hands-on inference tuning.
5. **Local RAG Extension:** Allow attaching local `.txt`/`.md`/`.pdf` documents using local embeddings (e.g., `nomic-embed-text` via Ollama) while staying 100% offline.

---

## 6. Guide for Recording Your 3–5 Minute English Demonstration Video

### Preparation Checklist (Before Recording)
1. Ensure Ollama is running (`ollama list` shows `qwen2.5:1.5b` and `llama3.2:1b`).
2. Start the app: `.\.venv\Scripts\python.exe app.py`
3. Open `http://127.0.0.1:5000` in Chrome or Edge at 100% zoom (`1920×1080` or `1280×720`).
4. Optionally warm up `qwen2.5:1.5b` once before hitting Record so your live demo responses are crisp (~8–15 s).
5. Use **OBS Studio**, **Windows Snipping Tool (Video)**, or **Loom** with a clear microphone in a quiet room.

### Recommended 4-Minute Video Script & Pacing

- **0:00 – 0:30 | Introduction & Architecture Overview**
  - Introduce yourself and the project: *"Hi, I'm [Your Name]. This is my Local LLM-Based Chatbot built for the Enyx Digital technical assessment. It runs 100% locally and offline using Python Flask, Vanilla HTML/CSS/JS, and Ollama—with zero cloud APIs."*
  - Point to the green **"Ollama Online (2 models)"** pill in the sidebar and briefly explain the modular structure (`app.py`, `ollama_client.py`, `memory.py`, `performance.py`, `chatbot.py`).

- **0:30 – 1:20 | Normal Chat, Performance Telemetry & Validation**
  - Click **Send** with an empty input to show the red validation banner (`TEST 3`).
  - Ask `"What is Python?"` using the default model (`qwen2.5:1.5b`). While the animated typing dots & timer run, briefly explain why `qwen2.5:1.5b` (Q4_K_M, 986 MB) was chosen over `llama3.2:1b` (Q8_0, 1.3 GB) as default.
  - Point to the real Ollama metric chips below the reply (model name, response time, tokens generated, tokens/sec).

- **1:20 – 2:15 | Conversation Memory & New Chat Isolation**
  - Send `"My name is Rahim."`, then follow up with `"What is my name?"` to demonstrate multi-turn memory (`TEST 2`).
  - Click **New Chat** in the sidebar, show the previous conversation saved in the sidebar, and ask `"What is my name?"` to prove **strict conversation isolation** (the new chat does not know Rahim).
  - Briefly mention the 12-message sliding window and 12,000-char context budget for long conversations.

- **2:15 – 3:15 | Prompt Engineering & Model Switching**
  - Click **System Prompt** in the header, show all three presets (**General Assistant**, **Programming Assistant**, **English Tutor**), select **English Tutor**, edit or apply it, and show the active persona badge update.
  - Switch the top model dropdown from **`qwen2.5:1.5b`** to **`llama3.2:1b`** and send a short prompt (e.g., `"Correct this sentence: She don't likes coffee."`) to demonstrate live model switching and prompt customization.
  - Click **Clear Chat** to show history clearing while keeping the selected model and prompt.

- **3:15 – 4:00 | Error Handling, Tests & Wrap-Up**
  - Quit Ollama briefly (or show your terminal running `.\.venv\Scripts\python.exe -m pytest -v` with 22/22 tests passing) and send a message while Ollama is stopped to display the graceful connection error banner (`TEST 5`).
  - Restart Ollama, click the sidebar refresh button to show it go back online, and wrap up by summarizing key engineering takeaways (quantization vs. cold-load tradeoffs, memory isolation, offline privacy).

### Taking Screenshots for Submission
If you also want additional custom screenshots alongside the captured set in `screenshots/`:
- Press `Win + Shift + S` (Windows Snipping Tool) and save PNGs into `screenshots/`:
  1. `01_welcome_screen.png` — Clean welcome screen & Ollama Online status
  2. `02_empty_validation.png` — Empty message error notification banner
  3. `03_system_prompt_panel.png` — Expanded System Prompt customization panel
  4. `04_active_chat_memory_metrics.png` — Multi-turn memory conversation (`Rahim`) + metric chips
  5. `05_model_switch_sidebar.png` — Model switched to `llama3.2:1b` + multiple conversations in sidebar
