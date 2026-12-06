from __future__ import annotations

import re
from typing import Any, Dict, Optional

from config import Config
from backend.memory import Conversation, ConversationManager
from backend.ollama_client import OllamaClient
from backend.performance import PerformanceTracker


MODEL_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9._:/-]{1,120}$")


class ValidationError(Exception):


    def __init__(self, message: str, status_code: int = 400, error_code: str = "validation_error"):
        super().__init__(message)
        self.user_message = message
        self.status_code = status_code
        self.error_code = error_code


class NotFoundError(Exception):


    def __init__(self, message: str):
        super().__init__(message)
        self.user_message = message
        self.status_code = 404
        self.error_code = "not_found"


def sanitize_text(text: str) -> str:


    cleaned = text.replace("\x00", "")
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    return cleaned.strip()


def validate_user_message(raw_message: Any, max_length: int = Config.MAX_MESSAGE_LENGTH) -> str:

    if not isinstance(raw_message, str):
        raise ValidationError("Message must be a text string.")

    cleaned = sanitize_text(raw_message)
    if not cleaned:
        raise ValidationError("Please enter a message before sending.")

    if len(cleaned) > max_length:
        raise ValidationError(
            f"Message is too long ({len(cleaned):,} characters). "
            f"Please keep messages under {max_length:,} characters."
        )

    return cleaned


def validate_system_prompt(raw_prompt: Any, max_length: int = Config.MAX_SYSTEM_PROMPT_LENGTH) -> str:

    if not isinstance(raw_prompt, str):
        raise ValidationError("System prompt must be a text string.")

    cleaned = sanitize_text(raw_prompt)
    if not cleaned:
        raise ValidationError("System prompt cannot be empty.")

    if len(cleaned) > max_length:
        raise ValidationError(
            f"System prompt is too long ({len(cleaned):,} characters). "
            f"Maximum allowed length is {max_length:,} characters."
        )

    return cleaned


def validate_model_name(raw_model: Any) -> str:

    if not isinstance(raw_model, str) or not raw_model.strip():
        raise ValidationError("Model name must be a non-empty string.")

    model = raw_model.strip()
    if not MODEL_NAME_PATTERN.match(model):
        raise ValidationError("Invalid model name format.")

    return model


