/* ASTRA welcome overlay: short intro, then explicit entry into the existing site. */
(() => {
  const overlay = document.getElementById("astra-welcome");
  if (!overlay) return;
  const loader = document.getElementById("astra-welcome-loader");
  const content = document.getElementById("astra-welcome-content");
  const enter = document.getElementById("astra-welcome-enter");
  const skip = document.getElementById("astra-welcome-skip");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let dismissed = false;
  let timer;
  const reveal = () => {
    if (dismissed) return;
    loader?.classList.add("is-done");
    if (content) content.hidden = false;
    window.setTimeout(() => enter?.focus({ preventScroll: true }), 80);
  };
  const dismiss = () => {
    if (dismissed) return;
    dismissed = true;
    window.clearTimeout(timer);
    overlay.classList.add("is-leaving");
    overlay.setAttribute("aria-hidden", "true");
    overlay.setAttribute("inert", "");
    document.body.classList.remove("astra-welcome-open");
    window.setTimeout(() => overlay.remove(), 950);
  };
  document.body.classList.add("astra-welcome-open");
  enter?.addEventListener("click", dismiss);
  skip?.addEventListener("click", dismiss);
  timer = window.setTimeout(reveal, reducedMotion ? 80 : 1750);
  overlay.addEventListener("keydown", event => {
    if (event.key === "Escape") dismiss();
  });
})();
