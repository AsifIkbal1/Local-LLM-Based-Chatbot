# Model Research, Comparison & Framework Selection

This document compares the two locally installed open-weight language models—**Qwen 2.5 1.5B (`qwen2.5:1.5b`)** and **Llama 3.2 1B (`llama3.2:1b`)**—distinguishing **official published specifications** from **actual measurements recorded on this machine**, and justifies both our **default model selection** and **local inference framework choice**.

---

## 1. Published Model Specifications

The specifications below are sourced directly from official model cards and release announcements (see Section 6 for URLs), without inventing benchmark numbers.

| Specification | Qwen 2.5 1.5B (`Qwen2.5-1.5B-Instruct`) | Llama 3.2 1B (`Llama-3.2-1B-Instruct`) |
| :--- | :--- | :--- |
| **Developer** | Alibaba Cloud (Qwen Team) | Meta AI |
| **Release Date** | September 2024 | September 2024 |
| **Total Parameters** | ~1.54B (~1.31B non-embedding) | ~1.23B |
| **Architecture** | Dense causal Transformer decoder (RoPE, SwiGLU, RMSNorm, Attention QKV bias, tied embeddings) | Dense auto-regressive Transformer decoder (RoPE with θ=500,000, SwiGLU, RMSNorm, tied embeddings) |
| **Layers / Hidden Dim** | 28 layers / 1,536 hidden dim | 16 layers / 2,048 embedding dim (Ollama metadata) |
| **Attention Mechanism** | Grouped-Query Attention (GQA): 12 Q heads, 2 KV heads | Grouped-Query Attention (GQA) |
| **Vocabulary Size** | 151,936 tokens | 128,256 tokens (BPE) |
| **Native Context Window** | 32,768 tokens (32K); generation up to 8K tokens | 128,000 tokens (128K) |
| **Pretraining Corpus** | Up to ~18 trillion tokens | Up to ~9 trillion tokens (pruned/distilled for edge) |
| **Language Support** | 29+ languages (strong English, Chinese, code, math) | 8 official languages (English, German, French, Italian, Portuguese, Hindi, Spanish, Thai) + code |
| **License** | Apache 2.0 (permissive open source) | Llama 3.2 Community License Agreement |

---

## 2. Actual Local Observations on This Computer

Inspecting the locally pulled Ollama models (`ollama show`, `GET /api/tags`, and `ollama ps`) and running live CPU inference on this machine (**11th Gen Intel Core i5-1145G7, 4C/8T, 16 GB RAM, Windows 11 Pro, Ollama 0.40.21, 100% CPU `llamacpp`**) revealed an important practical difference in how Ollama packages these two models by default:

| Observed Local Metric | `qwen2.5:1.5b` | `llama3.2:1b` |
| :--- | :--- | :--- |
| **GGUF Quantization in Ollama** | `Q4_K_M` (4-bit K-quant medium) | `Q8_0` (8-bit quantization) |
| **Disk Size in Ollama** | **986 MB** (986,061,892 bytes) | **1.3 GB** (1,321,098,329 bytes) |
| **Runtime RAM (`ollama ps`, `num_ctx=4096`)** | **1.2 GB** (100% CPU) | **1.5 GB** (100% CPU) |
| **Measured Cold Load (`load_duration`)** | **4.30 s** (4,301.29 ms) | **10.09 s** (10,089.54 ms) |
| **Measured Warm Load (`load_duration`)** | 7.6 – 183.5 ms | 8.5 – 73.8 ms |
| **Measured Generation Speed (`tokens_per_second`)** | **7.09 – 12.52 tok/s** | **6.08 – 11.30 tok/s** |
| **Measured Prompt Eval Speed** | **45.3 – 222.1 tok/s** | **23.4 – 142.6 tok/s** |

> **Key Local Finding:** Even though Llama 3.2 1B has fewer parameters (1.23B vs 1.54B), Ollama's default `llama3.2:1b` tag uses **Q8_0** weights (1.3 GB), whereas `qwen2.5:1.5b` uses **Q4_K_M** weights (986 MB). On a memory-bandwidth-bound laptop CPU, reading fewer bytes per generated token makes `qwen2.5:1.5b` **faster to load (4.3s vs 10.1s), lighter in RAM (1.2 GB vs 1.5 GB), and slightly faster in token throughput** while also delivering stronger reasoning and coding quality.

---

## 3. Hardware Requirements & Qualitative Comparison

### Hardware Requirements (Both Models)
- **Minimum:** 64-bit CPU (x86_64 or ARM64), 4–8 GB RAM, ~2.5 GB free disk space (for both models).
- **Recommended for Smooth CPU Chat:** 4+ CPU cores, 8–16 GB RAM (no dedicated GPU required; optional CUDA/Metal GPU accelerates generation several-fold).

### Strengths & Weaknesses