class ChatbotService:


    def __init__(
        self,
        ollama_client: OllamaClient,
        memory_manager: ConversationManager,
        performance_tracker: PerformanceTracker,
        config: type[Config] = Config,
    ):
        self.ollama = ollama_client
        self.memory = memory_manager
        self.performance = performance_tracker
        self.config = config

    def get_health_and_config(self) -> Dict[str, Any]:

        health = self.ollama.check_health()
        installed_names = {m["name"] for m in health["models"]}

        models_info = []
        for spec in self.config.SUPPORTED_MODELS:
            entry = dict(spec)
            entry["installed"] = spec["id"] in installed_names
            entry["is_default"] = spec["id"] == self.config.DEFAULT_MODEL
            models_info.append(entry)

        return {
            "ollama_available": health["available"],
            "ollama_url": self.config.OLLAMA_BASE_URL,
            "ollama_error": health["error"],
            "default_model": self.config.DEFAULT_MODEL,
            "models": models_info,
            "installed_models": health["models"],
            "default_prompt_id": self.config.DEFAULT_PROMPT_ID,
            "system_prompts": list(self.config.SYSTEM_PROMPTS.values()),
            "limits": {
                "max_message_length": self.config.MAX_MESSAGE_LENGTH,
                "max_system_prompt_length": self.config.MAX_SYSTEM_PROMPT_LENGTH,
                "max_history_messages": self.memory.max_history_messages,
                "max_context_chars": self.memory.max_context_chars,
            },
        }

    def resolve_prompt(
        self,
        prompt_id: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> tuple[str, str]:

        if system_prompt is not None:
            validated_text = validate_system_prompt(system_prompt, self.config.MAX_SYSTEM_PROMPT_LENGTH)

            resolved_id = prompt_id or "custom"
            if resolved_id in self.config.SYSTEM_PROMPTS:
                preset_text = self.config.SYSTEM_PROMPTS[resolved_id]["prompt"]
                if validated_text != preset_text:
                    resolved_id = "custom"
            return resolved_id, validated_text

        if prompt_id is not None:
            if prompt_id not in self.config.SYSTEM_PROMPTS:
                raise ValidationError(f"Unknown system prompt preset '{prompt_id}'.")
            return prompt_id, self.config.SYSTEM_PROMPTS[prompt_id]["prompt"]

        default_id = self.config.DEFAULT_PROMPT_ID
        return default_id, self.config.SYSTEM_PROMPTS[default_id]["prompt"]

    def create_conversation(
        self,
        model: Optional[str] = None,
        prompt_id: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        resolved_model = validate_model_name(model) if model else self.config.DEFAULT_MODEL
        resolved_prompt_id, resolved_prompt_text = self.resolve_prompt(prompt_id, system_prompt)
        conv = self.memory.create_conversation(
            model=resolved_model,
            prompt_id=resolved_prompt_id,
            system_prompt=resolved_prompt_text,
        )
        return conv.to_full_dict()

    def list_conversations(self) -> list[Dict[str, Any]]:
        return self.memory.list_conversations()

    def get_conversation(self, conversation_id: str) -> Dict[str, Any]:
        conv = self.memory.get_conversation(conversation_id)
        if conv is None:
            raise NotFoundError("Conversation not found.")
        return conv.to_full_dict()

    def update_conversation(
        self,
        conversation_id: str,
        model: Optional[str] = None,
        prompt_id: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        existing = self.memory.get_conversation(conversation_id)
        if existing is None:
            raise NotFoundError("Conversation not found.")

        resolved_model = validate_model_name(model) if model is not None else None
        resolved_prompt_id: Optional[str] = None
        resolved_prompt_text: Optional[str] = None

        if prompt_id is not None or system_prompt is not None:
            resolved_prompt_id, resolved_prompt_text = self.resolve_prompt(prompt_id, system_prompt)

        updated = self.memory.update_conversation(
            conversation_id=conversation_id,
            model=resolved_model,
            prompt_id=resolved_prompt_id,
            system_prompt=resolved_prompt_text,
        )
        if updated is None:
            raise NotFoundError("Conversation not found.")
        return updated.to_full_dict()

    def clear_conversation(self, conversation_id: str) -> Dict[str, Any]:
        cleared = self.memory.clear_conversation(conversation_id)
        if cleared is None:
            raise NotFoundError("Conversation not found.")
        return cleared.to_full_dict()

    def delete_conversation(self, conversation_id: str) -> None:
        deleted = self.memory.delete_conversation(conversation_id)
        if not deleted:
            raise NotFoundError("Conversation not found.")

    def send_message(
        self,
        raw_message: Any,
        conversation_id: Optional[str] = None,
        model: Optional[str] = None,
        prompt_id: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:


        user_text = validate_user_message(raw_message, self.config.MAX_MESSAGE_LENGTH)

        conv: Optional[Conversation] = None
        if conversation_id:
            conv = self.memory.get_conversation(conversation_id)
            if conv is None:
                raise NotFoundError("Conversation not found. Start a new chat and try again.")
        else:
            resolved_model = validate_model_name(model) if model else self.config.DEFAULT_MODEL
            resolved_prompt_id, resolved_prompt_text = self.resolve_prompt(prompt_id, system_prompt)
            conv = self.memory.create_conversation(
                model=resolved_model,
                prompt_id=resolved_prompt_id,
                system_prompt=resolved_prompt_text,
            )


        if model is not None:
            conv.model = validate_model_name(model)
        if prompt_id is not None or system_prompt is not None:
            resolved_prompt_id, resolved_prompt_text = self.resolve_prompt(prompt_id, system_prompt)
            conv.prompt_id = resolved_prompt_id
            conv.system_prompt = resolved_prompt_text


        with self.memory.get_lock():
            ollama_messages, context_info = conv.build_ollama_messages(
                pending_user_message=user_text,
                max_history_messages=self.memory.max_history_messages,
                max_context_chars=self.memory.max_context_chars,
            )
            active_model = conv.model

        result = self.ollama.chat(model=active_model, messages=ollama_messages)
        metrics = self.performance.record(result["raw_metrics"], context_info=context_info)

        with self.memory.get_lock():
            user_msg = conv.add_message(role="user", content=user_text)
            assistant_msg = conv.add_message(
                role="assistant",
                content=result["content"],
                model=result["model"],
                metrics=metrics,
            )
            conversation_summary = conv.to_summary_dict()

        return {
            "conversation": conversation_summary,
            "user_message": user_msg.to_dict(),
            "assistant_message": assistant_msg.to_dict(),
            "metrics": metrics,
            "context": context_info,
        }
