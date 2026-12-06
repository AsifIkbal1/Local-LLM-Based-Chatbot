import os


class Config:


    HOST = os.getenv("CHATBOT_HOST", "127.0.0.1")
    PORT = int(os.getenv("CHATBOT_PORT", "5000"))
    DEBUG = os.getenv("CHATBOT_DEBUG", "false").lower() == "true"


    OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    OLLAMA_CONNECT_TIMEOUT = int(os.getenv("OLLAMA_CONNECT_TIMEOUT", "5"))
    OLLAMA_READ_TIMEOUT = int(os.getenv("OLLAMA_READ_TIMEOUT", "180"))


    DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "qwen2.5:1.5b")
    SUPPORTED_MODELS = [
        {
            "id": "qwen2.5:1.5b",
            "name": "Qwen 2.5 1.5B",
            "developer": "Alibaba Cloud (Qwen Team)",
            "parameters": "1.54B",
            "quantization": "Q4_K_M",
            "disk_size": "986 MB",
            "description": "Default model. Stronger instruction following, coding, and concise explanations with a compact 986 MB Q4_K_M footprint.",
        },
        {
            "id": "llama3.2:1b",
            "name": "Llama 3.2 1B",
            "developer": "Meta AI",
            "parameters": "1.23B",
            "quantization": "Q8_0",
            "disk_size": "1.3 GB",
            "description": "Lightweight edge-oriented model from Meta with 128K native context window and Q8_0 weights in Ollama.",
        },
    ]


    OLLAMA_OPTIONS = {
        "temperature": 0.7,
        "num_ctx": 4096,
    }


    MAX_HISTORY_MESSAGES = int(os.getenv("MAX_HISTORY_MESSAGES", "12"))
    MAX_CONTEXT_CHARS = int(os.getenv("MAX_CONTEXT_CHARS", "12000"))


    MAX_MESSAGE_LENGTH = int(os.getenv("MAX_MESSAGE_LENGTH", "10000"))
    MAX_SYSTEM_PROMPT_LENGTH = int(os.getenv("MAX_SYSTEM_PROMPT_LENGTH", "2000"))


    DEFAULT_PROMPT_ID = "general"
    SYSTEM_PROMPTS = {
        "general": {
            "id": "general",
            "name": "General Assistant",
            "prompt": "You are a helpful AI assistant. Give clear, accurate, and concise answers.",
            "description": "Balanced everyday assistant for clear and direct responses.",
        },
        "programming": {
            "id": "programming",
            "name": "Programming Assistant",
            "prompt": "You are an experienced programming assistant. Explain programming concepts step by step and provide practical code examples.",
            "description": "Step-by-step technical explanations with practical code examples.",
        },
        "english_tutor": {
            "id": "english_tutor",
            "name": "English Tutor",
            "prompt": "You are a friendly English teacher. Help users improve their English and explain grammar in simple language.",
            "description": "Supportive English coach explaining grammar in plain, easy language.",
        },
    }
