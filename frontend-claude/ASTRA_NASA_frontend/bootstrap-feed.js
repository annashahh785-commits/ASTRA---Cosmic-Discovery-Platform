(() => {
  const API_BASE = window.ASTRA_API_BASE || "http://127.0.0.1:8000";
  window.ASTRA_FEED_BOOTSTRAP = (async () => {
    const response = await fetch(`${API_BASE}/discover/feed?limit=1`);
    if (!response.ok) return;
    const page = await response.json();
    if (page.total === 0) {
      const refresh = await fetch(`${API_BASE}/discover/refresh`, {method:"POST"});
      if (!refresh.ok) {
        const error = await refresh.json().catch(() => ({}));
        throw new Error(error.detail || "Initial discovery synchronization failed.");
      }
    }
  })();
  window.ASTRA_FEED_BOOTSTRAP.finally(() => {
    window.dispatchEvent(new Event("astra-feed-ready"));
  });
})();
