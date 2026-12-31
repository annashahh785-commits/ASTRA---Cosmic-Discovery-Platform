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
  let activeLocation = { ...cities.peshawar, source: "fallback" };
  let detectedLocation = null, locationResolved = false, locationRequestInProgress = false, locationChoiceRevision = 0;
  let moonTimer = null, issTimer = null, moonBusy = false, moonReloadRequested = false, issBusy = false;
  const safe = (value) => String(value ?? "").replace(/[&<>"']/g, ch => ({ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;" }[ch]));
  const format = (value) => value ? new Date(value).toLocaleString([], { dateStyle:"medium", timeStyle:"short" }) : "Not available";
  const setText = (selector, value) => { const node = $(selector); if (node) node.textContent = value; };
  let moonRenderer = null, moonScene = null, moonCamera = null, moonLight = null, moonMaterial = null;
  const NASA_LUNAR_TEXTURE = "https://assets.science.nasa.gov/content/dam/science/cds/svs/a000000/a004700/a004720/lroc_color_2k.jpg";
  function setupMoonModel() {
    const host = $("#moon-render");
    if (!host || moonRenderer) return;
    if (!window.THREE || !window.THREE.WebGLRenderer) {
      host.textContent = "3D lunar model is unavailable in this browser.";
      return;
    }
    try {
      const THREE = window.THREE;
      moonScene = new THREE.Scene();
      moonCamera = new THREE.PerspectiveCamera(38, 1, 0.1, 20);
      moonCamera.position.set(0, 0, 3.15);
      moonRenderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
      moonRenderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
      moonRenderer.setSize(240, 240, false);
      moonRenderer.outputColorSpace = THREE.SRGBColorSpace;
      moonRenderer.domElement.setAttribute("aria-hidden", "true");
      host.replaceChildren(moonRenderer.domElement);
      const geometry = new THREE.SphereGeometry(1, 48, 32);
      moonMaterial = new THREE.MeshPhongMaterial({ color: 0xb8bec4, shininess: 2 });
      const sphere = new THREE.Mesh(geometry, moonMaterial);
      moonScene.add(sphere);
      moonScene.add(new THREE.AmbientLight(0xffffff, 0.18));
      moonLight = new THREE.DirectionalLight(0xffffff, 2.1);
      moonScene.add(moonLight);
      const loader = new THREE.TextureLoader();
      loader.setCrossOrigin("anonymous");
      loader.load(NASA_LUNAR_TEXTURE, texture => {
        texture.colorSpace = THREE.SRGBColorSpace;
        texture.anisotropy = Math.min(moonRenderer.capabilities.getMaxAnisotropy(), 4);
        moonMaterial.map = texture;
        moonMaterial.color.setHex(0xffffff);
        moonMaterial.needsUpdate = true;
      }, undefined, () => {
        setText("#moon-status", "NASA lunar surface texture could not load; using the shaded lunar model.");
      });
      moonRenderer.setAnimationLoop(() => {
        if (!document.hidden && root.classList.contains("active-page")) moonRenderer.render(moonScene, moonCamera);
      });
    } catch (error) {
      host.textContent = "The 3D lunar model could not be initialized on this device.";
      moonRenderer = null;
    }
  }
  function drawMoon(illumination, waxing) {
    setupMoonModel();
    if (!moonLight) return;
    const fraction = Math.max(0, Math.min(1, illumination / 100));
    const cosine = (2 * fraction) - 1;
    const sine = Math.sqrt(Math.max(0, 1 - (cosine * cosine)));
    moonLight.position.set(sine * (waxing ? 1 : -1), 0.12, cosine);
    moonLight.position.normalize();
  }
  function localTimezone() {
    try { return Intl.DateTimeFormat().resolvedOptions().timeZone || "Asia/Karachi"; }
    catch (_) { return "Asia/Karachi"; }
  }
  function selectFallback(message) {
    activeLocation = { ...cities.peshawar, source: "fallback" };
    locationResolved = true;
    const selector = $("#observatory-city");
    if (selector) selector.value = "peshawar";
    setText("#observatory-location-status", message || "Location permission was not granted. Showing Peshawar, Pakistan.");
    loadMoon();
    loadISS();
    loadMissionUpdates();
  }
  function requestVisitorLocation() {
    if (locationRequestInProgress || locationResolved) return;
    if (!window.isSecureContext || !navigator.geolocation) {
      selectFallback("Location access requires a secure connection or is unavailable. Showing Peshawar, Pakistan.");
      return;
    }
    locationRequestInProgress = true;
    const requestRevision = locationChoiceRevision;
    setText("#observatory-location-status", "Requesting your location permission…");
    navigator.geolocation.getCurrentPosition(position => {
      locationRequestInProgress = false;
      if (requestRevision !== locationChoiceRevision) return;
      const latitude = Number(position.coords.latitude), longitude = Number(position.coords.longitude);
      if (!Number.isFinite(latitude) || !Number.isFinite(longitude) ||
          latitude < -90 || latitude > 90 || longitude < -180 || longitude > 180) {
        selectFallback("Your device returned invalid coordinates. Showing Peshawar, Pakistan.");
        return;
      }
      detectedLocation = { label: "Your current location", lat: Number(latitude.toFixed(5)),
        lon: Number(longitude.toFixed(5)), tz: localTimezone(), source: "device" };
      activeLocation = detectedLocation;
      locationResolved = true;
      const selector = $("#observatory-city");
      if (selector) selector.value = "current";
      setText("#observatory-location-status", "Using your device location · " +
        latitude.toFixed(3) + "°, " + longitude.toFixed(3) + "°. Used for local calculations; not saved to a profile.");
      loadMoon();
      loadISS();
      loadMissionUpdates();
    }, error => {
      locationRequestInProgress = false;
      if (requestRevision !== locationChoiceRevision) return;
      const message = error && error.code === 1 ? "Location permission denied." :
        error && error.code === 3 ? "Location request timed out." : "Your location could not be determined.";
      selectFallback(message + " Showing Peshawar, Pakistan.");
    }, { enableHighAccuracy: false, maximumAge: 900000, timeout: 10000 });
  }
  function activateObservatory() {
    if (!locationResolved) requestVisitorLocation();
    else { loadMoon(); loadISS(); loadMissionUpdates(); }
  }
  async function loadMoon() {
    if (moonBusy) { moonReloadRequested = true; return; }
    moonBusy = true; setText("#moon-status","Updating lunar ephemeris…");
    const location = activeLocation;
    try {
      const params = new URLSearchParams({ latitude:String(location.lat), longitude:String(location.lon), timezone:location.tz });
      const data = await window.ASTRA_API.observatoryMoon(params);
      const moon = data.moon || {}, tonight = data.tonight || {};
      setText("#moon-phase", moon.phase_name || "Moon phase");
      setText("#moon-illumination", Number(moon.phase_illumination_percent).toFixed(1) + "% illuminated");
      setText("#moon-age", Number(moon.age_since_new_moon_hours).toFixed(1) + " hours since New Moon");
      const altitude = Number(moon.altitude_degrees);
      const azimuth = ((Number(moon.azimuth_degrees) % 360) + 360) % 360;
      const directions = ["North", "North-east", "East", "South-east", "South", "South-west", "West", "North-west"];
      const direction = directions[Math.round(azimuth / 45) % 8];
      setText("#moon-position", "Altitude " + altitude.toFixed(1) + "° · Look " + direction +
        " · " + (altitude > 0 ? "Above" : "Below") + " the horizon");
      setText("#moon-next-new", format(moon.next_new_moon_utc));
      setText("#moonrise", format(moon.moonrise_local));
      setText("#current-moonset", format(moon.moonset_local));
      setText("#moon-sunset", format(tonight.sunset_local));
      setText("#moonset", format(tonight.moonset_local));
      setText("#crescent-result", (tonight.visibility_screening || "unavailable").replace(/^./, c=>c.toUpperCase()));
      setText("#crescent-note", tonight.visibility_note || "No visibility estimate is available.");
      setText("#crescent-geometry", tonight.moon_altitude_at_sunset_degrees == null ? "Geometry unavailable" :
        "Moon altitude " + Number(tonight.moon_altitude_at_sunset_degrees).toFixed(1) + "° · Elongation " + Number(tonight.elongation_at_sunset_degrees).toFixed(1) + "°");
      const waxing = Boolean(moon.waxing);
      drawMoon(Number(moon.phase_illumination_percent || 0), waxing);
      setText("#moon-updated","Calculated " + format(data.observed_at) + " · " + location.label);
      setText("#moon-status","Astronomical data updated.");
    } catch (error) {
      setText("#moon-status",error.message || "Moon data is temporarily unavailable.");
    } finally {
      moonBusy = false;
      if (moonReloadRequested) { moonReloadRequested = false; loadMoon(); }
    }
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
    const value = event.target.value;
    if (value === "current") {
      locationChoiceRevision += 1;
      if (detectedLocation) {
        activeLocation = detectedLocation; locationResolved = true;
        setText("#observatory-location-status", "Using your device location · " +
          detectedLocation.lat.toFixed(3) + "°, " + detectedLocation.lon.toFixed(3) + "°. Used for local calculations; not saved to a profile.");
        loadMoon();
      } else { locationResolved = false; requestVisitorLocation(); }
      return;
    }
    if (cities[value]) {
      locationChoiceRevision += 1;
      activeLocation = { ...cities[value], source: "manual" }; locationResolved = true;
      setText("#observatory-location-status", "Manual observing location · " + activeLocation.label);
      loadMoon();
    }
  });
  $("#observatory-refresh")?.addEventListener("click", () => { loadMoon(); loadISS(); });
  const isActive = () => root.classList.contains("active-page");
  document.addEventListener("click", event => {
    if (event.target.closest('a[href="#observatory"]')) {
      window.setTimeout(() => { if (isActive()) activateObservatory(); }, 0);
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && isActive()) { if (!locationResolved) activateObservatory(); else { loadMoon(); loadISS(); } }
  });
  if (isActive()) activateObservatory();
  moonTimer = window.setInterval(() => { if (!document.hidden && isActive() && locationResolved) loadMoon(); }, 60000);
  issTimer = window.setInterval(() => { if (!document.hidden && isActive()) loadISS(); }, 15000);
  window.addEventListener("pagehide", () => { clearInterval(moonTimer); clearInterval(issTimer); if (moonRenderer) moonRenderer.setAnimationLoop(null); }, { once:true });
})();