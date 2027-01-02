(() => {
  const pendingClass = "astra-auth-pending";
  const showUnavailable = () => {
    document.documentElement.classList.remove(pendingClass);
    document.body.innerHTML = '<main style="max-width:620px;margin:15vh auto;padding:32px;color:#eaf1f8;font:16px/1.7 Inter,Arial,sans-serif;background:#0c1522;border:1px solid #294057"><p style="letter-spacing:.16em;font-size:11px;color:#9bd8f0">ASTRA / ACCOUNT ACCESS</p><h1>Account service temporarily unavailable</h1><p>ASTRA could not verify your session. Your account data has not been changed. Please try again shortly.</p><a href="account.html" style="color:#9bd8f0">Open account sign-in ↗</a> · <a href="index.html" style="color:#9bd8f0">Retry ↻</a></main>';
  };
  (async () => {
    try {
      const response = await fetch("/auth/me", { credentials: "include", cache: "no-store" });
      if (response.status === 401) {
        const destination = window.location.pathname.endsWith("/game.html") ? "game.html" : "index.html";
        window.location.replace(`account.html?next=${destination}`);
        return;
      }
      if (!response.ok) throw new Error("Account session could not be checked.");
      const csrf = await fetch("/auth/csrf", { credentials: "include", cache: "no-store" });
      if (!csrf.ok) throw new Error("Security token could not be issued.");
      document.documentElement.classList.remove(pendingClass);
    } catch {
      showUnavailable();
    }
  })();
})();
