(function () {
  "use strict";

  const state = {
    config: null,
    conversations: [],
    activeConversation: null,
    isSending: false,
    loadingTimerId: null,
    loadingStartTime: 0,
    maxMessageLength: 10000,
    maxPromptLength: 2000,
  };

  const els = {
    sidebar: document.getElementById("sidebar"),
    sidebarBackdrop: document.getElementById("sidebar-backdrop"),
    openSidebarBtn: document.getElementById("open-sidebar-btn"),
    closeSidebarBtn: document.getElementById("close-sidebar-btn"),
    newChatBtn: document.getElementById("new-chat-btn"),
    clearChatBtn: document.getElementById("clear-chat-btn"),
    conversationList: document.getElementById("conversation-list"),
    ollamaStatusPill: document.getElementById("ollama-status-pill"),
    ollamaStatusText: document.getElementById("ollama-status-text"),
    refreshStatusBtn: document.getElementById("refresh-status-btn"),
    modelSelect: document.getElementById("model-select"),
    activePromptBadge: document.getElementById("active-prompt-badge"),
    togglePromptBtn: document.getElementById("toggle-prompt-btn"),
    closePromptBtn: document.getElementById("close-prompt-btn"),
    promptPanel: document.getElementById("prompt-panel"),
    promptPresets: document.getElementById("prompt-presets"),
    systemPromptInput: document.getElementById("system-prompt-input"),
    promptCharCount: document.getElementById("prompt-char-count"),
    resetPromptBtn: document.getElementById("reset-prompt-btn"),
    applyPromptBtn: document.getElementById("apply-prompt-btn"),
    errorBanner: document.getElementById("error-banner"),
    errorBannerText: document.getElementById("error-banner-text"),
    dismissErrorBtn: document.getElementById("dismiss-error-btn"),
    chatContainer: document.getElementById("chat-container"),
    welcomeScreen: document.getElementById("welcome-screen"),
    messagesList: document.getElementById("messages-list"),
    loadingIndicator: document.getElementById("loading-indicator"),
    loadingText: document.getElementById("loading-text"),
    chatForm: document.getElementById("chat-form"),
    messageInput: document.getElementById("message-input"),
    sendBtn: document.getElementById("send-btn"),
    messageCharCount: document.getElementById("message-char-count"),
    contextHint: document.getElementById("context-hint"),
  };

  async function apiRequest(url, options = {}) {
    const fetchOptions = {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    };
    const response = await fetch(url, fetchOptions);
    let data = {};
    try {
      data = await response.json();
    } catch (_err) {
      data = {};
    }
    if (!response.ok) {
      const errMessage = data.error || `Request failed (HTTP ${response.status}).`;
      const error = new Error(errMessage);
      error.status = response.status;
      error.code = data.code || "api_error";
      throw error;
    }
    return data;
  }

  function showBanner(message, type = "error") {
    els.errorBannerText.textContent = message;
    els.errorBanner.classList.remove("hidden", "banner-info");
    if (type === "info") {
      els.errorBanner.classList.add("banner-info");
    }
  }

  function hideBanner() {
    els.errorBanner.classList.add("hidden");
    els.errorBannerText.textContent = "";
  }

  function formatTime(isoString) {
    if (!isoString) return "";
    try {
      return new Date(isoString).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch (_err) {
      return "";
    }
  }

  function getPromptPresetById(promptId) {
    if (!state.config || !Array.isArray(state.config.system_prompts)) return null;
    return state.config.system_prompts.find((p) => p.id === promptId) || null;
  }

  function getPromptDisplayName(promptId) {
    const preset = getPromptPresetById(promptId);
    return preset ? preset.name : "Custom Prompt";
  }

  function autoResizeInput() {
    const el = els.messageInput;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 180) + "px";
  }

  function updateMessageCharCount() {
    const len = els.messageInput.value.length;
    els.messageCharCount.textContent = `${len.toLocaleString()} / ${state.maxMessageLength.toLocaleString()}`;
  }

  function updatePromptCharCount() {
    const len = els.systemPromptInput.value.length;
    els.promptCharCount.textContent = `${len.toLocaleString()} / ${state.maxPromptLength.toLocaleString()} chars`;
  }

  function scrollChatToBottom() {
    els.chatContainer.scrollTop = els.chatContainer.scrollHeight;
  }

  function openMobileSidebar() {
    els.sidebar.classList.add("open");
    els.sidebarBackdrop.classList.remove("hidden");
  }

  function closeMobileSidebar() {
    els.sidebar.classList.remove("open");
    els.sidebarBackdrop.classList.add("hidden");
  }

  function appendInlineFormattedText(parent, text) {

    const tokenRegex = /(`[^`\n]+`|\*\*[^*\n]+\*\*)/g;
    let lastIndex = 0;
    let match;

    while ((match = tokenRegex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        parent.appendChild(document.createTextNode(text.slice(lastIndex, match.index)));
      }
      const token = match[0];
      if (token.startsWith("`") && token.endsWith("`")) {
        const codeEl = document.createElement("code");
        codeEl.className = "inline-code";
        codeEl.textContent = token.slice(1, -1);
        parent.appendChild(codeEl);
      } else if (token.startsWith("**") && token.endsWith("**")) {
        const strongEl = document.createElement("strong");
        strongEl.textContent = token.slice(2, -2);
        parent.appendChild(strongEl);
      }
      lastIndex = tokenRegex.lastIndex;
    }

    if (lastIndex < text.length) {
      parent.appendChild(document.createTextNode(text.slice(lastIndex)));
    }
  }

  function renderSafeMessageContent(container, text) {

    const codeBlockRegex = /```([a-zA-Z0-9_+-]*)\n([\s\S]*?)```/g;
    let lastIndex = 0;
    let match;

    const appendProseBlock = (proseText) => {
      const trimmed = proseText.trim();
      if (!trimmed) return;
      const paragraphs = trimmed.split(/\n{2,}/);
      paragraphs.forEach((para) => {
        const p = document.createElement("p");
        const lines = para.split("\n");
        lines.forEach((line, idx) => {
          appendInlineFormattedText(p, line);
          if (idx < lines.length - 1) {
            p.appendChild(document.createElement("br"));
          }
        });
        container.appendChild(p);
      });
    };

    while ((match = codeBlockRegex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        appendProseBlock(text.slice(lastIndex, match.index));
      }
      const lang = match[1];
      const codeContent = match[2].replace(/\n$/, "");
      const pre = document.createElement("pre");
      if (lang) {
        const tag = document.createElement("div");
        tag.className = "code-lang-tag";
        tag.textContent = lang;
        pre.appendChild(tag);
      }
      const code = document.createElement("code");
      code.textContent = codeContent;
      pre.appendChild(code);
      container.appendChild(pre);
      lastIndex = codeBlockRegex.lastIndex;
    }

    if (lastIndex < text.length) {
      appendProseBlock(text.slice(lastIndex));
    }

    if (!container.childNodes.length) {
      const p = document.createElement("p");
      p.textContent = text;
      container.appendChild(p);
    }
  }

  function renderHealthStatus(health) {
    const pill = els.ollamaStatusPill;
    pill.classList.remove("status-checking", "status-online", "status-offline");

    if (health.ollama_available) {
      pill.classList.add("status-online");
      const count = Array.isArray(health.installed_models) ? health.installed_models.length : 0;
      els.ollamaStatusText.textContent = `Ollama Online (${count} models)`;
    } else {
      pill.classList.add("status-offline");
      els.ollamaStatusText.textContent = "Ollama Offline";
      showBanner(
        health.ollama_error || "Cannot reach Ollama on localhost:11434. Start Ollama to chat.",
        "error"
      );
    }

    if (Array.isArray(health.models) && health.models.length > 0) {
      const currentVal = state.activeConversation
        ? state.activeConversation.model
        : els.modelSelect.value || health.default_model;

      els.modelSelect.innerHTML = "";
      health.models.forEach((m) => {
        const opt = document.createElement("option");
        opt.value = m.id;
        const suffix = m.installed ? "" : " [Not installed]";
        opt.textContent = `${m.name} (${m.id})${suffix}`;
        els.modelSelect.appendChild(opt);
      });
      els.modelSelect.value = currentVal || health.default_model;
    }

    if (health.limits) {
      state.maxMessageLength = health.limits.max_message_length || 10000;
      state.maxPromptLength = health.limits.max_system_prompt_length || 2000;
      els.messageInput.maxLength = state.maxMessageLength;
      els.systemPromptInput.maxLength = state.maxPromptLength;
      els.contextHint.textContent = `Local Ollama inference • Window: last ${health.limits.max_history_messages} messages`;
      updateMessageCharCount();
      updatePromptCharCount();
    }
  }

  function renderPromptPresets() {
    if (!state.config || !Array.isArray(state.config.system_prompts)) return;
    const activeId = state.activeConversation ? state.activeConversation.prompt_id : "general";
    els.promptPresets.innerHTML = "";

    state.config.system_prompts.forEach((preset) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `preset-chip ${preset.id === activeId ? "active" : ""}`;
      btn.textContent = preset.name;
      btn.title = preset.description || preset.name;
      btn.addEventListener("click", () => {
        els.systemPromptInput.value = preset.prompt;
        els.systemPromptInput.dataset.selectedPreset = preset.id;
        updatePromptCharCount();

        els.promptPresets.querySelectorAll(".preset-chip").forEach((c) => c.classList.remove("active"));
        btn.classList.add("active");
      });
      els.promptPresets.appendChild(btn);
    });
  }

  function syncActiveConversationControls() {
    const conv = state.activeConversation;
    if (!conv) return;

    els.modelSelect.value = conv.model;
    els.activePromptBadge.textContent = getPromptDisplayName(conv.prompt_id);
    els.systemPromptInput.value = conv.system_prompt;
    els.systemPromptInput.dataset.selectedPreset = conv.prompt_id;
    updatePromptCharCount();
    renderPromptPresets();
  }

  function renderConversationSidebar() {
    els.conversationList.innerHTML = "";

    if (!state.conversations.length) {
      const empty = document.createElement("div");
      empty.className = "muted-meta";
      empty.style.padding = "8px 6px";
      empty.textContent = "No conversations yet.";
      els.conversationList.appendChild(empty);
      return;
    }

    const activeId = state.activeConversation ? state.activeConversation.id : null;

    state.conversations.forEach((conv) => {
      const item = document.createElement("div");
      item.className = `conv-item ${conv.id === activeId ? "active" : ""}`;
      item.setAttribute("role", "button");
      item.setAttribute("tabindex", "0");

      const main = document.createElement("div");
      main.className = "conv-item-main";

      const title = document.createElement("div");
      title.className = "conv-item-title";
      title.textContent = conv.title || "New Chat";

      const meta = document.createElement("div");
      meta.className = "conv-item-meta";
      const msgLabel = conv.message_count === 1 ? "1 msg" : `${conv.message_count} msgs`;
      meta.textContent = `${conv.model} • ${msgLabel}`;

      main.appendChild(title);
      main.appendChild(meta);

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "conv-delete-btn";
      delBtn.title = "Delete conversation";
      delBtn.setAttribute("aria-label", `Delete ${conv.title}`);
      delBtn.innerHTML =
        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>';

      delBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        handleDeleteConversation(conv.id);
      });

      const selectHandler = () => {
        if (!state.isSending) {
          selectConversation(conv.id);
          closeMobileSidebar();
        }
      };

      item.addEventListener("click", selectHandler);
      item.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          selectHandler();
        }
      });

      item.appendChild(main);
      item.appendChild(delBtn);
      els.conversationList.appendChild(item);
    });
  }

  function createMessageElement(msg) {
    const row = document.createElement("div");
    row.className = `message-row ${msg.role}`;

    const avatar = document.createElement("div");
    avatar.className = `avatar ${msg.role === "user" ? "avatar-user" : "avatar-ai"}`;
    avatar.textContent = msg.role === "user" ? "You" : "AI";

    const wrap = document.createElement("div");
    wrap.className = "message-bubble-wrap";

    const bubble = document.createElement("div");
    bubble.className = "message-bubble";
    renderSafeMessageContent(bubble, msg.content);

    const meta = document.createElement("div");
    meta.className = "message-meta";

    const timeSpan = document.createElement("span");
    timeSpan.textContent = formatTime(msg.timestamp);
    meta.appendChild(timeSpan);

    if (msg.role === "assistant") {
      if (msg.model) {
        const modelChip = document.createElement("span");
        modelChip.className = "metric-chip";
        modelChip.textContent = msg.model;
        meta.appendChild(modelChip);
      }

      if (msg.metrics) {
        if (msg.metrics.response_time_s != null) {
          const latChip = document.createElement("span");
          latChip.className = "metric-chip";
          latChip.textContent = `${msg.metrics.response_time_s}s`;
          latChip.title = "End-to-end local response time";
          meta.appendChild(latChip);
        }
        if (msg.metrics.eval_count != null) {
          const tokChip = document.createElement("span");
          tokChip.className = "metric-chip";
          tokChip.textContent = `${msg.metrics.eval_count} tok`;
          tokChip.title = "Output tokens reported by Ollama";
          meta.appendChild(tokChip);
        }
        if (msg.metrics.tokens_per_second != null) {
          const tpsChip = document.createElement("span");
          tpsChip.className = "metric-chip";
          tpsChip.textContent = `${msg.metrics.tokens_per_second} tok/s`;
          tpsChip.title = "Generation speed (eval_count / eval_duration)";
          meta.appendChild(tpsChip);
        }
        if (msg.metrics.is_cold_load && msg.metrics.load_duration_ms != null) {
          const loadChip = document.createElement("span");
          loadChip.className = "metric-chip cold-load";
          loadChip.textContent = `load ${(msg.metrics.load_duration_ms / 1000).toFixed(2)}s`;
          loadChip.title = "Model cold-start load duration into memory";
          meta.appendChild(loadChip);
        }
      }
    }

    wrap.appendChild(bubble);
    wrap.appendChild(meta);

    row.appendChild(avatar);
    row.appendChild(wrap);
    return row;
  }

  function renderMessages() {
    const conv = state.activeConversation;
    const messages = conv && Array.isArray(conv.messages) ? conv.messages : [];

    els.messagesList.innerHTML = "";
    if (!messages.length) {
      els.welcomeScreen.classList.remove("hidden");
      els.messagesList.classList.add("hidden");
      return;
    }

    els.welcomeScreen.classList.add("hidden");
    els.messagesList.classList.remove("hidden");

    messages.forEach((msg) => {
      els.messagesList.appendChild(createMessageElement(msg));
    });
    scrollChatToBottom();
  }

  function setLoadingState(loading, modelName = "") {
    state.isSending = loading;
    els.sendBtn.disabled = loading;
    els.modelSelect.disabled = loading;
    els.newChatBtn.disabled = loading;
    els.clearChatBtn.disabled = loading;

    if (state.loadingTimerId) {
      clearInterval(state.loadingTimerId);
      state.loadingTimerId = null;
    }

    if (loading) {
      state.loadingStartTime = Date.now();
      const labelModel = modelName || (state.activeConversation ? state.activeConversation.model : "local model");
      els.loadingText.textContent = `Generating response with ${labelModel}… (0.0s)`;
      els.loadingIndicator.classList.remove("hidden");
      scrollChatToBottom();

      state.loadingTimerId = setInterval(() => {
        const elapsed = ((Date.now() - state.loadingStartTime) / 1000).toFixed(1);
        els.loadingText.textContent = `Generating response with ${labelModel}… (${elapsed}s)`;
      }, 200);
    } else {
      els.loadingIndicator.classList.add("hidden");
    }
  }

  async function refreshHealth() {
    try {
      const health = await apiRequest("/api/health");
      state.config = health;
      renderHealthStatus(health);
      renderPromptPresets();
    } catch (err) {
      els.ollamaStatusPill.classList.remove("status-checking", "status-online");
      els.ollamaStatusPill.classList.add("status-offline");
      els.ollamaStatusText.textContent = "Backend Unreachable";
      showBanner(err.message || "Could not reach the Flask backend server.", "error");
    }
  }

  async function refreshConversationList() {
    const data = await apiRequest("/api/conversations");
    state.conversations = data.conversations || [];
    renderConversationSidebar();
  }

  async function createNewConversation(options = {}) {
    hideBanner();
    const payload = {
      model: options.model || els.modelSelect.value || (state.config && state.config.default_model),
      prompt_id: options.prompt_id || (state.config && state.config.default_prompt_id) || "general",
    };
    const data = await apiRequest("/api/conversations", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    state.activeConversation = data.conversation;
    await refreshConversationList();
    syncActiveConversationControls();
    renderMessages();
    els.messageInput.focus();
  }

  async function selectConversation(conversationId) {
    hideBanner();
    try {
      const data = await apiRequest(`/api/conversations/${encodeURIComponent(conversationId)}`);
      state.activeConversation = data.conversation;
      syncActiveConversationControls();
      renderConversationSidebar();
      renderMessages();
    } catch (err) {
      showBanner(err.message, "error");
    }
  }

  async function handleClearChat() {
    if (!state.activeConversation || state.isSending) return;
    hideBanner();
    try {
      const data = await apiRequest(
        `/api/conversations/${encodeURIComponent(state.activeConversation.id)}/clear`,
        { method: "POST" }
      );
      state.activeConversation = data.conversation;
      await refreshConversationList();
      renderMessages();
      showBanner("Conversation history cleared.", "info");
      setTimeout(hideBanner, 2500);
    } catch (err) {
      showBanner(err.message, "error");
    }
  }

  async function handleDeleteConversation(conversationId) {
    if (state.isSending) return;
    hideBanner();
    try {
      await apiRequest(`/api/conversations/${encodeURIComponent(conversationId)}`, {
        method: "DELETE",
      });
      await refreshConversationList();

      if (state.activeConversation && state.activeConversation.id === conversationId) {
        if (state.conversations.length > 0) {
          await selectConversation(state.conversations[0].id);
        } else {
          await createNewConversation();
        }
      }
    } catch (err) {
      showBanner(err.message, "error");
    }
  }

  async function handleModelChange() {
    const newModel = els.modelSelect.value;
    if (!state.activeConversation) return;
    hideBanner();
    try {
      const data = await apiRequest(
        `/api/conversations/${encodeURIComponent(state.activeConversation.id)}`,
        {
          method: "PATCH",
          body: JSON.stringify({ model: newModel }),
        }
      );
      state.activeConversation = data.conversation;
      await refreshConversationList();
    } catch (err) {
      showBanner(err.message, "error");
    }
  }

  async function handleApplySystemPrompt() {
    if (!state.activeConversation) return;
    const rawPrompt = els.systemPromptInput.value.trim();
    if (!rawPrompt) {
      showBanner("System prompt cannot be empty. Enter instructions or choose a preset.", "error");
      return;
    }
    if (rawPrompt.length > state.maxPromptLength) {
      showBanner(`System prompt must be under ${state.maxPromptLength.toLocaleString()} characters.`, "error");
      return;
    }

    hideBanner();
    const selectedPreset = els.systemPromptInput.dataset.selectedPreset || "custom";

    try {
      const data = await apiRequest(
        `/api/conversations/${encodeURIComponent(state.activeConversation.id)}`,
        {
          method: "PATCH",
          body: JSON.stringify({
            prompt_id: selectedPreset,
            system_prompt: rawPrompt,
          }),
        }
      );
      state.activeConversation = data.conversation;
      syncActiveConversationControls();
      await refreshConversationList();
      showBanner(`System prompt updated (${getPromptDisplayName(state.activeConversation.prompt_id)}).`, "info");
      setTimeout(hideBanner, 2500);
    } catch (err) {
      showBanner(err.message, "error");
    }
  }

  function handleResetSystemPrompt() {
    if (!state.activeConversation) return;
    const preset = getPromptPresetById(state.activeConversation.prompt_id) || getPromptPresetById("general");
    if (preset) {
      els.systemPromptInput.value = preset.prompt;
      els.systemPromptInput.dataset.selectedPreset = preset.id;
      updatePromptCharCount();
      renderPromptPresets();
    }
  }

  async function handleSendMessage(rawText) {
    if (state.isSending) return;
    hideBanner();

    const trimmed = (rawText || "").trim();
    if (!trimmed) {
      showBanner("Please enter a message before sending.", "error");
      els.messageInput.focus();
      return;
    }

    if (trimmed.length > state.maxMessageLength) {
      showBanner(
        `Message is too long (${trimmed.length.toLocaleString()} chars). Maximum is ${state.maxMessageLength.toLocaleString()} characters.`,
        "error"
      );
      return;
    }

    if (!state.activeConversation) {
      await createNewConversation();
    }

    const activeConv = state.activeConversation;
    const selectedModel = els.modelSelect.value || activeConv.model;

    const tempUserMsg = {
      role: "user",
      content: trimmed,
      timestamp: new Date().toISOString(),
    };
    const previousMessages = Array.isArray(activeConv.messages) ? [...activeConv.messages] : [];
    activeConv.messages = [...previousMessages, tempUserMsg];
    renderMessages();

    els.messageInput.value = "";
    autoResizeInput();
    updateMessageCharCount();
    setLoadingState(true, selectedModel);

    try {
      const data = await apiRequest("/api/chat", {
        method: "POST",
        body: JSON.stringify({
          conversation_id: activeConv.id,
          message: trimmed,
          model: selectedModel,
        }),
      });

      activeConv.title = data.conversation.title;
      activeConv.model = data.conversation.model;
      activeConv.updated_at = data.conversation.updated_at;
      activeConv.messages = [...previousMessages, data.user_message, data.assistant_message];

      renderMessages();
      await refreshConversationList();
    } catch (err) {

      activeConv.messages = previousMessages;
      renderMessages();
      els.messageInput.value = trimmed;
      autoResizeInput();
      updateMessageCharCount();
      showBanner(err.message || "Failed to generate response from local Ollama.", "error");

      if (err.code === "ollama_unavailable") {
        refreshHealth();
      }
    } finally {
      setLoadingState(false);
      els.messageInput.focus();
    }
  }

  function bindEvents() {
    els.openSidebarBtn.addEventListener("click", openMobileSidebar);
    els.closeSidebarBtn.addEventListener("click", closeMobileSidebar);
    els.sidebarBackdrop.addEventListener("click", closeMobileSidebar);

    els.newChatBtn.addEventListener("click", () => {
      if (!state.isSending) {
        createNewConversation();
        closeMobileSidebar();
      }
    });

    els.clearChatBtn.addEventListener("click", handleClearChat);
    els.refreshStatusBtn.addEventListener("click", refreshHealth);
    els.modelSelect.addEventListener("change", handleModelChange);

    els.togglePromptBtn.addEventListener("click", () => {
      const isHidden = els.promptPanel.classList.toggle("hidden");
      els.togglePromptBtn.setAttribute("aria-expanded", String(!isHidden));
    });

    els.closePromptBtn.addEventListener("click", () => {
      els.promptPanel.classList.add("hidden");
      els.togglePromptBtn.setAttribute("aria-expanded", "false");
    });

    els.systemPromptInput.addEventListener("input", updatePromptCharCount);
    els.applyPromptBtn.addEventListener("click", handleApplySystemPrompt);
    els.resetPromptBtn.addEventListener("click", handleResetSystemPrompt);
    els.dismissErrorBtn.addEventListener("click", hideBanner);

    document.querySelectorAll(".starter-card").forEach((card) => {
      card.addEventListener("click", () => {
        const promptText = card.getAttribute("data-prompt");
        if (promptText) {
          handleSendMessage(promptText);
        }
      });
    });

    els.messageInput.addEventListener("input", () => {
      autoResizeInput();
      updateMessageCharCount();
    });

    els.messageInput.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" && !ev.shiftKey) {
        ev.preventDefault();
        handleSendMessage(els.messageInput.value);
      }
    });

    els.chatForm.addEventListener("submit", (ev) => {
      ev.preventDefault();
      handleSendMessage(els.messageInput.value);
    });
  }

  async function init() {
    bindEvents();
    await refreshHealth();
    try {
      await refreshConversationList();
      if (state.conversations.length > 0) {
        await selectConversation(state.conversations[0].id);
      } else {
        await createNewConversation();
      }
    } catch (err) {
      showBanner(err.message || "Failed to initialize chatbot session.", "error");
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
