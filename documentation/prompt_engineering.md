# Prompt Engineering Experiments & Analysis

This document describes the three built-in system prompts implemented in the chatbot, presents **actual live responses** recorded from local Ollama (`qwen2.5:1.5b`) when asking the exact same question under all three prompts, and documents **real observed examples of incorrect and unsatisfactory small-LLM outputs**.

---

## 1. Implemented System Prompts

All three presets are defined in `config.py`, selectable from the UI's **System Prompt** panel, editable in place, and stored separately from user/assistant conversation history (`role: "system"` is prepended dynamically on every Ollama request).

| Preset ID | Display Name | Exact System Prompt |
| :--- | :--- | :--- |
| `general` | **General Assistant** | `"You are a helpful AI assistant. Give clear, accurate, and concise answers."` |
| `programming` | **Programming Assistant** | `"You are an experienced programming assistant. Explain programming concepts step by step and provide practical code examples."` |
| `english_tutor` | **English Tutor** | `"You are a friendly English teacher. Help users improve their English and explain grammar in simple language."` |

Users can also edit the prompt text freely; if edited away from a preset, the conversation badge updates to **Custom Prompt** and applies immediately to the active conversation.

---

## 2. Controlled Experiment: Same Question Across All Three Prompts

- **Test Question:** `"Explain what a loop is and give an example."`
- **Model Used:** `qwen2.5:1.5b` (isolated fresh conversation for each prompt so zero prior history influenced the output)

### Prompt 1: General Assistant
- **Observed Metrics:** 300 output tokens | 35.09 s wall time | 9.22 tok/s
- **Actual Response (Excerpt & Structure):**
  > A loop is a programming construct used to repeatedly execute a block of code multiple times until a specified condition is met. It allows for automation of tasks that would otherwise require repetitive manual execution, making it a fundamental tool in programming.
  >
  > ```python
  > for i in range(5):
  >     print(i)
  > ```
  > Followed by a concise explanation of `range(5)` and 4 bulleted **Key Points** (Loop Syntax, Sequence Types, Loop Body, Termination).

### Prompt 2: Programming Assistant
- **Observed Metrics:** 700 output tokens | 83.15 s wall time | 8.72 tok/s
- **Actual Response (Excerpt & Structure):**
  > Covered **both** `for` loops and `while` loops step by step:
  > 1. Generic syntax template (`for (initialization; condition; increment/decrement)`) with bulleted breakdown of every clause.
  > 2. Full runnable C++ program (`#include <iostream>`) summing numbers 1 to 10 with a `for` loop.
  > 3. Detailed `while` loop syntax explanation + second complete C++ program computing the same sum.
  > 4. Dedicated **Differences Between `for` and `while` Loops** comparison section.

### Prompt 3: English Tutor
- **Observed Metrics:** 270 output tokens | 28.12 s wall time | 10.63 tok/s
- **Actual Response (Excerpt & Structure):**
  > Used friendlier, everyday teaching phrasing (*"Think of it as a way to automate repetitive tasks. Here's a simple example:"*) and chose an intuitive **alphabet example** contrasting 26 repetitive `print('A') ... print('Z')` lines against a 2-line Python loop:
  > ```python
  > for letter in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
  >     print(letter)
  > ```
  > Concluded with plain-language reinforcement of why the loop is simpler.

---

## 3. Comparison of How the Responses Differed

| Dimension | General Assistant | Programming Assistant | English Tutor |
| :--- | :--- | :--- | :--- |
| **Length & Verbosity** | Medium (300 tokens, 35.1 s) | Detailed & lengthy (700 tokens, 83.1 s) | Shortest & simplest (270 tokens, 28.1 s) |
| **Pedagogical Structure** | Definition + 1 short Python snippet + 4 key bullet points | Full tutorial: `for` vs `while`, syntax anatomy, 2 complete C++ programs, comparison | Relatable before-and-after analogy (26 letters of alphabet) in simple words |
| **Technical Depth** | Moderate (beginner-friendly Python) | High (initialization/condition/increment anatomy, C++ `main()` programs) | Low-jargon, accessible prose |
| **Prompt Sensitivity Observation** | Directly honored "clear, accurate, and concise" | Strongly honored "step by step and provide practical code examples" (2.3× longer!) | Adopted a friendly, simpler tone—though it still answered the coding meaning of "loop" rather than redirecting to English grammar because the user prompt strongly implied programming |

