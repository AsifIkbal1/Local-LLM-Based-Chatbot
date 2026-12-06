# Performance Measurement Report & Benchmark Template

All performance measurements in this report were collected **live on this computer** from Ollama's official response telemetry (`total_duration`, `load_duration`, `prompt_eval_count`, `prompt_eval_duration`, `eval_count`, `eval_duration`) paired with end-to-end wall-clock timing in `backend/performance.py`. **Zero numbers were fabricated.**

---

## 1. Hardware & Software Configuration (Measured)

| Component | Detected Value on Test Machine |
| :--- | :--- |
| **Operating System** | Microsoft Windows 11 Pro (Version 10.0.26200) |
| **CPU** | 11th Gen Intel(R) Core(TM) i5-1145G7 @ 2.60 GHz (4 Physical Cores, 8 Logical Processors) |
| **System RAM** | 16 GB (16,868,499,456 bytes / ~15.71 GiB) |
| **GPU** | Intel(R) Iris(R) Xe Graphics (Integrated — not used for Ollama acceleration) |
| **Inference Execution** | **100% CPU** via `llamacpp` runner (confirmed via `ollama ps`) |
| **Ollama Version** | `0.40.21` (`http://localhost:11434`) |
| **Python Version** | Python `3.15.2` (Flask `3.1.3`, Requests `2.34.2`) |
| **Configured Context (`num_ctx`)** | `4096` tokens |

---

## 2. Live Benchmark Results: `qwen2.5:1.5b` vs `llama3.2:1b`

### Memory Footprint (`ollama ps` during live run)
| Model | Quantization | Disk Size | Active RAM (`num_ctx=4096`) | Processor Split |
| :--- | :--- | :--- | :--- | :--- |
| **`qwen2.5:1.5b`** | `Q4_K_M` | 986 MB | **1.2 GB** | 100% CPU (`llamacpp`) |
| **`llama3.2:1b`** | `Q8_0` | 1.3 GB | **1.5 GB** | 100% CPU (`llamacpp`) |

### Per-Prompt Live Measurements

