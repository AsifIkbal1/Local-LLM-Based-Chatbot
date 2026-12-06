# System Architecture Documentation

## 1. Architectural Overview

The **Local LLM-Based Chatbot** uses a clean, modular, client–server architecture designed to run **100% locally and offline** on consumer laptops. No external or cloud AI APIs (OpenAI, Gemini, Claude, etc.) are called anywhere in the codebase.

```mermaid
flowchart LR
    subgraph Browser["Frontend (HTML5 / CSS3 / Vanilla JS)"]
        UI["Chat UI & Sidebar"]
        PromptUI["System Prompt Panel"]
        ErrorUI["Validation & Error Banner"]
    end

    subgraph FlaskApp["Backend (Python / Flask)"]
        Routes["app.py (REST API & Static Server)"]
        Service["backend/chatbot.py (Validation & Orchestration)"]
        Memory["backend/memory.py (Isolated Sessions & Context Window)"]
        Perf["backend/performance.py (Telemetry & Tok/s Calculation)"]
        Client["backend/ollama_client.py (HTTP Client & Typed Errors)"]
    end

    subgraph LocalAI["Local Inference Engine"]
        Ollama["Ollama Server (http://localhost:11434)"]
        Qwen["qwen2.5:1.5b (GGUF Q4_K_M)"]
        Llama["llama3.2:1b (GGUF Q8_0)"]
    end

    UI -->|"Fetch JSON /api/chat"| Routes
    PromptUI -->|"PATCH /api/conversations/:id"| Routes
    Routes --> Service
    Service --> Memory
    Service --> Perf
    Service --> Client
    Client -->|"POST /api/chat (stream: false)"| Ollama
    Ollama --> Qwen
    Ollama --> Llama
    Routes -->|"Safe JSON Responses / Errors"| ErrorUI
```

---

## 2. Module Responsibilities

### Root Entry & Configuration
- **`app.py`**: Creates the Flask application via a dependency-injectable `create_app()` factory. Serves static frontend assets (`index.html`, `style.css`, `script.js`), exposes REST API endpoints, enforces a 1 MB request size limit, and registers safe global exception handlers that prevent stack traces or server paths from leaking to clients.
- **`config.py`**: Centralizes server settings, Ollama URL and timeouts, supported model metadata, generation defaults (`temperature: 0.7`, `num_ctx: 4096`), conversation context caps, input length limits, and the three required system prompt presets.

### Backend (`backend/`)
- **`backend/ollama_client.py`**: Encapsulates HTTP calls to Ollama (`GET /api/tags` and `POST /api/chat`) via `requests`. Translates transport and HTTP failures into four typed exceptions: `OllamaConnectionError` (HTTP 503), `OllamaModelNotFoundError` (HTTP 404), `OllamaTimeoutError` (HTTP 504), and `OllamaError` (HTTP 502).
- **`backend/memory.py`**: Implements thread-safe multi-conversation management (`ConversationManager`, `Conversation`, `ChatMessage`). Each conversation maintains its own UUID, title, active model, system prompt, and chronological message list.
- **`backend/performance.py`**: Parses Ollama's nanosecond telemetry (`total_duration`, `load_duration`, `prompt_eval_count`, `prompt_eval_duration`, `eval_count`, `eval_duration`), calculates actual generation speed (`tokens_per_second`) and prompt processing speed, flags cold model loads (`load_duration >= 500 ms`), and maintains per-model session summaries.
- **`backend/chatbot.py`**: Orchestrates input validation (`validate_user_message`, `validate_system_prompt`, `validate_model_name`), prompt preset resolution, context assembly, Ollama inference, metric recording, and atomic conversation updates.