**Takeaway:** System prompt engineering has a dramatic, measurable impact even on a 1.5B parameter local model—changing not only tone and vocabulary, but also structure, code language choice, and output length (from 270 tokens to 700 tokens, which directly affects CPU response time from 28 s to 83 s).

---

## 4. Observed Incorrect & Unsatisfactory Model Responses

Per assessment requirements, we intentionally probed both local models to document **real, unfabricated failure cases** characteristic of compact 1B–1.5B local models.

### Example 1 (Incorrect Answer): Parallel-Work Logic Riddle on `llama3.2:1b`
- **Prompt:** `"If 3 wet shirts take 2 hours to dry outside in the sun together, how long do 6 wet shirts take to dry outside in the sun together?"`
- **Correct Answer:** **2 hours** (shirts dry in parallel in the sun, not sequentially).
- **Actual `llama3.2:1b` Response (WRONG):**
  > *"If 3 wet shirts take 2 hours to dry outside in the sun together, it means that the rate of drying is constant. To find the rate at which the shirts dry, you can calculate the time it takes for 1 shirt to dry. 3 wet shirts take 2 hours to dry, so 1 shirt would take 2 hours / 3 shirts = 2/3 hours to dry. Now, if you have 6 wet shirts, it would take them 2/3 hours \* 6 shirts = **4 hours** to dry together."*
- **Why It Failed:** Small 1B models frequently pattern-match word problems to linear ratio templates ("if 3 take 2, then 6 take 4") without grounding the physical reality that sunlight dries all hanging shirts simultaneously.

### Example 2 (Unsatisfactory / Self-Contradictory Reasoning): Same Riddle on `qwen2.5:1.5b`
- **Actual `qwen2.5:1.5b` Response (Right final number, flawed explanation):**
  > *"If 3 wet shirts take 2 hours to dry outside in the sun together, then 6 wet shirts would take the same amount of time to dry **because drying time is directly proportional to the number of shirts**. Therefore, 6 wet shirts would also take 2 hours to dry outside in the sun together."*
- **Why It Is Unsatisfactory:** Although `qwen2.5:1.5b` produced the right final answer (2 hours), its justification is mathematically opposite to the answer: if drying time were *directly proportional* to the number of shirts, 6 shirts would take 4 hours. The true reason is that drying time is **independent** of the number of shirts (assuming sufficient sun/space).

### Example 3 (Factual Slip in General Q&A): Benchmark Prompt on Both Models
- **Prompt:** `"List 3 key advantages of running LLMs locally on a laptop."`
- **Observed Slip in `llama3.2:1b`:** Claimed *"Faster Training and Deployment: Running LLMs locally on a laptop allows you to train and deploy them quickly, without relying on cloud-based infrastructure."* — Misleading, as training LLMs on a laptop CPU is drastically slower than cloud GPUs; the real local advantages are **privacy, offline availability, and zero per-token API costs**.
- **Observed Slip in `qwen2.5:1.5b`:** Claimed *"avoid the need to download large model files from the internet"* — Inaccurate, because local models must still be downloaded once before operating offline.

### Practical Mitigations
1. **Explicit Verification Prompts:** Add instructions like *"Check physical/real-world assumptions before doing arithmetic, and verify your final reasoning does not contradict your conclusion."*
2. **Concise Output Constraints:** For CPU responsiveness, adding length guidance (e.g., *"Keep answers under 150 words unless asked for detail"*) prevents overly verbose 700-token generations like the Programming Assistant run (83 s).
3. **Human-in-the-Loop Review:** Always verify factual and mathematical claims generated by 1B–1.5B models before relying on them in production or study contexts.
