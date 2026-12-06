import pytest

from backend.chatbot import (
    ValidationError,
    sanitize_text,
    validate_model_name,
    validate_system_prompt,
    validate_user_message,
)


def test_empty_and_whitespace_messages_rejected():
    for bad in ["", "   ", "\n\t  \n"]:
        with pytest.raises(ValidationError) as exc_info:
            validate_user_message(bad)
        assert "enter a message" in exc_info.value.user_message.lower()


def test_non_string_message_rejected():
    for bad in [None, 123, ["hello"], {"text": "hi"}]:
        with pytest.raises(ValidationError):
            validate_user_message(bad)


def test_long_paragraph_accepted_safely():
    long_paragraph = (
        "Python is a high-level, interpreted programming language known for readability. " * 35
    )
    assert len(long_paragraph) > 2500
    cleaned = validate_user_message(long_paragraph)
    assert cleaned == long_paragraph.strip()


def test_excessively_long_message_rejected():
    too_long = "x" * 10001
    with pytest.raises(ValidationError) as exc_info:
        validate_user_message(too_long, max_length=10000)
    assert "too long" in exc_info.value.user_message.lower()


def test_sanitize_removes_null_bytes_and_normalizes_newlines():
    raw = "Hello\x00 world\r\nLine 2\rLine 3  "
    assert sanitize_text(raw) == "Hello world\nLine 2\nLine 3"


def test_system_prompt_validation():
    assert validate_system_prompt("  Be concise.  ") == "Be concise."
    with pytest.raises(ValidationError):
        validate_system_prompt("   ")
    with pytest.raises(ValidationError):
        validate_system_prompt("a" * 2001, max_length=2000)


def test_model_name_validation():
    assert validate_model_name("qwen2.5:1.5b") == "qwen2.5:1.5b"
    assert validate_model_name("llama3.2:1b") == "llama3.2:1b"
    for invalid in ["", "   ", "bad model name with spaces", "bad;rm -rf"]:
        with pytest.raises(ValidationError):
            validate_model_name(invalid)
