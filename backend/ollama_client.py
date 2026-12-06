from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

import requests


class OllamaError(Exception):


    def __init__(self, message: str, status_code: int = 502, error_code: str = "ollama_error"):
        super().__init__(message)
        self.user_message = message
        self.status_code = status_code
        self.error_code = error_code


class OllamaConnectionError(OllamaError):


    def __init__(self, message: str = "Cannot connect to Ollama. Please verify that Ollama is running on localhost:11434."):
        super().__init__(message, status_code=503, error_code="ollama_unavailable")


class OllamaModelNotFoundError(OllamaError):


    def __init__(self, model: str):
        message = (
            f"Model '{model}' was not found in your local Ollama installation. "
            f"Run 'ollama pull {model}' or switch to an installed model."
        )
        super().__init__(message, status_code=404, error_code="model_not_found")


class OllamaTimeoutError(OllamaError):


    def __init__(self, timeout_seconds: int):
        message = (
            f"The local model took longer than {timeout_seconds} seconds to respond. "
            "Try shortening your message, starting a new chat, or switching to a faster model."
        )
        super().__init__(message, status_code=504, error_code="inference_timeout")


class OllamaClient:


    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        connect_timeout: int = 5,
        read_timeout: int = 180,
        default_options: Optional[Dict[str, Any]] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.connect_timeout = connect_timeout
        self.read_timeout = read_timeout
        self.default_options = default_options or {}

    def check_health(self) -> Dict[str, Any]:


        try:
            response = requests.get(
                f"{self.base_url}/api/tags",
                timeout=(self.connect_timeout, 10),
            )
            response.raise_for_status()
            payload = response.json()
            models = payload.get("models", [])
            return {
                "available": True,
                "models": [
                    {
                        "name": m.get("name", ""),
                        "size": m.get("size", 0),
                        "details": m.get("details", {}),
                    }
                    for m in models
                ],
                "error": None,
            }
        except requests.exceptions.ConnectionError:
            return {
                "available": False,
                "models": [],
                "error": "Ollama server is not reachable at localhost:11434. Start Ollama and refresh.",
            }
        except requests.exceptions.Timeout:
            return {
                "available": False,
                "models": [],
                "error": "Timed out while checking the local Ollama server.",
            }
        except (requests.exceptions.RequestException, ValueError):
            return {
                "available": False,
                "models": [],
                "error": "Ollama returned an unexpected response while checking installed models.",
            }

    def chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        options: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:


        merged_options = {**self.default_options, **(options or {})}
        request_body = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": merged_options,
        }

        start_wall = time.perf_counter()
        try:
            response = requests.post(
                f"{self.base_url}/api/chat",
                json=request_body,
                timeout=(self.connect_timeout, self.read_timeout),
            )
        except requests.exceptions.ConnectionError as exc:
            raise OllamaConnectionError() from exc
        except requests.exceptions.Timeout as exc:
            raise OllamaTimeoutError(self.read_timeout) from exc
        except requests.exceptions.RequestException as exc:
            raise OllamaError(
                "A local network error occurred while communicating with Ollama.",
                status_code=502,
                error_code="ollama_request_error",
            ) from exc

        wall_time_s = time.perf_counter() - start_wall


        if response.status_code == 404:
            raise OllamaModelNotFoundError(model)

        if response.status_code >= 400:
            error_text = ""
            try:
                error_payload = response.json()
                error_text = str(error_payload.get("error", ""))
            except ValueError:
                error_text = ""

            if "not found" in error_text.lower():
                raise OllamaModelNotFoundError(model)

            raise OllamaError(
                "Ollama could not complete the request. Please verify the selected model is available and try again.",
                status_code=502,
                error_code="ollama_bad_response",
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise OllamaError(
                "Received malformed JSON from the local Ollama server.",
                status_code=502,
                error_code="ollama_invalid_json",
            ) from exc

        message_obj = data.get("message") or {}
        content = message_obj.get("content", "")
        if not isinstance(content, str) or not content.strip():
            raise OllamaError(
                "The model returned an empty response. Please try again.",
                status_code=502,
                error_code="empty_model_response",
            )

        raw_metrics = {
            "model": data.get("model", model),
            "wall_time_s": wall_time_s,
            "total_duration": data.get("total_duration"),
            "load_duration": data.get("load_duration"),
            "prompt_eval_count": data.get("prompt_eval_count"),
            "prompt_eval_duration": data.get("prompt_eval_duration"),
            "eval_count": data.get("eval_count"),
            "eval_duration": data.get("eval_duration"),
            "done_reason": data.get("done_reason"),
        }

        return {
            "content": content.strip(),
            "model": data.get("model", model),
            "raw_metrics": raw_metrics,
        }
