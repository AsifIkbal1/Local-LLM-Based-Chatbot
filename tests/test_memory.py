from backend.memory import ConversationManager


def _make_manager(max_history_messages=6, max_context_chars=500):
    return ConversationManager(
        default_model="qwen2.5:1.5b",
        default_prompt_id="general",
        default_system_prompt="You are a helpful AI assistant.",
        max_history_messages=max_history_messages,
        max_context_chars=max_context_chars,
    )


def test_conversation_isolation():

    mgr = _make_manager()
    conv1 = mgr.create_conversation()
    conv1.add_message("user", "My name is Rahim.")
    conv1.add_message("assistant", "Nice to meet you, Rahim!")

    conv2 = mgr.create_conversation()
    messages, info = conv2.build_ollama_messages(pending_user_message="What is my name?")

    assert len(conv2.messages) == 0
    assert info["total_messages"] == 1
    assert [m["role"] for m in messages] == ["system", "user"]
    assert "Rahim" not in str(messages)


def test_system_prompt_kept_separate_from_messages():

    mgr = _make_manager()
    conv = mgr.create_conversation(system_prompt="You are an English teacher.")
    conv.add_message("user", "Hello")
    conv.add_message("assistant", "Hi there!")

    assert all(m.role != "system" for m in conv.messages)

    ollama_msgs, _ = conv.build_ollama_messages(pending_user_message="Teach me nouns.")
    assert ollama_msgs[0] == {"role": "system", "content": "You are an English teacher."}
    assert ollama_msgs[1:] == [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi there!"},
        {"role": "user", "content": "Teach me nouns."},
    ]


def test_sliding_window_limits_history_messages():

    mgr = _make_manager(max_history_messages=4, max_context_chars=10000)
    conv = mgr.create_conversation()

    for i in range(5):
        conv.add_message("user", f"Question {i}")
        conv.add_message("assistant", f"Answer {i}")

    ollama_msgs, info = conv.build_ollama_messages(
        pending_user_message="Latest question",
        max_history_messages=4,
        max_context_chars=10000,
    )


    assert info["total_messages"] == 11
    assert info["included_messages"] == 4
    assert info["trimmed_messages"] == 7
    assert ollama_msgs[0]["role"] == "system"
    contents = [m["content"] for m in ollama_msgs[1:]]
    assert contents == ["Answer 3", "Question 4", "Answer 4", "Latest question"]


def test_character_budget_preserves_latest_messages():

    mgr = _make_manager(max_history_messages=12, max_context_chars=120)
    conv = mgr.create_conversation()
    conv.add_message("user", "A" * 80)
    conv.add_message("assistant", "B" * 80)
    conv.add_message("user", "Recent short msg")
    conv.add_message("assistant", "Recent short reply")

    ollama_msgs, info = conv.build_ollama_messages(
        pending_user_message="Follow-up?",
        max_history_messages=12,
        max_context_chars=120,
    )

    contents = [m["content"] for m in ollama_msgs[1:]]
    assert "A" * 80 not in contents
    assert "B" * 80 not in contents
    assert contents == ["Recent short msg", "Recent short reply", "Follow-up?"]
    assert info["trimmed_messages"] == 2


def test_clear_conversation_preserves_config_but_removes_messages():

    mgr = _make_manager()
    conv = mgr.create_conversation(
        model="llama3.2:1b",
        prompt_id="programming",
        system_prompt="You are a programming assistant.",
    )
    conv.add_message("user", "What is a list?")
    conv.add_message("assistant", "A mutable sequence.")
    assert conv.title != "New Chat"

    cleared = mgr.clear_conversation(conv.id)
    assert cleared is not None
    assert cleared.messages == []
    assert cleared.title == "New Chat"
    assert cleared.model == "llama3.2:1b"
    assert cleared.prompt_id == "programming"
    assert cleared.system_prompt == "You are a programming assistant."


def test_delete_conversation():

    mgr = _make_manager()
    c1 = mgr.create_conversation()
    c2 = mgr.create_conversation()

    assert mgr.delete_conversation(c1.id) is True
    assert mgr.get_conversation(c1.id) is None
    assert mgr.get_conversation(c2.id) is not None
    assert mgr.delete_conversation("non-existent-id") is False
