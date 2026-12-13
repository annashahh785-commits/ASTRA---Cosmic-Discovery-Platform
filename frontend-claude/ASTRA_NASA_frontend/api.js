/* ASTRA API adapter — the website and API share one origin in production. */
(() => {
  const API_BASE = window.ASTRA_API_BASE || "";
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
  window.ASTRA_API = {
    async discoveries(source = "all", limit = 12) {
      return request(`/discover?source=${encodeURIComponent(source)}&limit=${limit}`);
    },
    async investigate(question) {
      return request("/chat", { method: "POST", body: JSON.stringify({ question }) });
    },
    async events(forceRefresh = false) {
      return request(`/events${forceRefresh ? "?refresh=true" : ""}`);
    }
  };
})();
