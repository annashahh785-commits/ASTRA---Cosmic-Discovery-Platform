// Public frontend configuration. Never place API keys or Hugging Face tokens here.
window.ASTRA_CONFIG = Object.freeze({
  // Set this to the deployed FastAPI origin, without a trailing slash.
  // Leave empty for local development (http://127.0.0.1:8000).
  apiBase: "",
  // Set this to the public Space host, e.g. https://your-name-astra-astronaut-studio.hf.space
  astronautStudioUrl: ""
});

if (window.ASTRA_CONFIG.apiBase) {
  window.ASTRA_API_BASE = window.ASTRA_CONFIG.apiBase.replace(/\/$/, "");
}
