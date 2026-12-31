(() => {
  "use strict";
  const root = document.getElementById("observatory");
  if (!root || !window.ASTRA_API) return;
  const $ = (selector) => root.querySelector(selector);
  const cities = {
    peshawar: { label: "Peshawar, Pakistan", lat: 34.0151, lon: 71.5249, tz: "Asia/Karachi" },
    islamabad: { label: "Islamabad, Pakistan", lat: 33.6844, lon: 73.0479, tz: "Asia/Karachi" },
    karachi: { label: "Karachi, Pakistan", lat: 24.8607, lon: 67.0011, tz: "Asia/Karachi" },
    lahore: { label: "Lahore, Pakistan", lat: 31.5204, lon: 74.3587, tz: "Asia/Karachi" },
    london: { label: "London, UK", lat: 51.5072, lon: -0.1276, tz: "Europe/London" },
    newyork: { label: "New York, USA", lat: 40.7128, lon: -74.0060, tz: "America/New_York" }
  };
  let activeCity = "peshawar", moonTimer = null, issTimer = null, moonBusy = false, issBusy = false;
  const safe = (value) => String(value ?? "").replace(/[&<>"']/g, ch => ({ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;" }[ch]));
  const format = (value) => value ? new Date(value).toLocaleString([], { dateStyle:"medium", timeStyle:"short" }) : "Not available";
  const setText = (selector, value) => { const node = $(selector); if (node) node.textContent = value; };
  function drawMoon(illumination, waxing) {
    const canvas = $("#moon-render");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2), size = 240;
    canvas.width = size * dpr; canvas.height = size * dpr; ctx.scale(dpr, dpr);
    const c = size / 2, r = 91, fraction = Math.max(0, Math.min(1, illumination / 100));
    ctx.clearRect(0, 0, size, size);
    ctx.beginPath(); ctx.arc(c,c,r,0,Math.PI*2); ctx.fillStyle="#080d16"; ctx.fill();
    ctx.save(); ctx.beginPath(); ctx.arc(c,c,r,0,Math.PI*2); ctx.clip();
    const glow = ctx.createRadialGradient(c-25,c-32,8,c,c,r);
    glow.addColorStop(0,"#f2f0e9"); glow.addColorStop(.72,"#b9c2ca"); glow.addColorStop(1,"#697784");
    ctx.fillStyle=glow; ctx.fillRect(c-r,c-r,r*2,r*2);
    ctx.globalCompositeOperation="source-over";
    const terminator = Math.abs(1 - 2*fraction) * r;
    ctx.fillStyle="#080d16";
    ctx.beginPath();
    if (fraction <= .5) {
      ctx.arc(c,c,r,-Math.PI/2,Math.PI/2,false);
      ctx.ellipse(c,c,Math.max(1,terminator),r,0,Math.PI/2,-Math.PI/2,waxing);
    } else {
      ctx.arc(c,c,r,Math.PI/2,-Math.PI/2,false);
      ctx.ellipse(c,c,Math.max(1,terminator),r,0,-Math.PI/2,Math.PI/2,!waxing);
    }
    ctx.fill();
    // Fine surface texture is deliberately subtle and decorative, not a live camera feed.
    ctx.restore();
    ctx.beginPath(); ctx.arc(c,c,r,0,Math.PI*2); ctx.strokeStyle="rgba(220,235,246,.25)"; ctx.lineWidth=1; ctx.stroke();
  }
  async function loadMoon() {
    if (moonBusy) return;
    moonBusy = true; setText("#moon-status","Updating lunar ephemeris…");
    const city = cities[activeCity];
    try {
      const params = new URLSearchParams({ latitude:String(city.lat), longitude:String(city.lon), timezone:city.tz });
      const data = await window.ASTRA_API.observatoryMoon(params);
      const moon = data.moon || {}, tonight = data.tonight || {};
      setText("#moon-phase", moon.phase_name || "Moon phase");
      setText("#moon-illumination", Number(moon.phase_illumination_percent).toFixed(1) + "% illuminated");
      setText("#moon-age", Number(moon.age_since_new_moon_hours).toFixed(1) + " hours since New Moon");
      setText("#moon-position", "Altitude " + Number(moon.altitude_degrees).toFixed(1) + "° · Azimuth " + Number(moon.azimuth_degrees).toFixed(1) + "°");
      setText("#moon-next-new", format(moon.next_new_moon_utc));
      setText("#moon-sunset", format(tonight.sunset_local));
      setText("#moonset", format(tonight.moonset_local));
      setText("#crescent-result", (tonight.visibility_screening || "unavailable").replace(/^./, c=>c.toUpperCase()));
      setText("#crescent-note", tonight.visibility_note || "No visibility estimate is available.");
      setText("#crescent-geometry", tonight.moon_altitude_at_sunset_degrees == null ? "Geometry unavailable" :
        "Moon altitude " + Number(tonight.moon_altitude_at_sunset_degrees).toFixed(1) + "° · Elongation " + Number(tonight.elongation_at_sunset_degrees).toFixed(1) + "°");
      const waxing = Boolean(moon.waxing);
      drawMoon(Number(moon.phase_illumination_percent || 0), waxing);
      setText("#moon-updated","Calculated " + format(data.observed_at) + " · " + city.label);
      setText("#moon-status","Astronomical data updated.");
    } catch (error) {
      setText("#moon-status",error.message || "Moon data is temporarily unavailable.");
    } finally { moonBusy = false; }
  }
  async function loadMissionUpdates() {
    const target = $("#observatory-missions");
    if (!target) return;
    try {
      const data = await window.ASTRA_API.discoveries({ limit: 4, category: "launches" });
      const items = Array.isArray(data.items) ? data.items : [];
      target.replaceChildren();
      if (!items.length) {
        target.textContent = "No mission updates are available from the current discovery sources.";
        return;
      }
      items.forEach(item => {
        const article = document.createElement("article");
        article.className = "observatory-mission";
        const source = document.createElement("small");
        source.textContent = item.source || "Space publisher";
        const heading = document.createElement("h3");
        heading.textContent = item.title || "Space mission update";
        const summary = document.createElement("p");
        summary.textContent = item.description || "Open the original source for the mission update.";
        article.append(source, heading, summary);
        if (typeof item.source_url === "string" && item.source_url.startsWith("https://")) {
          const link = document.createElement("a");
          link.href = item.source_url;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.textContent = "READ ORIGINAL SOURCE ↗";
          article.appendChild(link);
        }
        target.appendChild(article);
      });
    } catch (error) {
      target.textContent = "Mission updates are temporarily unavailable. Try again later.";
    }
  }
  async function loadISS() {
    if (issBusy) return;
    issBusy = true;
    try {
      const data = await window.ASTRA_API.iss();
      setText("#iss-lat",Number(data.latitude).toFixed(3) + "°");
      setText("#iss-lon",Number(data.longitude).toFixed(3) + "°");
      setText("#iss-alt",Number(data.altitude_km).toFixed(1) + " km");
      setText("#iss-speed",Math.round(Number(data.velocity_kmh)).toLocaleString() + " km/h");
      setText("#iss-updated",(data.stale ? "Last known position · " : "Position updated · ") + (data.observed_at ? new Date(Number(data.observed_at)*1000).toLocaleTimeString() : "recently"));
      setText("#iss-status",data.stale ? "Live provider unavailable; showing cached position." : "ISS position feed operational.");
    } catch(error) { setText("#iss-status",error.message || "ISS position is temporarily unavailable."); }
    finally { issBusy = false; }
  }
  $("#observatory-city")?.addEventListener("change", event => {
    if (cities[event.target.value]) { activeCity=event.target.value; loadMoon(); }
  });
  $("#observatory-refresh")?.addEventListener("click", () => { loadMoon(); loadISS(); });
  const isActive = () => root.classList.contains("active-page");
  document.addEventListener("click", event => {
    if (event.target.closest('a[href="#observatory"]')) {
      window.setTimeout(() => { if (isActive()) { loadMoon(); loadISS(); loadMissionUpdates(); } }, 0);
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && isActive()) { loadMoon(); loadISS(); }
  });
  if (isActive()) { loadMoon(); loadISS(); loadMissionUpdates(); }
  moonTimer = window.setInterval(() => { if (!document.hidden && isActive()) loadMoon(); }, 60000);
  issTimer = window.setInterval(() => { if (!document.hidden && isActive()) loadISS(); }, 15000);
  window.addEventListener("pagehide", () => { clearInterval(moonTimer); clearInterval(issTimer); }, { once:true });
})();