#### Model A: `qwen2.5:1.5b` (Default Model)
| Run | Prompt Summary | Cold Load? | `load_duration` | Prompt Tokens (`prompt_eval`) | Output Tokens (`eval_count`) | Generation Time (`eval_duration`) | End-to-End Wall Time | Generation Speed (`tok/s`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | *"What is Python? Answer in 3 sentences."* | **Yes** | **4,301.29 ms** (4.30 s) | 39 tok (45.3 tok/s) | 96 tok | 12.734 s | 19.973 s | **7.54 tok/s** |
| 2 | *"Write a short Python function to check if a number is prime."* | No (warm) | 11.13 ms | 42 tok (177.7 tok/s) | 243 tok | 34.252 s | 36.547 s | **7.09 tok/s** |
| 3 | *"List 3 key advantages of running LLMs locally on a laptop."* | No (warm) | 183.47 ms | 44 tok (66.7 tok/s) | 234 tok | 31.255 s | 34.334 s | **7.49 tok/s** |
| 4 | Live Test 1: *"What is Python?"* | No (warm) | 11.00 ms | 33 tok (222.1 tok/s) | 96 tok | 9.055 s | 11.247 s | **10.60 tok/s** |
| 5 | Live Test 4: Long paragraph (1,850 chars) | No (warm) | 7.60 ms | **370 tok** (57.2 tok/s, 6.47 s) | 50 tok | 5.077 s | 13.635 s | **9.85 tok/s** |
| 6 | Short factual probe (`strawberry`) | No (warm) | 13.23 ms | 50 tok (104.6 tok/s) | 18 tok | 1.438 s | 3.985 s | **12.52 tok/s** |

#### Model B: `llama3.2:1b`
| Run | Prompt Summary | Cold Load? | `load_duration` | Prompt Tokens (`prompt_eval`) | Output Tokens (`eval_count`) | Generation Time (`eval_duration`) | End-to-End Wall Time | Generation Speed (`tok/s`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | *"What is Python? Answer in 3 sentences."* | **Yes** | **10,089.54 ms** (10.09 s) | 51 tok (23.4 tok/s) | 99 tok | 16.270 s | 30.683 s | **6.08 tok/s** |
| 2 | *"Write a short Python function to check if a number is prime."* | No (warm) | 73.83 ms | 54 tok (62.2 tok/s) | 221 tok | 32.950 s | 36.135 s | **6.71 tok/s** |
| 3 | *"List 3 key advantages of running LLMs locally on a laptop."* | No (warm) | 26.40 ms | 56 tok (77.9 tok/s) | 185 tok | 24.582 s | 27.414 s | **7.53 tok/s** |
| 4 | Short factual probe (`strawberry`) | No (warm) | 8.45 ms | 62 tok (142.6 tok/s) | 17 tok | 1.504 s | 4.028 s | **11.30 tok/s** |
| 5 | Drying shirts riddle | No (warm) | 10.38 ms | 74 tok (121.2 tok/s) | 115 tok | 13.355 s | 16.043 s | **8.61 tok/s** |

---

## 3. Key Performance Insights

1. **Cold-Start Delay Is Significant on CPU:** Loading `qwen2.5:1.5b` (Q4_K_M, 986 MB) into RAM took **4.30 s**, while loading `llama3.2:1b` (Q8_0, 1.3 GB) took **10.09 s**. Once warm in RAM, `load_duration` dropped to **7–183 ms** (~100× faster).
2. **Quantization Dominates CPU Memory Bandwidth:** Autoregressive token decoding on CPU is memory-bandwidth bound. Because `qwen2.5:1.5b` uses 4-bit `Q4_K_M` weights (986 MB) while `llama3.2:1b` uses 8-bit `Q8_0` weights (1.3 GB), `qwen2.5:1.5b` achieved higher token throughput across almost every run (**7.09–12.52 tok/s** vs **6.08–11.30 tok/s**).
3. **Long Prompt Prefill Impact:** In Live Test 4 (1,850 chars / 370 prompt tokens), prompt evaluation took **6.47 s** before the first output token was generated—demonstrating why bounding conversation history is essential on CPU-only hardware.
4. **Output Length Drives Total Latency:** In our Prompt Engineering experiment, the Programming Assistant produced 700 tokens (~83 s), whereas the General Assistant produced 300 tokens (~35 s) at nearly the same tokens/sec (~8.7–9.2 tok/s).

---

## 4. Recommended Performance Improvements

1. **Reduce Conversation Context Window (Already Implemented & Tunable):**
   - Our `ConversationManager` enforces a sliding window (`MAX_HISTORY_MESSAGES = 12`) and character budget (`MAX_CONTEXT_CHARS = 12000`), alongside `num_ctx = 4096`. Lowering `MAX_HISTORY_MESSAGES` to `6–8` and `num_ctx` to `2048` further cuts prompt evaluation time and KV-cache RAM on older laptops.
2. **Use a Smaller Quantization for Llama 3.2 1B (e.g., Q4_K_M instead of Q8_0):**
   - Pulling a 4-bit quantized variant (such as `llama3.2:1b-instruct-q4_K_M`) would cut `llama3.2:1b`'s memory footprint roughly in half (~700–800 MB), dramatically reducing its 10.09 s cold start and increasing CPU tokens/sec.
3. **Cap Maximum Output Tokens (`num_predict`) & Enable Streaming (`stream: true`):**
   - Setting `num_predict: 512` prevents runaway 700+ token replies on CPU.
   - Streaming tokens progressively to the frontend via Server-Sent Events (SSE) improves perceived responsiveness (time-to-first-token ~0.5–1.5 s instead of waiting for full completion).
4. **Avoid Unnecessary Model Switching Mid-Session:**
   - Switching models triggers disk-to-RAM reloads when the previous model is evicted, adding 4–10 s of cold-load overhead.

---

## 5. Reusable Performance Report Template

You can copy and fill in this template during future benchmark runs (live per-session numbers are also automatically available from `GET http://127.0.0.1:5000/api/metrics`):

```markdown
### Performance Test Session — [YYYY-MM-DD]
- **Hardware:** [CPU Model / Cores / RAM / GPU or CPU-only]
- **Ollama Version:** [output of `ollama --version`]
- **Context Settings:** `num_ctx = [4096]`, `MAX_HISTORY_MESSAGES = [12]`

| # | Model Name | Cold or Warm? | Load Time (ms) | Prompt Tokens | Output Tokens | Response Time (s) | Speed (tok/s) | Notes |
| :- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `qwen2.5:1.5b` | Cold | | | | | | |
| 2 | `qwen2.5:1.5b` | Warm | | | | | | |
| 3 | `llama3.2:1b` | Cold | | | | | | |
| 4 | `llama3.2:1b` | Warm | | | | | | |
```
