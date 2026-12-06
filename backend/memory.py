from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import threading
from typing import Any, Dict, List, Optional, Tuple
import uuid


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _make_title_from_message(text: str, max_len: int = 44) -> str:
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        return "New Chat"
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1].rstrip() + "…"


@dataclass
class ChatMessage:


    id: str
    role: str
    content: str
    timestamp: str
    model: Optional[str] = None
    metrics: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "id": self.id,
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp,
        }
        if self.model:
            payload["model"] = self.model
        if self.metrics:
            payload["metrics"] = self.metrics
        return payload


@dataclass
class Conversation:


    id: str
    title: str
    model: str
    prompt_id: str
    system_prompt: str
    created_at: str = field(default_factory=_utc_now_iso)
    updated_at: str = field(default_factory=_utc_now_iso)
    messages: List[ChatMessage] = field(default_factory=list)

    def add_message(
        self,
        role: str,
        content: str,
        model: Optional[str] = None,
        metrics: Optional[Dict[str, Any]] = None,
    ) -> ChatMessage:

        msg = ChatMessage(
            id=str(uuid.uuid4()),
            role=role,
            content=content,
            timestamp=_utc_now_iso(),
            model=model,
            metrics=metrics,
        )

        if role == "user" and not self.messages:
            self.title = _make_title_from_message(content)

        self.messages.append(msg)
        self.updated_at = msg.timestamp
        return msg

    def clear_messages(self) -> None:

        self.messages.clear()
        self.title = "New Chat"
        self.updated_at = _utc_now_iso()

    def build_ollama_messages(
        self,
        pending_user_message: Optional[str] = None,
        max_history_messages: int = 12,
        max_context_chars: int = 12000,
    ) -> Tuple[List[Dict[str, str]], Dict[str, int]]:


        history_candidates: List[Dict[str, str]] = [
            {"role": m.role, "content": m.content}
            for m in self.messages
            if m.role in ("user", "assistant")
        ]

        if pending_user_message is not None:
            history_candidates.append({"role": "user", "content": pending_user_message})

        total_messages = len(history_candidates)


        if max_history_messages > 0 and len(history_candidates) > max_history_messages:
            windowed = history_candidates[-max_history_messages:]
        else:
            windowed = list(history_candidates)


        selected_reversed: List[Dict[str, str]] = []
        used_chars = 0

        for idx, msg in enumerate(reversed(windowed)):
            msg_len = len(msg["content"])

            if idx == 0 or (used_chars + msg_len <= max_context_chars):
                selected_reversed.append(msg)
                used_chars += msg_len
            else:
                break

        selected_history = list(reversed(selected_reversed))


        ollama_messages: List[Dict[str, str]] = []
        if self.system_prompt.strip():
            ollama_messages.append({"role": "system", "content": self.system_prompt.strip()})
        ollama_messages.extend(selected_history)

        context_info = {
            "total_messages": total_messages,
            "included_messages": len(selected_history),
            "trimmed_messages": max(0, total_messages - len(selected_history)),
            "context_chars": used_chars + len(self.system_prompt.strip()),
        }

        return ollama_messages, context_info

    def to_summary_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "model": self.model,
            "prompt_id": self.prompt_id,
            "system_prompt": self.system_prompt,
            "message_count": len(self.messages),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def to_full_dict(self) -> Dict[str, Any]:
        summary = self.to_summary_dict()
        summary["messages"] = [m.to_dict() for m in self.messages]
        return summary


class ConversationManager:


    def __init__(
        self,
        default_model: str,
        default_prompt_id: str,
        default_system_prompt: str,
        max_history_messages: int = 12,
        max_context_chars: int = 12000,
    ):
        self.default_model = default_model
        self.default_prompt_id = default_prompt_id
        self.default_system_prompt = default_system_prompt
        self.max_history_messages = max_history_messages
        self.max_context_chars = max_context_chars
        self._conversations: Dict[str, Conversation] = {}
        self._lock = threading.RLock()

    def create_conversation(
        self,
        model: Optional[str] = None,
        prompt_id: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> Conversation:

        with self._lock:
            conv_id = str(uuid.uuid4())
            conv = Conversation(
                id=conv_id,
                title="New Chat",
                model=model or self.default_model,
                prompt_id=prompt_id or self.default_prompt_id,
                system_prompt=system_prompt if system_prompt is not None else self.default_system_prompt,
            )
            self._conversations[conv_id] = conv
            return conv

    def get_conversation(self, conversation_id: str) -> Optional[Conversation]:
        with self._lock:
            return self._conversations.get(conversation_id)

    def list_conversations(self) -> List[Dict[str, Any]]:

        with self._lock:
            ordered = sorted(
                self._conversations.values(),
                key=lambda c: c.updated_at,
                reverse=True,
            )
            return [c.to_summary_dict() for c in ordered]

    def update_conversation(
        self,
        conversation_id: str,
        model: Optional[str] = None,
        prompt_id: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> Optional[Conversation]:
        with self._lock:
            conv = self._conversations.get(conversation_id)
            if conv is None:
                return None
            if model is not None:
                conv.model = model
            if prompt_id is not None:
                conv.prompt_id = prompt_id
            if system_prompt is not None:
                conv.system_prompt = system_prompt
            conv.updated_at = _utc_now_iso()
            return conv

    def clear_conversation(self, conversation_id: str) -> Optional[Conversation]:
        with self._lock:
            conv = self._conversations.get(conversation_id)
            if conv is None:
                return None
            conv.clear_messages()
            return conv

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._lock:
            return self._conversations.pop(conversation_id, None) is not None

    def get_lock(self) -> threading.RLock:
        return self._lock
