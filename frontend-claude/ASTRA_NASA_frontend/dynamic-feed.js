(() => {
  const API_BASE = window.ASTRA_API_BASE || "http://127.0.0.1:8000";
  const CLIENT_KEY = "astra.discovery.browser-id";
  const root = document.querySelector("#discoveries");
  if (!root || !root.parentElement) return;

  function createClientId() {
    try {
      const existing = window.localStorage.getItem(CLIENT_KEY);
      if (existing && /^browser-[a-zA-Z0-9-]{8,56}$/.test(existing)) return existing;
      const randomPart = window.crypto && window.crypto.randomUUID
        ? window.crypto.randomUUID()
        : Math.random().toString(36).slice(2) + Date.now().toString(36);
      const value = ("browser-" + randomPart).slice(0, 64);
      window.localStorage.setItem(CLIENT_KEY, value);
      return value;
    } catch {
      return ("browser-" + Math.random().toString(36).slice(2) + Date.now().toString(36)).slice(0, 64);
    }
  }

  const clientId = createClientId();
  const state = { source: "all", offset: 0, limit: 12, loading: false, hasMore: false };
  const status = document.querySelector("#discover-status");
  const home = document.querySelector("#home-discoveries");

  async function requestJson(path, options = {}) {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 20000);
    try {
      const response = await fetch(API_BASE + path, {
        ...options,
        signal: controller.signal,
        headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || ("Discovery service returned " + response.status + "."));
      return payload;
    } catch (error) {
      if (error.name === "AbortError") throw new Error("The discovery service took too long to respond. Please try again.");
      if (error instanceof TypeError) throw new Error("Cannot reach ASTRA's discovery service. Check the configured API address.");
      throw error;
    } finally {
      window.clearTimeout(timeout);
    }
  }

  const style = document.createElement("style");
  style.textContent = [
    ".feed-toolbar{display:flex;gap:12px;justify-content:flex-end;align-items:center;margin:0 0 20px;flex-wrap:wrap}",
    ".feed-action{border:1px solid rgba(135,170,255,.35);background:rgba(27,42,76,.55);color:#eaf1ff;padding:10px 16px;border-radius:3px;cursor:pointer;font:500 12px 'IBM Plex Mono',monospace;letter-spacing:.06em}",
    ".feed-action:disabled{opacity:.55;cursor:wait}",
    ".discovery-card{position:relative}",
    ".discovery-like{display:flex;align-items:center;gap:8px;margin-top:18px;border:1px solid rgba(135,170,255,.3);background:transparent;color:#cbd8f5;padding:8px 12px;cursor:pointer;font:12px 'IBM Plex Mono',monospace}",
    ".discovery-like[aria-pressed=true]{color:#ff8fc1;border-color:#ff8fc1}",
    ".discovery-like:disabled{opacity:.5;cursor:wait}",
    ".feed-empty{padding:30px;border:1px solid rgba(135,170,255,.2);color:#aebbd7}"
  ].join("");
  document.head.appendChild(style);

  const toolbar = document.createElement("div");
  toolbar.className = "feed-toolbar";
  toolbar.innerHTML = '<button class="feed-action" id="feed-refresh" type="button">↻ REFRESH DISCOVERIES</button><button class="feed-action" id="feed-more" type="button" hidden>LOAD MORE ↓</button>';
  root.parentElement.insertBefore(toolbar, root);

  const refreshButton = toolbar.querySelector("#feed-refresh");
  const moreButton = toolbar.querySelector("#feed-more");
  const escapeHtml = value => String(value ?? "").replace(/[&<>"']/g, ch => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  }[ch]));

  function safeHttpUrl(value) {
    try {
      const url = new URL(value);
      return url.protocol === "https:" || url.protocol === "http:" ? url.href : "";
    } catch {
      return "";
    }
  }

  function card(item, withLike = true) {
    const image = safeHttpUrl(item.image_url);
    const sourceUrl = safeHttpUrl(item.source_url);
    const description = String(item.description || "");
    const preview = description.slice(0, 190);
    const likeMarkup = withLike
      ? '<button class="discovery-like" type="button" data-discovery-id="' + escapeHtml(item.id) +
        '" aria-pressed="' + (item.liked ? "true" : "false") + '">' +
        (item.liked ? "♥" : "♡") + ' <span>' + (Number(item.like_count) || 0) +
        '</span> <span>LIKE</span></button>'
      : "";
    const sourceMarkup = sourceUrl
      ? '<a href="' + escapeHtml(sourceUrl) + '" target="_blank" rel="noopener noreferrer">READ ORIGINAL SOURCE ↗</a>'
      : "";
    const creditMarkup = item.image_credit
      ? '<small class="discovery-credit">IMAGE CREDIT: ' + escapeHtml(item.image_credit) + '</small>'
      : "";
    const imageStyle = image ? ' style="background-image:url(&quot;' + escapeHtml(image).replace(/["\\\\]/g, "") + '&quot;)"' : "";
    return '<article class="discovery-card"><div class="discovery-image"' + imageStyle + '></div>' +
      '<div class="discovery-copy"><div class="discovery-meta"><span>' + escapeHtml(item.source) +
      '</span><span>' + escapeHtml(item.date || "DATE UNAVAILABLE") + '</span></div><h3>' +
      escapeHtml(item.title) + '</h3><p>' + escapeHtml(preview) +
      (description.length > 190 ? "…" : "") + '</p>' + creditMarkup + sourceMarkup + likeMarkup + '</div></article>';
  }

  function updateHome(items) {
    if (!home) return;
    home.innerHTML = items.length
      ? items.slice(0, 3).map(item => card(item, false)).join("")
      : '<div class="feed-empty">No recent discoveries are available.</div>';
  }

  async function load({ append = false } = {}) {
    if (state.loading || (append && !state.hasMore)) return false;
    state.loading = true;
    refreshButton.disabled = true;
    moreButton.disabled = true;
    if (!append) {
      state.offset = 0;
      root.setAttribute("aria-busy", "true");
      root.innerHTML = '<div class="loading-state">Updating the astronomical archive…</div>';
    }
    try {
      const params = new URLSearchParams({
        source: state.source,
        limit: String(state.limit),
        offset: String(state.offset),
        client_id: clientId,
      });
      const payload = await requestJson("/discover/feed?" + params);
      const items = Array.isArray(payload.items) ? payload.items : [];
      if (!append) root.innerHTML = "";
      if (items.length) root.insertAdjacentHTML("beforeend", items.map(item => card(item)).join(""));
      if (!items.length && !append) root.innerHTML = '<div class="feed-empty">No discoveries are available yet. Try refreshing shortly.</div>';
      state.offset += items.length;
      state.hasMore = Boolean(payload.has_more);
      moreButton.hidden = !state.hasMore;
      if (status) status.textContent = (Number(payload.total) || 0) + " discoveries in the archive · showing " + state.offset;
      if (!append && state.source === "all") updateHome(items);
      return true;
    } catch (error) {
      if (!append) root.innerHTML = '<div class="feed-empty">' + escapeHtml(error.message) + '</div>';
      if (status) status.textContent = error.message;
      return false;
    } finally {
      state.loading = false;
      root.removeAttribute("aria-busy");
      refreshButton.disabled = false;
      moreButton.disabled = false;
    }
  }

  async function refresh() {
    refreshButton.disabled = true;
    refreshButton.textContent = "REFRESHING…";
    try {
      const payload = await requestJson("/discover/refresh", { method: "POST" });
      const loaded = await load();
      if (status) {
        status.textContent = loaded
          ? "Feed refreshed · " + payload.fetched + " fetched · " + payload.inserted + " new · " + payload.updated + " updated"
          : "The feed refresh completed, but the updated archive could not be loaded.";
      }
    } catch (error) {
      if (status) status.textContent = error.message;
    } finally {
      refreshButton.disabled = false;
      refreshButton.textContent = "↻ REFRESH DISCOVERIES";
    }
  }

  document.addEventListener("click", event => {
    const target = event.target.closest?.("[data-source]");
    if (target) {
      event.preventDefault();
      event.stopImmediatePropagation();
      state.source = target.dataset.source || "all";
      document.querySelectorAll(".filter").forEach(button => button.classList.toggle("active", button === target));
      load();
      return;
    }

    const like = event.target.closest?.(".discovery-like");
    if (!like) return;
    event.preventDefault();
    const id = like.dataset.discoveryId;
    const liked = like.getAttribute("aria-pressed") === "true";
    like.disabled = true;
    requestJson("/discover/" + encodeURIComponent(id) + "/like", {
      method: liked ? "DELETE" : "PUT",
      body: JSON.stringify({ client_id: clientId }),
    }).then(result => {
      like.setAttribute("aria-pressed", String(result.liked));
      like.innerHTML = (result.liked ? "♥" : "♡") + " <span>" +
        (Number(result.like_count) || 0) + "</span> <span>LIKE</span>";
    }).catch(error => {
      if (status) status.textContent = error.message;
    }).finally(() => {
      like.disabled = false;
    });
  }, true);

  window.ASTRA_DISCOVERY_FEED = { load: () => load(), refresh };
  refreshButton.addEventListener("click", refresh);
  moreButton.addEventListener("click", () => load({ append: true }));
  Promise.resolve(window.ASTRA_FEED_BOOTSTRAP).catch(() => null).finally(() => load());
})();
