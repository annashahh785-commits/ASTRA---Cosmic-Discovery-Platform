/* ASTRA API adapter — the website and API share one origin in production. */
(() => {
  const API_BASE = window.ASTRA_API_BASE || "";
  let chatSocket = null;
  let chatSocketPromise = null;
  let pendingChatResponse = null;

  async function request(path, options = {}) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 18000);
    try {
      const response = await fetch(`${API_BASE}${path}`, {
        ...options, signal: controller.signal,
        headers: { "Content-Type": "application/json", ...(options.headers || {}) }
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Backend returned ${response.status}`);
      return data;
    } catch (error) {
      if (error.name === "AbortError") throw new Error("The ASTRA service took too long to respond. Please try again.");
      if (error instanceof TypeError) throw new Error("Cannot reach the ASTRA service. Check your internet connection and try again.");
      throw error;
    } finally { clearTimeout(timeout); }
  }

  function websocketUnavailable(message) {
    const error = new Error(message || "ASTRA WebSocket is unavailable.");
    error.code = "WEBSOCKET_UNAVAILABLE";
    return error;
  }

  function getChatSocket() {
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

      const responseTimeout = setTimeout(() => {
        pendingChatResponse = null;
        reject(new Error("ASTRA took too long to respond. Please try again."));
      }, 60000);

      pendingChatResponse = {
        resolve: data => { clearTimeout(responseTimeout); resolve(data); },
        reject: error => { clearTimeout(responseTimeout); reject(error); }
      };

      try {
        socket.send(JSON.stringify({ question }));
      } catch (error) {
        clearTimeout(responseTimeout);
        pendingChatResponse = null;
        reject(error);
      }
    });
  }

  window.ASTRA_API = {
    async discoveries(source = "all", limit = 12) {
      return request(`/discover?source=${encodeURIComponent(source)}&limit=${limit}`);
    },
    async investigate(question) {
      try {
        return await investigateRealtime(question);
      } catch (error) {
        // Vercel serverless deployments may not support persistent WebSockets.
        // Keep the existing HTTP chat as a safe fallback when the WS handshake
        // itself is unavailable; do not retry after a message was sent.
        if (error.code === "WEBSOCKET_UNAVAILABLE") {
          return request("/chat", { method: "POST", body: JSON.stringify({ question }) });
        }
        throw error;
      }
    },
    async events(forceRefresh = false) {
      return request(`/events${forceRefresh ? "?refresh=true" : ""}`);
    }
  };
})();