#### Qwen 2.5 1.5B (`qwen2.5:1.5b`)
- **Strengths:**
  - Higher parameter capacity (1.54B) and larger pretraining dataset (~18T tokens) yield noticeably better instruction following, structured markdown/code output, and general reasoning.
  - Compact 986 MB Q4_K_M package loads quickly (4.30 s cold start) and uses only 1.2 GB RAM at 4,096 context.
  - Apache 2.0 license with broad multilingual support (29+ languages).
  - Correctly answered our live drying-shirts riddle final answer ("2 hours"), whereas `llama3.2:1b` answered incorrectly ("4 hours").
- **Weaknesses:**
  - Still a small 1.5B model: prone to subtle logical flaws in explanations (e.g., contradicting itself while explaining *why* the drying-shirts answer is 2 hours) and occasional factual over-generalizations.
  - Smaller native context window than Llama 3.2 (32K vs 128K), though 4K–8K is the practical CPU limit regardless.

#### Llama 3.2 1B (`llama3.2:1b`)
- **Strengths:**
  - Purpose-built by Meta for lightweight edge/on-device deployment with a 128K native context window.
  - Clean, fluent English phrasing and solid boilerplate code formatting (e.g., included full Python docstrings in our prime-checker benchmark).
  - Default Q8_0 packaging avoids 4-bit quantization degradation.
- **Weaknesses:**
  - Smaller 1.23B parameter count reduces multi-step reasoning reliability (failed the drying-shirts parallel-work riddle in our live test, answering "4 hours").
  - Larger Q8_0 file size (1.3 GB disk / 1.5 GB RAM) caused more than 2× slower cold model load (10.09 s vs 4.30 s) and lower average CPU tokens/second than `qwen2.5:1.5b` on this laptop.

---

## 4. Default Model Selection Decision

**Selected Default Model:** `qwen2.5:1.5b` (with one-click switching to `llama3.2:1b` available in the UI header).

**Justification:**
1. **Better Response Quality:** Higher parameter count (1.54B vs 1.23B) and stronger coding/instruction-following behavior make it more reliable across all three system prompt personas (General Assistant, Programming Assistant, English Tutor).
2. **Better Local Efficiency on This Hardware:** Because Ollama packages `qwen2.5:1.5b` at Q4_K_M (986 MB) vs `llama3.2:1b` at Q8_0 (1.3 GB), `qwen2.5:1.5b` uses **300 MB less RAM**, starts **2.3× faster from cold state**, and generates tokens slightly faster on CPU.
3. **Permissive Licensing:** Apache 2.0 license simplifies local and commercial prototyping.

Both models remain fully selectable in the application's dropdown so users and reviewers can compare their behavior and latency live.

---

## 5. Local Inference Framework Selection: Why Ollama?

| Criterion | Ollama (Selected) | Raw `llama.cpp` CLI | Hugging Face `transformers` |
| :--- | :--- | :--- | :--- |
| **Setup Complexity** | Single installer + `ollama pull` | Manual build & GGUF management | Heavy PyTorch install; manual quantization |
| **CPU Performance** | High (uses optimized `llama.cpp` GGUF backend) | High | Slow on CPU without manual GGUF/ONNX setup |
| **API Integration** | Clean local HTTP JSON REST API (`/api/chat`, `/api/tags`) | Requires running custom server flags | Requires writing custom Flask inference loop & memory management |
| **Telemetry** | Built-in nanosecond timings & token counts | Manual parsing | Manual instrumentation |
| **Offline Capability** | 100% offline after `ollama pull` | 100% offline | Offline after cache download |

**Conclusion:** Ollama combines `llama.cpp`'s fast quantized CPU execution with a clean local REST API, automatic model lifecycle management (loading/unloading), chat template formatting, and native performance metadata—making it ideal for a clean Python/Flask local chatbot.

---

## 6. Genuine Research References

1. **Qwen2.5 Official Blog Release (Alibaba Cloud / Qwen Team):** https://qwenlm.github.io/blog/qwen2.5/
2. **Qwen2.5-1.5B-Instruct Official Model Card (Hugging Face):** https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct
3. **Qwen 2.5 on Ollama Library:** https://ollama.com/library/qwen2.5
4. **Meta Llama 3.2 Official Announcement:** https://ai.meta.com/blog/llama-3-2-connect-2024-vision-edge-mobile-devices/
5. **Llama-3.2-1B-Instruct Official Model Card (Hugging Face):** https://huggingface.co/meta-llama/Llama-3.2-1B-Instruct
6. **Llama 3.2 on Ollama Library:** https://ollama.com/library/llama3.2
7. **Ollama Official REST API Documentation (GitHub):** https://github.com/ollama/ollama/blob/main/docs/api.md
8. **Flask Official Documentation:** https://flask.palletsprojects.com/
