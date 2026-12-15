/* ASTRA API adapter — the website and API share one origin in production. */
(() => {
  const API_BASE = window.ASTRA_API_BASE || "";
  function errorMessage(detail, fallback) {
    if (typeof detail === "string" && detail.trim()) return detail;
    if (detail && typeof detail === "object") {
      if (typeof detail.message === "string" && detail.message.trim()) return detail.message;
      if (typeof detail.detail === "string" && detail.detail.trim()) return detail.detail;
      if (typeof detail.error === "string" && detail.error.trim()) return detail.error;
      if (typeof detail.diagnostic === "string" && detail.diagnostic.trim()) return detail.diagnostic;
    }
    return fallback;
  }

  async function request(path, options = {}) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), path === "/chat" ? 45000 : 18000);
    try {
      const response = await fetch(`${API_BASE}${path}`, {
        ...options, signal: controller.signal,
        headers: { "Content-Type": "application/json", ...(options.headers || {}) }
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(errorMessage(data.detail ?? data.error, `Backend returned ${response.status}`));
      return data;
    } catch (error) {
      if (error.name === "AbortError") throw new Error("The ASTRA service took too long to respond. Please try again.");
      if (error instanceof TypeError) throw new Error("Cannot reach the ASTRA service. Check your internet connection and try again.");
      throw error;
    } finally { clearTimeout(timeout); }
  }
  window.ASTRA_API = {
    async discoveries(source = "all", limit = 12, page = 1, feed = false, interests = []) {
      const topics = interests.map(value => encodeURIComponent(value)).join(",");
      return request(`/discover?source=${encodeURIComponent(source)}&limit=${limit}&page=${page}&feed=${feed}&interests=${topics}`);
    },
    async investigate(question, conversationHistory = []) {
      return request("/chat", {
        method: "POST",
        body: JSON.stringify({
          question,
          conversation_history: conversationHistory.slice(-12).map(message => ({
            role: message.role,
            content: String(message.content || "").slice(0, 4000)
          }))
        })
      });
    },
    async events(forceRefresh = false) {
      return request(`/events${forceRefresh ? "?refresh=true" : ""}`);
    }
  };
})();