### Frontend (`frontend/`)
- **`frontend/index.html`**: Semantic HTML5 layout featuring a collapsible conversation sidebar, top model selector and persona badge, collapsible System Prompt customization panel, error banner, welcome screen with starter prompts, message feed, animated loading indicator, and auto-growing message composer.
- **`frontend/style.css`**: Self-contained dark theme using CSS custom properties, smooth transitions, and responsive breakpoints (desktop, tablet, mobile). Uses local system font stacks and inline SVG icons—zero external CDN links so the interface renders identically offline.
- **`frontend/script.js`**: Vanilla JavaScript state controller communicating with Flask via `fetch()`. Uses safe DOM node construction (`document.createTextNode` and explicit element creation) to render prose, bold text, inline code, and fenced code blocks without XSS risk.

---

## 3. REST API Contract

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/` | Serve the web application (`index.html`) |
| `GET` | `/api/health` | Check local Ollama availability, installed models, configured defaults, and prompt presets |
| `GET` | `/api/conversations` | List all active session conversations ordered by most recent activity |
| `POST` | `/api/conversations` | Create a new, isolated conversation |
| `GET` | `/api/conversations/<id>` | Retrieve full conversation metadata and message history |
| `PATCH` | `/api/conversations/<id>` | Update active model, preset prompt ID, or custom system prompt |
| `POST` | `/api/conversations/<id>/clear` | Clear all messages in the conversation while retaining its configuration |
| `DELETE` | `/api/conversations/<id>` | Permanently remove a conversation from session memory |
| `POST` | `/api/chat` | Validate input, send windowed history + system prompt to Ollama, return response + metrics |
| `GET` | `/api/metrics` | Return hardware metadata, recent measurements, and per-model performance averages |

---

## 4. Conversation Memory & Context-Management Strategy

Local small language models running on CPU benefit significantly from disciplined context management:

1. **Strict Conversation Isolation**: Every conversation receives a unique UUID and its own `messages` array. Clicking **New Chat** creates a brand-new `Conversation` object containing zero messages from any prior chat.
2. **Separation of System Prompt and Dialogue History**: The system prompt is stored on `Conversation.system_prompt` rather than inside `Conversation.messages`. At inference time, `build_ollama_messages()` dynamically prepends `{"role": "system", "content": system_prompt}` as index `0`. This ensures editing or switching the system prompt immediately applies to the active conversation without leaving stale system messages inside history.
3. **Atomic Turn Persistence**: Before calling Ollama, the service builds the candidate message list with the pending user message without mutating `conversation.messages`. Only after Ollama returns a valid response are both the user turn and assistant turn committed. If Ollama is offline or times out, no orphaned user messages corrupt the history.
4. **Two-Layer Context Pruning for Long Conversations**:
   - **Layer 1 — Sliding Message Window (`MAX_HISTORY_MESSAGES = 12`)**: Retains at most the 12 most recent user/assistant messages (6 full exchanges), dropping older turns first.
   - **Layer 2 — Character Budget (`MAX_CONTEXT_CHARS = 12000`)**: Iterates backward from the newest message to the oldest, always retaining the latest user message and accumulating older messages only while total characters remain within 12,000 characters (~3,000 tokens). Combined with `num_ctx = 4096` passed to Ollama, this prevents KV-cache memory spikes and keeps CPU prompt-evaluation latency predictable.

---

## 5. Error Handling & Security Design

- **Input Validation**: Empty or whitespace-only messages are blocked on both frontend and backend (HTTP 400). Messages exceeding `10,000` characters and system prompts exceeding `2,000` characters return clear validation errors. Null bytes are stripped and line endings normalized safely.
- **No Sensitive Data Leakage**: Unhandled exceptions are logged server-side via Python's `logging` module while clients receive a generic JSON message (`{"error": "An unexpected internal error occurred. Please try again.", "code": "internal_server_error"}`) with no stack traces, internal paths, or environment values.
- **XSS Prevention**: Assistant and user text is rendered through DOM text nodes (`textContent`) rather than injecting raw unescaped HTML.
- **Request Size Protection**: Flask enforces `MAX_CONTENT_LENGTH = 1 MB` to reject oversized payloads safely with HTTP 413.
- **Local-Only Binding**: By default, Flask binds to `127.0.0.1:5000` and Ollama communicates solely over `http://localhost:11434`.
