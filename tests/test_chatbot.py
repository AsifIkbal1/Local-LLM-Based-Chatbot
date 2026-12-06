from __future__ import annotations

from typing import Any, Dict, List, Optional

from app import create_app
from backend.ollama_client import (
    OllamaClient,
    OllamaConnectionError,
    OllamaModelNotFoundError,
    OllamaTimeoutError,
)


class FakeOllamaClient(OllamaClient):


    def __init__(self, fail_mode: Optional[str] = None):
        super().__init__(base_url="http://localhost:11434")
        self.fail_mode = fail_mode
        self.calls: List[Dict[str, Any]] = []

    def check_health(self) -> Dict[str, Any]:
        if self.fail_mode == "connection":
            return {
                "available": False,
                "models": [],
                "error": "Ollama server is not reachable at localhost:11434.",
            }
        return {
            "available": True,
            "models": [
                {"name": "qwen2.5:1.5b", "size": 986061892, "details": {"quantization_level": "Q4_K_M"}},
                {"name": "llama3.2:1b", "size": 1321098329, "details": {"quantization_level": "Q8_0"}},
            ],
            "error": None,
        }

    def chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        options: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        self.calls.append({"model": model, "messages": messages})

        if self.fail_mode == "connection":
            raise OllamaConnectionError()
        if self.fail_mode == "not_found":
            raise OllamaModelNotFoundError(model)
        if self.fail_mode == "timeout":
            raise OllamaTimeoutError(180)
        if self.fail_mode == "unexpected":
            raise RuntimeError("Sensitive internal database path /secret/server.py")


        joined_user_history = " ".join(m["content"] for m in messages if m["role"] == "user")
        if "what is my name" in messages[-1]["content"].lower() and "rahim" in joined_user_history.lower():
            reply = "Your name is Rahim."
        else:
            reply = f"Mock reply from {model} for: {messages[-1]['content'][:40]}"

        return {
            "content": reply,
            "model": model,
            "raw_metrics": {
                "model": model,
                "wall_time_s": 0.42,
                "total_duration": 420_000_000,
                "load_duration": 25_000_000,
                "prompt_eval_count": 32,
                "prompt_eval_duration": 80_000_000,
                "eval_count": 40,
                "eval_duration": 250_000_000,
                "done_reason": "stop",
            },
        }


def test_health_endpoint_lists_models_and_three_prompts():
    fake = FakeOllamaClient()
    app = create_app(ollama_client=fake)
    client = app.test_client()

    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["ollama_available"] is True
    assert data["default_model"] == "qwen2.5:1.5b"
    assert len(data["models"]) == 2
    assert len(data["system_prompts"]) >= 3


def test_normal_chat_and_metrics_calculation():
    fake = FakeOllamaClient()
    app = create_app(ollama_client=fake)
    client = app.test_client()

    conv_res = client.post("/api/conversations", json={"model": "qwen2.5:1.5b"})
    assert conv_res.status_code == 201
    conv_id = conv_res.get_json()["conversation"]["id"]

    res = client.post("/api/chat", json={"conversation_id": conv_id, "message": "What is Python?"})
    assert res.status_code == 200
    data = res.get_json()
    assert data["user_message"]["content"] == "What is Python?"
    assert "qwen2.5:1.5b" in data["assistant_message"]["content"]
    assert data["metrics"]["eval_count"] == 40

    assert data["metrics"]["tokens_per_second"] == 160.0

    metrics_res = client.get("/api/metrics")
    assert metrics_res.status_code == 200
    assert metrics_res.get_json()["total_requests"] == 1


def test_conversation_memory_and_new_chat_isolation():
    fake = FakeOllamaClient()
    app = create_app(ollama_client=fake)
    client = app.test_client()


    c1 = client.post("/api/conversations", json={}).get_json()["conversation"]["id"]
    r1 = client.post("/api/chat", json={"conversation_id": c1, "message": "My name is Rahim."})
    assert r1.status_code == 200

    r2 = client.post("/api/chat", json={"conversation_id": c1, "message": "What is my name?"})
    assert r2.status_code == 200
    assert "Rahim" in r2.get_json()["assistant_message"]["content"]


    c2 = client.post("/api/conversations", json={}).get_json()["conversation"]["id"]
    r3 = client.post("/api/chat", json={"conversation_id": c2, "message": "What is my name?"})
    assert r3.status_code == 200
    assert "Rahim" not in r3.get_json()["assistant_message"]["content"]
    assert "Rahim" not in str(fake.calls[-1]["messages"])


