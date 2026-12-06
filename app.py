from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from config import Config
from backend.chatbot import ChatbotService, NotFoundError, ValidationError
from backend.memory import ConversationManager
from backend.ollama_client import OllamaClient, OllamaError
from backend.performance import PerformanceTracker


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("local_llm_chatbot")


def _get_json_body() -> Dict[str, Any]:

    data = request.get_json(silent=True)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a JSON object.")
    return data


def create_app(
    ollama_client: Optional[OllamaClient] = None,
    config_class: type[Config] = Config,
) -> Flask:

    frontend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
    app = Flask(__name__, static_folder=frontend_dir, static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024

    client = ollama_client or OllamaClient(
        base_url=config_class.OLLAMA_BASE_URL,
        connect_timeout=config_class.OLLAMA_CONNECT_TIMEOUT,
        read_timeout=config_class.OLLAMA_READ_TIMEOUT,
        default_options=config_class.OLLAMA_OPTIONS,
    )

    default_prompt_id = config_class.DEFAULT_PROMPT_ID
    default_system_prompt = config_class.SYSTEM_PROMPTS[default_prompt_id]["prompt"]

    memory = ConversationManager(
        default_model=config_class.DEFAULT_MODEL,
        default_prompt_id=default_prompt_id,
        default_system_prompt=default_system_prompt,
        max_history_messages=config_class.MAX_HISTORY_MESSAGES,
        max_context_chars=config_class.MAX_CONTEXT_CHARS,
    )

    tracker = PerformanceTracker()
    service = ChatbotService(
        ollama_client=client,
        memory_manager=memory,
        performance_tracker=tracker,
        config=config_class,
    )
    app.extensions["chatbot_service"] = service


    @app.route("/")
    def index():
        return send_from_directory(frontend_dir, "index.html")

    @app.route("/style.css")
    def serve_css():
        return send_from_directory(frontend_dir, "style.css")

    @app.route("/script.js")
    def serve_js():
        return send_from_directory(frontend_dir, "script.js")


    @app.route("/api/health", methods=["GET"])
    def api_health():
        return jsonify(service.get_health_and_config()), 200

    @app.route("/api/conversations", methods=["GET"])
    def api_list_conversations():
        return jsonify({"conversations": service.list_conversations()}), 200

    @app.route("/api/conversations", methods=["POST"])
    def api_create_conversation():
        body = _get_json_body()
        conv = service.create_conversation(
            model=body.get("model"),
            prompt_id=body.get("prompt_id"),
            system_prompt=body.get("system_prompt"),
        )
        return jsonify({"conversation": conv}), 201

    @app.route("/api/conversations/<conversation_id>", methods=["GET"])
    def api_get_conversation(conversation_id: str):
        conv = service.get_conversation(conversation_id)
        return jsonify({"conversation": conv}), 200

    @app.route("/api/conversations/<conversation_id>", methods=["PATCH"])
    def api_update_conversation(conversation_id: str):
        body = _get_json_body()
        conv = service.update_conversation(
            conversation_id=conversation_id,
            model=body.get("model"),
            prompt_id=body.get("prompt_id"),
            system_prompt=body.get("system_prompt"),
        )
        return jsonify({"conversation": conv}), 200

    @app.route("/api/conversations/<conversation_id>/clear", methods=["POST"])
    def api_clear_conversation(conversation_id: str):
        conv = service.clear_conversation(conversation_id)
        return jsonify({"conversation": conv}), 200

    @app.route("/api/conversations/<conversation_id>", methods=["DELETE"])
    def api_delete_conversation(conversation_id: str):
        service.delete_conversation(conversation_id)
        return jsonify({"deleted": True, "id": conversation_id}), 200

    @app.route("/api/chat", methods=["POST"])
    def api_chat():
        body = _get_json_body()
        result = service.send_message(
            raw_message=body.get("message", ""),
            conversation_id=body.get("conversation_id"),
            model=body.get("model"),
            prompt_id=body.get("prompt_id"),
            system_prompt=body.get("system_prompt"),
        )
        return jsonify(result), 200

    @app.route("/api/metrics", methods=["GET"])
    def api_metrics():
        return jsonify(tracker.get_summary()), 200


    @app.errorhandler(ValidationError)
    def handle_validation_error(err: ValidationError):
        return jsonify({"error": err.user_message, "code": err.error_code}), err.status_code

    @app.errorhandler(NotFoundError)
    def handle_not_found_error(err: NotFoundError):
        return jsonify({"error": err.user_message, "code": err.error_code}), err.status_code

    @app.errorhandler(OllamaError)
    def handle_ollama_error(err: OllamaError):
        logger.warning("Ollama error (%s): %s", err.error_code, err.user_message)
        return jsonify({"error": err.user_message, "code": err.error_code}), err.status_code

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        status = err.code or 400
        if status == 413:
            return jsonify({"error": "Request payload is too large.", "code": "payload_too_large"}), 413
        if status == 404:
            return jsonify({"error": "The requested endpoint was not found.", "code": "not_found"}), 404
        if status == 405:
            return jsonify({"error": "HTTP method not allowed.", "code": "method_not_allowed"}), 405
        return jsonify({"error": "The request could not be processed.", "code": "http_error"}), status

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):

        logger.exception("Unhandled server exception: %s", err)
        return (
            jsonify(
                {
                    "error": "An unexpected internal error occurred. Please try again.",
                    "code": "internal_server_error",
                }
            ),
            500,
        )

    return app


app = create_app()


if __name__ == "__main__":
    logger.info(
        "Starting Local LLM Chatbot on http://%s:%s (Ollama: %s)",
        Config.HOST,
        Config.PORT,
        Config.OLLAMA_BASE_URL,
    )
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
