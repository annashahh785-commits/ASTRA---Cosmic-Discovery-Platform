(() => {
  const API_BASE = window.ASTRA_API_BASE || "http://127.0.0.1:8000";
  const CLIENT_KEY = "astra.discovery.browser-id";
  let clientId = localStorage.getItem(CLIENT_KEY);
  if (!clientId) {
    clientId = "browser-" + (crypto.randomUUID ? crypto.randomUUID() : Math.random().toString(36).slice(2) + Date.now());
    localStorage.setItem(CLIENT_KEY, clientId);
  }

  const state = { source: "all", offset: 0, limit: 12, loading: false, hasMore: false };
  const root = document.querySelector("#discoveries");
  const status = document.querySelector("#discover-status");
  if (!root) return;

  const style = document.createElement("style");
  style.textContent = `
    .feed-toolbar{display:flex;gap:12px;justify-content:flex-end;align-items:center;margin:0 0 20px;flex-wrap:wrap}
    .feed-action{border:1px solid rgba(135,170,255,.35);background:rgba(27,42,76,.55);color:#eaf1ff;padding:10px 16px;border-radius:3px;cursor:pointer;font:500 12px 'IBM Plex Mono',monospace;letter-spacing:.06em}
    .feed-action:disabled{opacity:.55;cursor:wait}
    .discovery-card{position:relative}
    .discovery-like{display:flex;align-items:center;gap:8px;margin-top:18px;border:1px solid rgba(135,170,255,.3);background:transparent;color:#cbd8f5;padding:8px 12px;cursor:pointer;font:12px 'IBM Plex Mono',monospace}
    .discovery-like[aria-pressed="true"]{color:#ff8fc1;border-color:#ff8fc1}
    .discovery-like:disabled{opacity:.5;cursor:wait}
    .feed-empty{padding:30px;border:1px solid rgba(135,170,255,.2);color:#aebbd7}
  `;
  document.head.appendChild(style);

  const toolbar = document.createElement("div");
  toolbar.className = "feed-toolbar";
  toolbar.innerHTML = '<button class="feed-action" id="feed-refresh">↻ REFRESH DISCOVERIES</button><button class="feed-action" id="feed-more" hidden>LOAD MORE ↓</button>';
  root.parentElement.insertBefore(toolbar, root);

  const escapeHtml = value => String(value ?? "").replace(/[&<>"']/g, ch => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  }[ch]));

  function card(item) {
    const image = item.image_url && /^https:\/\//i.test(item.image_url) ? item.image_url : "";
    const sourceUrl = item.source_url && /^https:\/\//i.test(item.source_url) ? item.source_url : "";
    const preview = String(item.description || "").slice(0, 190);
    return `
      <article class="discovery-card">
        <div class="discovery-image" style="background-image:url('${escapeHtml(image).replace(/['()]/g, "")}')"></div>
        <div class="discovery-copy">
          <div class="discovery-meta"><span>${escapeHtml(item.source)}</span><span>${escapeHtml(item.date || "DATE UNAVAILABLE")}</span></div>
          <h3>${escapeHtml(item.title)}</h3>
          <p>${escapeHtml(preview)}${String(item.description || "").length > 190 ? "…" : ""}</p>
          ${sourceUrl ? `<a href="${escapeHtml(sourceUrl)}" target="_blank" rel="noopener noreferrer">READ ORIGINAL SOURCE ↗</a>` : ""}
          <button class="discovery-like" data-discovery-id="${escapeHtml(item.id)}" aria-pressed="${item.liked ? "true" : "false"}">
            ${item.liked ? "♥" : "♡"} <span>${item.like_count || 0}</span> <span>LIKE</span>
          </button>
        </div>
      </article>`;
  }

  async function load({append = false} = {}) {
    if (state.loading) return;
    state.loading = true;
    const refreshButton = document.querySelector("#feed-refresh");
    const moreButton = document.querySelector("#feed-more");
    refreshButton.disabled = true;
    moreButton.disabled = true;
    if (!append) {
      state.offset = 0;
      root.innerHTML = '<div class="loading-state">Updating the astronomical archive…</div>';
    }
    try {
      const params = new URLSearchParams({
        source: state.source, limit: String(state.limit), offset: String(state.offset), client_id: clientId
      });
      const response = await fetch(`${API_BASE}/discover/feed?${params}`);
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || `Feed request failed (${response.status})`);
      const items = payload.items || [];
      if (!append) root.innerHTML = "";
      if (items.length) root.insertAdjacentHTML("beforeend", items.map(card).join(""));
      if (!items.length && !append) root.innerHTML = '<div class="feed-empty">No discoveries are available yet. Try refreshing shortly.</div>';
      state.offset += items.length;
      state.hasMore = Boolean(payload.has_more);
      moreButton.hidden = !state.hasMore;
      status.textContent = `${payload.total} discoveries in the archive · showing ${state.offset}`;
    } catch (error) {
      if (!append) root.innerHTML = `<div class="feed-empty">${escapeHtml(error.message)}</div>`;
      status.textContent = "Discovery feed could not be loaded.";
    } finally {
      state.loading = false;
      refreshButton.disabled = false;
      moreButton.disabled = false;
    }
  }

  async function refresh() {
    const button = document.querySelector("#feed-refresh");
    button.disabled = true;
    button.textContent = "REFRESHING…";
    try {
      const response = await fetch(`${API_BASE}/discover/refresh`, {method:"POST"});
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Refresh failed");
      await load();
      status.textContent = `Feed refreshed · ${payload.fetched} fetched · ${payload.inserted} new · ${payload.updated} updated`;
    } catch (error) {
      status.textContent = escapeHtml(error.message);
    } finally {
      button.disabled = false;
      button.textContent = "↻ REFRESH DISCOVERIES";
    }
  }

  document.addEventListener("click", event => {
    const filter = event.target.closest("[data-source]");
    if (filter) {
      event.preventDefault();
      event.stopImmediatePropagation();
      state.source = filter.dataset.source || "all";
      document.querySelectorAll(".filter").forEach(button => button.classList.toggle("active", button === filter));
      load();
      return;
    }
    const like = event.target.closest(".discovery-like");
    if (like) {
      const id = like.dataset.discoveryId;
      const liked = like.getAttribute("aria-pressed") === "true";
      like.disabled = true;
      fetch(`${API_BASE}/discover/${encodeURIComponent(id)}/like`, {
        method: liked ? "DELETE" : "PUT",
        headers: {"Content-Type":"application/json"},
        body: JSON.stringify({client_id:clientId})
      }).then(async response => {
        const result = await response.json();
        if (!response.ok) throw new Error(result.detail || "Could not update like");
        like.setAttribute("aria-pressed", String(result.liked));
        like.innerHTML = `${result.liked ? "♥" : "♡"} <span>${result.like_count}</span> <span>LIKE</span>`;
      }).catch(error => { status.textContent = escapeHtml(error.message); })
        .finally(() => { like.disabled = false; });
    }
  }, true);

  window.ASTRA_DISCOVERY_FEED = { load: () => load() };

  document.querySelector("#feed-refresh").addEventListener("click", refresh);
  document.querySelector("#feed-more").addEventListener("click", () => load({append:true}));
  Promise.resolve(window.ASTRA_FEED_BOOTSTRAP).catch(() => {}).finally(() => load());
})();