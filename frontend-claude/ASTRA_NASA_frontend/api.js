/* ASTRA API adapter — the website and API share one origin in production. */
(() => {
  // A separately hosted backend must use its own HTTPS origin. Never
  // silently fall back to this Vercel origin: that would reconnect the UI
  // to API/serverless routes hosted alongside the frontend.
  const API_BASE = (() => {
    const configured = window.ASTRA_API_BASE;
    if (typeof configured !== "string" || !configured.trim()) return "";
    try {
      const candidate = new URL(configured);
      const localDevelopment =
        (candidate.hostname === "localhost" || candidate.hostname === "127.0.0.1") &&
        candidate.protocol === "http:";
      if (candidate.protocol !== "https:" && !localDevelopment) return "";
      if (candidate.username || candidate.password || candidate.search || candidate.hash) return "";
      if (candidate.origin === window.location.origin) return "";
      return candidate.origin;
    } catch {
      return "";
    }
  })();
  let chatSocket = null;
  let chatSocketPromise = null;
  let pendingChatResponse = null;

  function backendUnavailable() {
    const error = new Error("ASTRA's frontend is online, but its backend has not been connected yet. AI investigations, live discoveries, sky events and account services will return when the backend is deployed separately.");
    error.code = "BACKEND_NOT_CONFIGURED";
    return error;
  }

  async function request(path, options = {}) {
    if (!API_BASE) throw backendUnavailable();
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 18000);
    try {
      const response = await fetch(`${API_BASE}${path}`, {
        ...options, signal: controller.signal, credentials: "include",
        headers: { "Content-Type": "application/json", ...(options.headers || {}) }
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        const error = new Error(data.detail || `Backend returned ${response.status}`);
        error.status = response.status;
        throw error;
      }
      return data;
    } catch (error) {
      if (error.name === "AbortError") throw new Error("The ASTRA service took too long to respond. Please try again.");
      if (error instanceof TypeError) throw new Error("Cannot reach the ASTRA service. Check your internet connection and try again.");
      throw error;
    } finally { clearTimeout(timeout); }
  }

  function readCookie(name) {
    const prefix = `${name}=`;
    const entry = document.cookie.split("; ").find(item => item.startsWith(prefix));
    return entry ? decodeURIComponent(entry.slice(prefix.length)) : "";
  }

  function websocketUnavailable(message) {
    const error = new Error(message || "ASTRA WebSocket is unavailable.");
    error.code = "WEBSOCKET_UNAVAILABLE";
    return error;
  }

  function getChatSocket() {
    // Never fall back to this page's origin: that could reconnect to a backend
    // still deployed on the frontend host. A separately configured API origin
    // is required before opening any WebSocket.
    if (!API_BASE) return Promise.reject(backendUnavailable());
    if (chatSocket && chatSocket.readyState === WebSocket.OPEN) {
      return Promise.resolve(chatSocket);
    }
    if (chatSocketPromise) return chatSocketPromise;

    chatSocketPromise = new Promise((resolve, reject) => {
      let socket;
      try {
        const base = new URL(API_BASE || window.location.origin, window.location.origin);
        const url = new URL("/ws/chat", base);
        url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
        socket = new WebSocket(url.toString());
      } catch (error) {
        reject(websocketUnavailable(error.message));
        return;
      }

      const connectionTimeout = setTimeout(() => {
        socket.close();
        reject(websocketUnavailable("ASTRA WebSocket connection timed out."));
      }, 5000);

      socket.onopen = () => {
        clearTimeout(connectionTimeout);
        chatSocket = socket;
        resolve(socket);
      };

      socket.onerror = () => {
        clearTimeout(connectionTimeout);
        if (socket.readyState !== WebSocket.OPEN) {
          reject(websocketUnavailable("ASTRA WebSocket could not be reached."));
        }
      };

      socket.onmessage = event => {
        let message;
        try {
          message = JSON.parse(event.data);
        } catch {
          if (pendingChatResponse) {
            pendingChatResponse.reject(new Error("ASTRA returned an invalid WebSocket response."));
            pendingChatResponse = null;
          }
          return;
        }

        if (!pendingChatResponse) return;
        if (message.request_id && message.request_id !== pendingChatResponse.id) return;
        const pending = pendingChatResponse;
        pendingChatResponse = null;

        if (message.type === "response") {
          pending.resolve(message.data);
        } else {
          pending.reject(new Error(message.message || "ASTRA could not process that message."));
        }
      };

      socket.onclose = () => {
        clearTimeout(connectionTimeout);
        if (chatSocket === socket) chatSocket = null;
        if (pendingChatResponse) {
          pendingChatResponse.reject(new Error("The ASTRA real-time connection closed before a response arrived."));
          pendingChatResponse = null;
        }
      };
    }).finally(() => {
      chatSocketPromise = null;
    });

    return chatSocketPromise;
  }

  async function investigateRealtime(question) {
    const socket = await getChatSocket();

    return new Promise((resolve, reject) => {
      if (pendingChatResponse) {
        reject(new Error("ASTRA is already processing a question. Please wait."));
        return;
      }

      const requestId = (window.crypto && typeof window.crypto.randomUUID === "function")
        ? window.crypto.randomUUID()
        : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
      const responseTimeout = setTimeout(() => {
        if (pendingChatResponse?.id === requestId) pendingChatResponse = null;
        reject(new Error("ASTRA took too long to respond. Please try again."));
      }, 60000);

      pendingChatResponse = {
        id: requestId,
        resolve: data => { clearTimeout(responseTimeout); resolve(data); },
        reject: error => { clearTimeout(responseTimeout); reject(error); }
      };

      try {
        const payload = { request_id: requestId, question };
        if (currentConversationId) payload.conversation_id = currentConversationId;
        socket.send(JSON.stringify(payload));
      } catch (error) {
        clearTimeout(responseTimeout);
        pendingChatResponse = null;
        reject(error);
      }
    });
  }

  let currentConversationId = null;

  async function withCsrf(path, method = "POST", body) {
    const csrfToken = readCookie("astra_csrf") || (await request("/auth/csrf")).csrf_token;
    const options = { method, headers: { "X-CSRF-Token": csrfToken } };
    if (body !== undefined) options.body = JSON.stringify(body);
    return request(path, options);
  }

  window.ASTRA_API = {
    isConfigured: Boolean(API_BASE),
    startNewConversation() {
      currentConversationId = null;
    },
    async discoveries(source = "all", limit = 12) {
      return request(`/discover?source=${encodeURIComponent(source)}&limit=${limit}`);
    },
    async investigate(question) {
      if (!API_BASE) throw backendUnavailable();
      const csrfToken = readCookie("astra_csrf");
      try {
        const result = await investigateRealtime(question);
        if (result.conversation_id) currentConversationId = result.conversation_id;
        return result;
      } catch (error) {
        // Only a failed WebSocket handshake is safe to retry over HTTP. Once a
        // message has been sent, retrying could duplicate an AI response/turn.
        if (error.code !== "WEBSOCKET_UNAVAILABLE") throw error;
        if (csrfToken) {
          const body = { question };
          if (currentConversationId) body.conversation_id = currentConversationId;
          let result;
          try {
            result = await request("/chat", {
              method: "POST",
              headers: { "X-CSRF-Token": csrfToken },
              body: JSON.stringify(body)
            });
          } catch (httpError) {
            if (httpError.status !== 404 || !currentConversationId) throw httpError;
            currentConversationId = null;
            result = await request("/chat", {
              method: "POST",
              headers: { "X-CSRF-Token": csrfToken },
              body: JSON.stringify({ question })
            });
          }
          if (result.conversation_id) currentConversationId = result.conversation_id;
          return result;
        }
        return request("/chat", { method: "POST", body: JSON.stringify({ question }) });
      }
    },
    async csrf() {
      const existing = readCookie("astra_csrf");
      if (existing) return { csrf_token: existing };
      return request("/auth/csrf");
    },
    async register(payload) {
      return withCsrf("/auth/register", "POST", payload);
    },
    async login(payload) {
      return withCsrf("/auth/login", "POST", payload);
    },
    async me() {
      return request("/auth/me");
    },
    async logout() {
      const result = await withCsrf("/auth/logout", "POST");
      if (chatSocket) chatSocket.close(1000, "Signed out.");
      chatSocket = null;
      currentConversationId = null;
      return result;
    },
    async requestPasswordReset(email) {
      return withCsrf("/auth/password-reset/request", "POST", { email });
    },
    async saveDiscovery(payload) {
      return withCsrf("/account/discoveries", "POST", payload);
    },
    async saveEvent(payload) {
      return withCsrf("/account/events", "POST", payload);
    },
    async savedDiscoveries() {
      return request("/account/discoveries");
    },
    async savedEvents() {
      return request("/account/events");
    },
    async conversations() {
      return request("/account/conversations");
    },
    async notifications(unreadOnly = false) {
      return request(`/account/notifications?unread_only=${unreadOnly ? "true" : "false"}&limit=50`);
    },
    async markNotificationRead(id) {
      return withCsrf(`/account/notifications/${encodeURIComponent(id)}/read`, "POST");
    },
    async markAllNotificationsRead() {
      return withCsrf("/account/notifications/read-all", "POST");
    },
    async conversation(id) {
      return request(`/account/conversations/${encodeURIComponent(id)}`);
    },
    async removeSavedDiscovery(id) {
      return withCsrf(`/account/discoveries/${encodeURIComponent(id)}`, "DELETE");
    },
    async removeSavedEvent(id) {
      return withCsrf(`/account/events/${encodeURIComponent(id)}`, "DELETE");
    },
    async removeConversation(id) {
      return withCsrf(`/account/conversations/${encodeURIComponent(id)}`, "DELETE");
    },
    async preferences() {
      return request("/account/preferences");
    },
    async updatePreferences(settings) {
      return withCsrf("/account/preferences", "PUT", { settings });
    },
    async exportAccount() {
      return request("/account/privacy/export");
    },
    async deleteAccount(payload) {
      return withCsrf("/account/delete", "POST", payload);
    },
    async events(forceRefresh = false) {
      return request(`/events${forceRefresh ? "?refresh=true" : ""}`);
    }
  };
})();
