(() => {
  const $ = (selector, root = document) => root.querySelector(selector);
  const safe = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const safeUrl = value => {
    try {
      const url = new URL(String(value || ""), window.location.origin);
      return url.protocol === "https:" ? safe(url.href) : "";
    } catch {
      return "";
    }
  };
  const status = message => { $("#account-status").textContent = message || ""; };
  let currentUser = null;
  function showAuth(view = "login") {
    $("#auth-panel").hidden = false; $("#account-panel").hidden = true;
    $$(".auth-tab").forEach(button => { const active = button.dataset.authView === view; button.classList.toggle("active", active); button.setAttribute("aria-selected", String(active)); });
    $("#login-form").hidden = view !== "login";
    $("#register-form").hidden = view !== "register";
    $("#reset-form").hidden = view !== "reset";
  }
  function $$(selector, root = document) { return [...root.querySelectorAll(selector)]; }
  function redirectAfterAuth() {
    const next = new URLSearchParams(window.location.search).get("next");
    if (next === "index.html" || next === "game.html" || next === "/" || next === "/index.html") {
      window.location.replace(next === "/" ? "/" : "index.html");
      return true;
    }
    return false;
  }
  async function loadNotifications() {
    const list = $("#notification-list");
    if (!list || !currentUser) return;
    try {
      const result = await window.ASTRA_API.notifications(false);
      const items = result.items || [];
      const unread = items.filter(item => !item.read_at).length;
      $("#notification-count").textContent = `${unread} unread`;
      list.innerHTML = items.length ? items.map(item => `
        <article class="notification-item ${item.read_at ? "is-read" : "is-unread"}">
          <div class="notification-copy">
            <span class="notification-type">${safe(item.type || "ASTRA").toUpperCase()}</span>
            <strong>${safe(item.title)}</strong>
            ${item.body ? `<p>${safe(item.body)}</p>` : ""}
            <small>${safe(new Date(item.created_at).toLocaleString())}</small>
          </div>
          ${item.read_at ? "<span class=\"notification-read-label\">READ</span>" : `<button type="button" class="quiet-button" data-read-notification="${safe(item.id)}">MARK READ</button>`}
        </article>
      `).join("") : "<p class=\"empty-state\">You are all caught up. New account activity will appear here.</p>";
    } catch (error) {
      list.innerHTML = "<p class=\"empty-state\">Notifications are temporarily unavailable. Refresh this page to try again.</p>";
    }
  }
  function showAccount(user) {
    currentUser = user;
    $("#auth-panel").hidden = true; $("#account-panel").hidden = false;
    $("#account-greeting").textContent = user.display_name ? "Welcome, " + user.display_name + "." : "Welcome back.";
    $("#account-email").textContent = user.email;
    status("");
    loadAccountData();
    loadNotifications();
  }
  async function loadAccountData() {
    const targets = [["#saved-discoveries","Loading saved discoveries…"],["#saved-events","Loading saved events…"],["#conversation-list","Loading conversations…"]];
    targets.forEach(([selector,message]) => { $(selector).innerHTML = '<p class="empty-state">' + message + '</p>'; });
    const results = await Promise.allSettled([window.ASTRA_API.savedDiscoveries(),window.ASTRA_API.savedEvents(),window.ASTRA_API.conversations(),window.ASTRA_API.preferences()]);
    const [discoveries,events,conversations,preferences] = results;
    if (discoveries.status === "fulfilled") {
      const items = discoveries.value.items || []; $("#discovery-count").textContent = items.length;
      $("#saved-discoveries").innerHTML = items.length ? items.map(item => '<article class="data-item"><div><strong>' + safe(item.title) + '</strong><small>' + safe(item.source) + ' · Saved ' + safe(new Date(item.saved_at).toLocaleDateString()) + '</small></div><div class="item-actions"><a href="' + safeUrl(item.source_url) + '" target="_blank" rel="noopener noreferrer">SOURCE ↗</a><button type="button" data-remove-discovery="' + safe(item.id) + '">REMOVE</button></div></article>').join("") : '<p class="empty-state">Your saved discoveries will appear here.</p>';
    } else $("#saved-discoveries").innerHTML = '<p class="empty-state">Could not load saved discoveries. ' + safe(discoveries.reason.message) + '</p>';
    if (events.status === "fulfilled") {
      const items = events.value.items || []; $("#event-count").textContent = items.length;
      $("#saved-events").innerHTML = items.length ? items.map(item => '<article class="data-item"><div><strong>' + safe(item.event_name) + '</strong><small>' + safe(item.starts_at ? new Date(item.starts_at).toLocaleString() : "Date not specified") + '</small></div><div class="item-actions"><button type="button" data-remove-event="' + safe(item.id) + '">REMOVE</button></div></article>').join("") : '<p class="empty-state">Save an astronomy event to keep it here.</p>';
    } else $("#saved-events").innerHTML = '<p class="empty-state">Could not load saved events. ' + safe(events.reason.message) + '</p>';
    if (conversations.status === "fulfilled") {
      const items = conversations.value.items || []; $("#conversation-count").textContent = items.length;
      $("#conversation-list").innerHTML = items.length ? items.map(item => '<article class="data-item"><div><strong>' + safe(item.title || "Untitled investigation") + '</strong><small>Updated ' + safe(new Date(item.updated_at).toLocaleString()) + '</small></div><div class="item-actions"><button type="button" data-open-conversation="' + safe(item.id) + '">OPEN ↗</button><button type="button" data-remove-conversation="' + safe(item.id) + '">DELETE</button></div></article>').join("") : '<p class="empty-state">Your signed-in investigations will appear here.</p>';
    } else $("#conversation-list").innerHTML = '<p class="empty-state">Could not load conversations. ' + safe(conversations.reason.message) + '</p>';
    if (preferences.status === "fulfilled") {
      $("#preferences-form [name=language]").value = preferences.value.settings.language || "en";
      $("#preferences-form [name=discovery_source]").value = preferences.value.settings.discovery_source || "all";
    }
  }
  async function initialize() {
    if (!window.ASTRA_API.isConfigured) {
      showAuth("login");
      status("Account services are offline while ASTRA’s backend is hosted separately. Sign-in, registration, saved items and account controls will return when the backend is connected.");
      $("#login-form button[type=submit], #register-form button[type=submit], #reset-form button[type=submit]").forEach(button => { button.disabled = true; });
      return;
    }
    try { const result = await window.ASTRA_API.me(); if (!redirectAfterAuth()) showAccount(result.user); }
    catch (error) { showAuth("login"); if (error.status !== 401) status(error.message); }
  }
  document.addEventListener("click", async event => {
    const authTab = event.target.closest("[data-auth-view]");
    if (authTab) { showAuth(authTab.dataset.authView); status(""); return; }
    if (event.target.closest("[data-show-reset]")) { showAuth("reset"); status(""); return; }
    if (event.target.closest("[data-show-login]")) { showAuth("login"); status(""); return; }
    if (event.target.closest("[data-cancel-delete]")) { $("#delete-form").hidden = true; return; }
    if (event.target.closest("#show-delete-button")) { $("#delete-form").hidden = false; return; }
    const readNotification = event.target.closest("[data-read-notification]");
    if (readNotification) {
      readNotification.disabled = true;
      try { await window.ASTRA_API.markNotificationRead(readNotification.dataset.readNotification); await loadNotifications(); }
      catch (error) { status(error.message); readNotification.disabled = false; }
      return;
    }
    if (event.target.closest("#mark-all-notifications-read")) {
      try { await window.ASTRA_API.markAllNotificationsRead(); await loadNotifications(); }
      catch (error) { status(error.message); }
      return;
    }
    if (event.target.closest("#logout-button")) {
      try { await window.ASTRA_API.logout(); currentUser = null; showAuth("login"); status("You have signed out."); }
      catch (error) { status(error.message); }
      return;
    }
    const removeDiscovery = event.target.closest("[data-remove-discovery]");
    if (removeDiscovery) { try { await window.ASTRA_API.removeSavedDiscovery(removeDiscovery.dataset.removeDiscovery); await loadAccountData(); status("Discovery removed from your library."); } catch(error) { status(error.message); } return; }
    const removeEvent = event.target.closest("[data-remove-event]");
    if (removeEvent) { try { await window.ASTRA_API.removeSavedEvent(removeEvent.dataset.removeEvent); await loadAccountData(); status("Event removed from your list."); } catch(error) { status(error.message); } return; }
    const removeConversation = event.target.closest("[data-remove-conversation]");
    if (removeConversation && window.confirm("Delete this investigation and its stored messages?")) { try { await window.ASTRA_API.removeConversation(removeConversation.dataset.removeConversation); $("#conversation-detail").hidden = true; await loadAccountData(); status("Investigation deleted."); } catch(error) { status(error.message); } return; }
    const openConversation = event.target.closest("[data-open-conversation]");
    if (openConversation) {
      try { const data = await window.ASTRA_API.conversation(openConversation.dataset.openConversation); const detail = $("#conversation-detail"); detail.innerHTML = '<h3>' + safe(data.title || "Investigation") + '</h3>' + (data.messages || []).map(message => '<div class="history-message"><b>' + safe(message.role === "assistant" ? "ASTRA" : "YOU") + '</b>' + safe(message.content) + '</div>').join("") || '<p class="empty-state">No messages in this investigation.</p>'; detail.hidden = false; detail.scrollIntoView({behavior:"smooth",block:"nearest"}); } catch(error) { status(error.message); }
    }
  });
  $("#login-form").addEventListener("submit", async event => {
    event.preventDefault(); const form = event.currentTarget; const button = form.querySelector("button[type=submit]"); button.disabled = true; status("Signing in…");
    try { const data = Object.fromEntries(new FormData(form)); const result = await window.ASTRA_API.login(data); if (!redirectAfterAuth()) showAccount(result.user); }
    catch(error) { status(error.message); } finally { button.disabled = false; }
  });
  $("#register-form").addEventListener("submit", async event => {
    event.preventDefault(); const form = event.currentTarget; const button = form.querySelector("button[type=submit]"); button.disabled = true; status("Creating your account…");
    try { const data = Object.fromEntries(new FormData(form)); const result = await window.ASTRA_API.register(data); form.reset(); showAuth("login"); status(result.message + " Check your inbox, including spam or junk."); }
    catch(error) { status(error.message); } finally { button.disabled = false; }
  });
  $("#reset-form").addEventListener("submit", async event => {
    event.preventDefault(); const form = event.currentTarget; const button = form.querySelector("button[type=submit]"); button.disabled = true; status("Requesting reset instructions…");
    try { const result = await window.ASTRA_API.requestPasswordReset(new FormData(form).get("email")); status(result.message); form.reset(); }
    catch(error) { status(error.message); } finally { button.disabled = false; }
  });
  $("#preferences-form").addEventListener("submit", async event => {
    event.preventDefault(); const form = new FormData(event.currentTarget); const settings = {language:form.get("language"),discovery_source:form.get("discovery_source")};
    try { await window.ASTRA_API.updatePreferences(settings); status("Your preferences have been saved."); } catch(error) { status(error.message); }
  });
  $("#export-button").addEventListener("click", async () => {
    try { const data = await window.ASTRA_API.exportAccount(); const blob = new Blob([JSON.stringify(data,null,2)],{type:"application/json"}); const url = URL.createObjectURL(blob); const link = document.createElement("a"); link.href=url; link.download="astra-account-export.json"; link.click(); URL.revokeObjectURL(url); status("Your account export has been prepared."); }
    catch(error) { status(error.message); }
  });
  $("#delete-form").addEventListener("submit", async event => {
    event.preventDefault(); const data = Object.fromEntries(new FormData(event.currentTarget));
    if (data.confirmation !== "DELETE MY ACCOUNT") { status("Enter the exact confirmation phrase to continue."); return; }
    if (!window.confirm("This permanently deletes your ASTRA account and associated personal data. Continue?")) return;
    try { await window.ASTRA_API.deleteAccount(data); currentUser = null; $("#delete-form").hidden = true; showAuth("login"); status("Account deletion was completed."); }
    catch(error) { status(error.message); }
  });
  initialize();
  window.setInterval(() => {
    if (currentUser && document.visibilityState === "visible") loadNotifications();
  }, 60000);
})();