def test_model_switching_and_system_prompt_switching():
    fake = FakeOllamaClient()
    app = create_app(ollama_client=fake)
    client = app.test_client()

    c1 = client.post("/api/conversations", json={}).get_json()["conversation"]["id"]


    patch_res = client.patch(
        f"/api/conversations/{c1}",
        json={"model": "llama3.2:1b", "prompt_id": "programming"},
    )
    assert patch_res.status_code == 200
    updated = patch_res.get_json()["conversation"]
    assert updated["model"] == "llama3.2:1b"
    assert updated["prompt_id"] == "programming"

    client.post("/api/chat", json={"conversation_id": c1, "message": "Explain recursion."})
    assert fake.calls[-1]["model"] == "llama3.2:1b"
    assert "programming assistant" in fake.calls[-1]["messages"][0]["content"].lower()


    patch_custom = client.patch(
        f"/api/conversations/{c1}",
        json={"system_prompt": "Answer in one short bullet point."},
    )
    assert patch_custom.status_code == 200
    assert patch_custom.get_json()["conversation"]["prompt_id"] == "custom"

    client.post("/api/chat", json={"conversation_id": c1, "message": "What is HTTP?"})
    assert fake.calls[-1]["messages"][0]["content"] == "Answer in one short bullet point."


def test_clear_conversation_removes_prior_memory():
    fake = FakeOllamaClient()
    app = create_app(ollama_client=fake)
    client = app.test_client()

    c1 = client.post("/api/conversations", json={}).get_json()["conversation"]["id"]
    client.post("/api/chat", json={"conversation_id": c1, "message": "My name is Rahim."})

    clear_res = client.post(f"/api/conversations/{c1}/clear")
    assert clear_res.status_code == 200
    assert clear_res.get_json()["conversation"]["messages"] == []

    res = client.post("/api/chat", json={"conversation_id": c1, "message": "What is my name?"})
    assert res.status_code == 200
    assert "Rahim" not in res.get_json()["assistant_message"]["content"]


def test_empty_message_returns_400():
    fake = FakeOllamaClient()
    app = create_app(ollama_client=fake)
    client = app.test_client()

    res = client.post("/api/chat", json={"message": "   "})
    assert res.status_code == 400
    assert res.get_json()["code"] == "validation_error"
    assert len(fake.calls) == 0


def test_long_paragraph_handled_safely():
    fake = FakeOllamaClient()
    app = create_app(ollama_client=fake)
    client = app.test_client()

    long_text = "Local language models allow offline privacy-preserving AI chat. " * 60
    res = client.post("/api/chat", json={"message": long_text})
    assert res.status_code == 200
    assert res.get_json()["user_message"]["content"] == long_text.strip()


def test_ollama_connection_error_is_graceful_and_does_not_corrupt_history():
    fake = FakeOllamaClient(fail_mode="connection")
    app = create_app(ollama_client=fake)
    client = app.test_client()

    c1 = client.post("/api/conversations", json={}).get_json()["conversation"]["id"]
    res = client.post("/api/chat", json={"conversation_id": c1, "message": "Hello"})
    assert res.status_code == 503
    data = res.get_json()
    assert data["code"] == "ollama_unavailable"
    assert "ollama" in data["error"].lower()


    conv = client.get(f"/api/conversations/{c1}").get_json()["conversation"]
    assert conv["messages"] == []


def test_model_not_found_and_timeout_and_safe_500():

    app_nf = create_app(ollama_client=FakeOllamaClient(fail_mode="not_found"))
    r_nf = app_nf.test_client().post("/api/chat", json={"message": "Hi", "model": "missing:1b"})
    assert r_nf.status_code == 404
    assert r_nf.get_json()["code"] == "model_not_found"


    app_to = create_app(ollama_client=FakeOllamaClient(fail_mode="timeout"))
    r_to = app_to.test_client().post("/api/chat", json={"message": "Hi"})
    assert r_to.status_code == 504
    assert r_to.get_json()["code"] == "inference_timeout"


    app_err = create_app(ollama_client=FakeOllamaClient(fail_mode="unexpected"))
    r_err = app_err.test_client().post("/api/chat", json={"message": "Hi"})
    assert r_err.status_code == 500
    body = r_err.get_json()
    assert body["code"] == "internal_server_error"
    assert "/secret/server.py" not in body["error"]
    assert "Traceback" not in body["error"]
