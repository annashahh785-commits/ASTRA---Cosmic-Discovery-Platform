/* ASTRA API adapter — all backend URLs are centralised in config.js. */
(() => {
  function apiBase() {
    return (window.ASTRA_API_BASE || "http://127.0.0.1:8000").replace(/\/$/, "");
  }

  async function request(path, options = {}) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 18000);
    try {
      const response = await fetch(apiBase() + path, {
        ...options,
        signal: controller.signal,
        headers: { "Content-Type": "application/json", ...(options.headers || {}) }
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Backend returned ${response.status}`);
      return data;
    } catch (error) {
      if (error.name === "AbortError") throw new Error("The backend took too long to respond. Please try again.");
      if (error instanceof TypeError) throw new Error("Cannot reach ASTRA's backend. Check the configured API address.");
      throw error;
    } finally {
      clearTimeout(timeout);
    }
  }

  window.ASTRA_API = {
    async discoveries(source = "all", limit = 12) {
      const params = new URLSearchParams({ source, limit: String(limit) });
      const page = await request(`/discover/feed?${params}`);
      return page.items || [];
    },
    async investigate(question) {
      return request("/chat", { method: "POST", body: JSON.stringify({ question }) });
    }
  };
})();
