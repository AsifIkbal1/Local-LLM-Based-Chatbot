# Local LLM-Based Chatbot (Ollama + Python Flask)

A complete, offline-capable local AI chatbot built for the **Enyx Digital Technical Assessment**. All inference runs strictly on your own machine through **Ollama** using locally installed open-weight models (`qwen2.5:1.5b` and `llama3.2:1b`)—with **zero cloud APIs**, zero paid keys, and full privacy.

---

## Key Features

- **100% Local & Offline Inference**: Powered exclusively by Ollama (`http://localhost:11434`). Works completely offline once models and Python packages are installed.
- **Dual Model Switching**: Switch seamlessly between **`qwen2.5:1.5b`** (default) and **`llama3.2:1b`** directly from the top bar.
- **ChatGPT-Inspired Dark UI**: Modern, responsive, zero-CDN interface with distinct user/AI message bubbles, code-block formatting, animated typing indicator with elapsed timer, and a collapsible conversation sidebar.
- **Multi-Conversation Memory & Isolation**:
  - Maintain multiple independent conversations during a session.
  - Starting a **New Chat** creates a completely isolated conversation with zero carryover from previous chats.
  - **Clear Chat** resets the active conversation's history while preserving its selected model and system prompt.
  - Two-layer context-management strategy (sliding window of 12 recent messages + 12,000-character budget) keeps long chats fast and within local context limits.
- **Prompt Engineering Studio**:
  - Three built-in personas: **General Assistant**, **Programming Assistant**, and **English Tutor**.
  - Edit any system prompt live and apply it immediately to the active conversation without polluting user message history.
- **Real-Time Performance Telemetry**: Displays actual per-response metrics returned by Ollama (latency, generated tokens, tokens/second, and cold-start model load time) plus session aggregates at `GET /api/metrics`.
- **Robust Error Handling & Validation**: Gracefully handles Ollama offline/connection failures, missing models, inference timeouts, empty messages, and long inputs without exposing internal server details.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python 3, Flask, Requests, Ollama Local REST API (`/api/chat`, `/api/tags`) |
| **Frontend** | HTML5, CSS3 (custom dark theme), Vanilla JavaScript (Fetch API, XSS-safe DOM rendering) |
| **Local Models** | `qwen2.5:1.5b` (Q4_K_M, 986 MB — default), `llama3.2:1b` (Q8_0, 1.3 GB) |
| **Testing** | Pytest (unit + Flask API integration tests) + live Ollama verification |

---

## Project Structure

```text
.
├── app.py                        # Flask server entry point & REST API routes
├── config.py                     # Centralized config, model specs, and prompt presets
├── requirements.txt              # Python dependencies
├── README.md                     # Setup, usage, and troubleshooting guide
├── .gitignore                    # Excludes venv, caches, and model weight files
│
├── backend/
│   ├── __init__.py
│   ├── chatbot.py                # Input validation & chatbot orchestration service
│   ├── memory.py                 # Isolated multi-chat memory & sliding context window
│   ├── ollama_client.py          # Local Ollama HTTP client & typed error handling
│   └── performance.py            # Real Ollama latency & tokens/sec telemetry
│
├── frontend/
│   ├── index.html                # Semantic ChatGPT-style interface
│   ├── style.css                 # Responsive dark theme (zero external CDNs)
│   └── script.js                 # Frontend state management & safe DOM rendering
│
├── documentation/
│   ├── research.md               # Qwen 2.5 1.5B vs Llama 3.2 1B research & selection
│   ├── architecture.md           # System architecture, API contract, memory strategy
│   ├── prompt_engineering.md     # 3-persona experiments & observed failure case
│   ├── performance.md            # Live hardware benchmarks & optimization guide
│   ├── testing.md                # Automated + live test plan and actual results
│   └── technical_report.md       # Full technical report, AI workflow & demo video guide
│
├── screenshots/                  # Real screenshots of the working local application
│
└── tests/
    ├── test_chatbot.py           # Flask API & error-handling integration tests
    ├── test_memory.py            # Conversation isolation & context trimming tests
    └── test_validation.py        # Input sanitization & validation unit tests
```

---

## Prerequisites

