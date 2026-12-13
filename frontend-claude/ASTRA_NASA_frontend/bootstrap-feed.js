(() => {
  const API_BASE = window.ASTRA_API_BASE || "http://127.0.0.1:8000";

  async function request(path, options = {}) {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 20000);
    try {
      const response = await fetch(API_BASE + path, {
        ...options,
        signal: controller.signal,
        headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || ("Discovery service returned " + response.status + "."));
      return data;
    } catch (error) {
      if (error.name === "AbortError") throw new Error("The initial discovery sync timed out.");
      throw error;
    } finally {
      window.clearTimeout(timeout);
    }
  }

  window.ASTRA_FEED_BOOTSTRAP = (async () => {
    const page = await request("/discover/feed?limit=1");
    if (page.total === 0) await request("/discover/refresh", { method: "POST" });
    return true;
  })();

  window.ASTRA_FEED_BOOTSTRAP
    .catch(error => {
      console.warn("ASTRA discovery bootstrap did not complete:", error.message);
      return false;
    })
    .finally(() => window.dispatchEvent(new Event("astra-feed-ready")));
})();