1. **Python 3.10+** installed and accessible via `python`.
2. **Ollama** installed locally on Windows, macOS, or Linux.
3. At least **8 GB RAM** recommended (tested on 16 GB RAM, Intel Core i5-1145G7 CPU).

---

## Step-by-Step Installation & Setup

### 1. Install Ollama
Download and install Ollama from the official website:
- https://ollama.com/download

Verify installation:
```powershell
ollama --version
```

### 2. Pull the Local Models
Pull the two models used in this project (skip if already installed):
```powershell
ollama pull qwen2.5:1.5b
ollama pull llama3.2:1b
```

Verify both models are installed locally:
```powershell
ollama list
```

Ensure the Ollama server is running (Ollama normally runs automatically in the background on port `11434`; if not, start it manually):
```powershell
ollama serve
```

### 3. Set Up the Python Virtual Environment
From the project root directory:
```powershell
python -m venv .venv
```

Activate the virtual environment on Windows PowerShell:
```powershell
.\.venv\Scripts\Activate.ps1
```
*(Or on macOS/Linux: `source .venv/bin/activate`)*

### 4. Install Python Dependencies
> **Windows Tip:** If `pip.exe` is blocked by Windows Application Control policies, always invoke pip via `python -m pip`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

---

## Running the Application

1. Make sure Ollama is running locally on `http://localhost:11434`.
2. Start the Flask application:
```powershell
.\.venv\Scripts\python.exe app.py
```
3. Open your web browser and navigate to:
```text
http://127.0.0.1:5000
```

### Running the Automated Test Suite
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Configuration Options (Optional Environment Variables)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `CHATBOT_HOST` | `127.0.0.1` | Host address for Flask server |
| `CHATBOT_PORT` | `5000` | Port for Flask server |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama API base URL |
| `DEFAULT_MODEL` | `qwen2.5:1.5b` | Default local model for new chats |
| `OLLAMA_READ_TIMEOUT` | `180` | Max seconds to wait for local inference |
| `MAX_HISTORY_MESSAGES` | `12` | Sliding window limit of messages sent per request |
| `MAX_CONTEXT_CHARS` | `12000` | Character budget for historical context |

---

## Screenshots

Real screenshots captured from the running local application (`http://127.0.0.1:5000` backed by local Ollama):

- **Welcome Screen & Ollama Online Status:** `screenshots/01_welcome_screen.png`
- **Active Conversation with Multi-Turn Memory, Model Switching Sidebar & Live Telemetry Chips:** `screenshots/02_active_chat_memory_metrics.png`
- **Responsive Mobile Layout:** `screenshots/03_mobile_responsive.png`

---

## Documentation Index

- [Model Research & Comparison](documentation/research.md)
- [System Architecture](documentation/architecture.md)
- [Prompt Engineering Experiments](documentation/prompt_engineering.md)
- [Performance Report & Benchmarks](documentation/performance.md)
- [Testing Plan & Actual Results](documentation/testing.md)
- [Technical Report, AI Workflow & Demo Video Guide](documentation/technical_report.md)

---

## Troubleshooting

### 1. "Cannot connect to Ollama" / Status shows "Ollama Offline"
- Confirm Ollama is running (check the Windows system tray or run `ollama serve` in a separate terminal).
- Test manually: `curl http://localhost:11434/api/tags` or open `http://localhost:11434` in a browser (it should display `Ollama is running`).
- Click the refresh icon in the sidebar footer to recheck connectivity.

### 2. "Model not found" Error
- Check installed model tags with `ollama list`.
- Pull the missing model with `ollama pull qwen2.5:1.5b` or `ollama pull llama3.2:1b`.

### 3. First Response Takes Longer Than Subsequent Responses
- This is normal **cold-start model loading**: Ollama loads the GGUF weights from disk into RAM on the first prompt or when switching models. Subsequent prompts reuse the warm model in memory.

### 4. `pip.exe` Blocked by Windows Application Control
- Run pip as a Python module instead: `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.

### 5. Slow Generation on Long Conversations
- Click **New Chat** or **Clear Chat** to reset context, or lower `MAX_HISTORY_MESSAGES` in `config.py`.
