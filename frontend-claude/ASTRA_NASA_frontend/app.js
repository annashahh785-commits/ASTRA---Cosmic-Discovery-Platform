(() => {
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const fallbackImages = [
    "https://cdn.esawebb.org/archives/images/wallpaper2/weic2205a.jpg",
    "https://images-assets.nasa.gov/image/PIA16884/PIA16884~orig.jpg",
    "https://images-assets.nasa.gov/image/PIA15017/PIA15017~orig.jpg"
  ];
  const safe = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  function renderAssistantMarkdown(markdown) {
    const lines = safe(markdown).replace(/\r\n?/g, "\n").split("\n");
    const inline = value => value
      .replace(/\x60([^\x60]+)\x60/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[^*])\*([^*]+)\*(?!\*)/g, "$1<em>$2</em>");
    const blocks = [];
    let paragraph = [], list = [], listType = "", code = [], inCode = false;
    const flushParagraph = () => { if (paragraph.length) { blocks.push("<p>" + inline(paragraph.join(" ")) + "</p>"); paragraph = []; } };
    const flushList = () => { if (list.length) { blocks.push("<" + listType + ">" + list.map(item => "<li>" + inline(item) + "</li>").join("") + "</" + listType + ">"); list = []; listType = ""; } };
    const flushCode = () => { if (code.length) { blocks.push("<pre><code>" + code.join("\n") + "</code></pre>"); code = []; } };
    for (const line of lines) {
      if (line.trim().startsWith("```")) {
        flushParagraph(); flushList();
        if (inCode) { flushCode(); inCode = false; } else inCode = true;
        continue;
      }
      if (inCode) { code.push(line); continue; }
      const bullet = line.match(/^\s*[-*+]\s+(.+)$/);
      const numbered = line.match(/^\s*\d+[.)]\s+(.+)$/);
      if (bullet || numbered) {
        flushParagraph();
        const type = bullet ? "ul" : "ol";
        if (listType && listType !== type) flushList();
        listType = type; list.push((bullet || numbered)[1]); continue;
      }
      flushList();
      if (!line.trim()) { flushParagraph(); continue; }
      const heading = line.match(/^(#{1,4})\s+(.+)$/);
      if (heading) { flushParagraph(); blocks.push("<h" + Math.min(heading[1].length + 2, 6) + ">" + inline(heading[2]) + "</h" + Math.min(heading[1].length + 2, 6) + ">"); continue; }
      if (/^\s*>\s?/.test(line)) { flushParagraph(); blocks.push("<blockquote>" + inline(line.replace(/^\s*>\s?/, "")) + "</blockquote>"); continue; }
      paragraph.push(line);
    }
    flushParagraph(); flushList();
    if (inCode) flushCode();
    return blocks.join("");
  }
  const imageFor = (item, index) => {
  const image = item.image_url;

  if (image && /^https?:\/\//i.test(image)) {
    return image;
  }

  return fallbackImages[index % fallbackImages.length];
};
  function normalize(items) {
    const list = Array.isArray(items) ? items : (items.results || items.discoveries || items.data || []);
    return list.map((item, index) => {
      const mediaType = String(item.media_type || "image").toLowerCase();
      return {
        id: String(item.id || item.source_url || item.url || item.title || `discovery-${index}`),
        title: item.title || item.name || "Astronomical observation",
        description: item.description || item.summary || "Explore this observation and its scientific context.",
        source: item.source || item.organization || "ASTRA",
        date: item.date || item.published || "",
        media_type: ["image", "video", "article"].includes(mediaType) ? mediaType : "image",
        image_url: item.image_url && (item.image_url.startsWith("https://") || item.image_url.startsWith("http://")) ? item.image_url : (["article", "video"].includes(mediaType) ? "" : imageFor(item, index)),
        source_url: item.source_url || item.url || item.link || ""
      };
    });
  }
  
function discoveryCard(item, feedMode = false) {
    const description = String(item.description || "");
    const topic = discoveryTopic(item);
    const engagement = getDiscoveryEngagement(item.id);
    const preview = description.slice(0, 190);
    const mediaType = item.media_type || "image";
    if (!feedMode) {
      return `
        <article class="discovery-card">
          <div class="discovery-image" style="background-image:url('${safe(item.image_url).replace(/['()]/g, "")}')"></div>
          <div class="discovery-copy">
            <div class="discovery-meta"><span>${safe(item.source).toUpperCase()}</span><span>${safe(item.date)}</span></div>
            <h3>${safe(item.title)}</h3>
            <p>${safe(preview)}${description.length > 190 ? "…" : ""}</p>
            ${description.length > 190 ? `<details class="discovery-details"><summary>READ FULL DESCRIPTION</summary><p>${safe(description)}</p></details>` : ""}
            ${item.source_url ? `<a href="${safe(item.source_url)}" target="_blank" rel="noopener noreferrer">READ ORIGINAL SOURCE ↗</a>` : '<span class="tag">SOURCE LINK NOT PROVIDED</span>'}
          </div>
        </article>
      `;
    }
    const imageStyle = item.image_url
      ? ` style="background-image:url('${safe(item.image_url).replace(/['()]/g, "")}')"`
      : "";
    const mediaLabel = mediaType === "video" ? "VIDEO" : mediaType === "article" ? "ARTICLE" : "IMAGE";
    const fullDescription = description.length > 190
      ? `<details class="discovery-details"><summary>READ FULL DESCRIPTION</summary><p>${safe(description)}</p></details>`
      : "";

    return `
      <article class="discovery-card" data-discovery-id="${safe(item.id)}">
        <div class="discovery-image discovery-image-${safe(mediaType)}${item.image_url ? "" : " discovery-image-no-photo"}"${imageStyle}>
          <span class="discovery-media-label">${mediaLabel}</span>
          ${!item.image_url ? `<span class="discovery-cover-title">${safe(item.source)} <i> / </i> COSMIC JOURNAL</span>` : ""}
          ${item.image_url ? "" : `<strong class="discovery-cover-headline">${safe(item.title)}</strong>`}
          ${mediaType === "video" ? '<span class="discovery-video-mark" aria-hidden="true">▶</span>' : ""}
        </div>
        <div class="discovery-copy">
          <div class="discovery-meta"><span>${safe(item.source).toUpperCase()} · ${safe(mediaLabel)}</span><span>${safe(item.date)}</span></div>
          <h3>${safe(item.title)}</h3>
          <p>${safe(preview)}${description.length > 190 ? "…" : ""}</p>
          ${fullDescription}
          ${item.source_url
            ? `<a href="${safe(item.source_url)}" target="_blank" rel="noopener noreferrer">${mediaType === "article" ? "READ ARTICLE" : "VIEW ORIGINAL SOURCE"} ↗</a>`
            : '<span class="tag">SOURCE LINK NOT PROVIDED</span>'}
          <div class="discovery-engagement" data-topic="${safe(topic)}">
            <button type="button" data-feed-action="like" data-id="${safe(item.id)}" aria-pressed="${engagement.liked}">${engagement.liked ? "♥ LIKED" : "♡ LIKE"}</button>
            <button type="button" data-feed-action="save" data-id="${safe(item.id)}" aria-pressed="${engagement.saved}">${engagement.saved ? "✓ SAVED" : "＋ SAVE"}</button>
            <button type="button" data-feed-action="less" data-id="${safe(item.id)}" aria-label="Show me fewer discoveries like this">LESS LIKE THIS</button>
          </div>
        </div>
      </article>
    `;
}

  async function loadFeaturedHomeDiscoveries(source) {
    const home = $("#home-discoveries");
    if (!home) return;
    home.innerHTML = '<div class="loading-state">Retrieving astronomical observations…</div>';
    try {
      const raw = await window.ASTRA_API.discoveries(source, 3, 1, false);
      const items = normalize(raw).filter(item => item.media_type !== "article" && item.image_url);
      home.innerHTML = items.slice(0, 3).map(item => discoveryCard(item)).join("")
        || '<div class="loading-state">No featured discoveries are available.</div>';
    } catch (_) {
      home.innerHTML = '<div class="loading-state">Featured observations are temporarily unavailable.</div>';
    }
  }

  const DISCOVERY_SEEN_KEY = "astra.discovery.seen.v1";
  const DISCOVERY_PREFS_KEY = "astra.discovery.preferences.v1";
  const DISCOVERY_ENGAGEMENT_KEY = "astra.discovery.engagement.v1";
  const DISCOVERY_HIDDEN_KEY = "astra.discovery.hidden.v1";
  const DISCOVERY_MUTED_KEY = "astra.discovery.muted-topics.v1";
  const DISCOVERY_TOPICS = ["galaxies", "black-holes", "exoplanets", "stars", "solar-system", "cosmology", "space-missions", "earth"];
  let discoveryPreferences = [];
  let discoveryEngagement = {};
  let discoveryHidden = new Set();
  let discoveryMutedTopics = new Set();
  try { discoveryMutedTopics = new Set(JSON.parse(localStorage.getItem(DISCOVERY_MUTED_KEY) || "[]")); } catch (_) {}
  try { discoveryPreferences = JSON.parse(localStorage.getItem(DISCOVERY_PREFS_KEY) || "[]").filter(x => DISCOVERY_TOPICS.includes(x)); } catch (_) {}
  try { discoveryEngagement = JSON.parse(localStorage.getItem(DISCOVERY_ENGAGEMENT_KEY) || "{}"); } catch (_) {}
  try { discoveryHidden = new Set(JSON.parse(localStorage.getItem(DISCOVERY_HIDDEN_KEY) || "[]")); } catch (_) {}
  function discoveryTopic(item) {
    const text = `${item.title || ""} ${item.description || ""}`.toLowerCase();
    const rules = [
      ["black-holes", /black hole|event horizon|accretion/],
      ["exoplanets", /exoplanet|planetary system|habitable zone/],
      ["solar-system", /solar system|mars|moon|jupiter|saturn|asteroid/],
      ["stars", /star formation|supernova|stellar|nebula/],
      ["galaxies", /galaxy|galaxies|nebula|deep field/],
      ["cosmology", /dark matter|dark energy|cosmology|universe expansion/],
      ["space-missions", /spacecraft|mission|rover|space telescope|launch/],
      ["earth", /earth observation|climate|ocean|atmosphere/]
    ];
    return (rules.find(([, pattern]) => pattern.test(text)) || ["cosmology"])[0];
  }
  function getDiscoveryEngagement(id) { return discoveryEngagement[id] || { liked: false, saved: false }; }
  function activeDiscoveryInterests() {
    const scores = {};
    Object.entries(discoveryEngagement).forEach(([id, value]) => {
      if (value.topic) scores[value.topic] = (scores[value.topic] || 0) + (value.liked ? 3 : 0) + (value.saved ? 2 : 0);
    });
    const learned = Object.entries(scores).sort((a,b) => b[1]-a[1]).slice(0,3).map(([topic]) => topic);
    return [...new Set([...discoveryPreferences, ...learned.filter(topic => !discoveryMutedTopics.has(topic))])].slice(0,5);
  }
  function persistDiscoveryProfile() {
    try {
      localStorage.setItem(DISCOVERY_PREFS_KEY, JSON.stringify(discoveryPreferences));
      localStorage.setItem(DISCOVERY_ENGAGEMENT_KEY, JSON.stringify(discoveryEngagement));
      localStorage.setItem(DISCOVERY_HIDDEN_KEY, JSON.stringify([...discoveryHidden].slice(-500)));
      localStorage.setItem(DISCOVERY_MUTED_KEY, JSON.stringify([...discoveryMutedTopics]));
    } catch (_) {}
  }
  function renderDiscoveryPreferences() {
    const host = $("#discovery-interest-controls");
    if (!host) return;
    const labels = {galaxies:"Galaxies", "black-holes":"Black holes", exoplanets:"Exoplanets", stars:"Stars", "solar-system":"Solar system", cosmology:"Cosmology", "space-missions":"Space missions", earth:"Earth & climate"};
    host.innerHTML = DISCOVERY_TOPICS.map(topic => `<button type="button" class="interest-chip ${discoveryPreferences.includes(topic) ? "is-selected" : ""}" data-interest="${topic}" aria-pressed="${discoveryPreferences.includes(topic)}">${labels[topic]}</button>`).join("");
  }
  document.addEventListener("click", event => {
    const interest = event.target.closest("[data-interest]");
    if (interest) {
      const topic = interest.dataset.interest;
      discoveryPreferences = discoveryPreferences.includes(topic) ? discoveryPreferences.filter(x => x !== topic) : [...discoveryPreferences, topic].slice(-5);
      discoveryMutedTopics.delete(topic);
      persistDiscoveryProfile(); renderDiscoveryPreferences(); loadDiscoveries(discoverySource); return;
    }
    const action = event.target.closest("[data-feed-action]");
    if (action) {
      const id = action.dataset.id;
      const card = action.closest(".discovery-card");
      const topic = card?.querySelector(".discovery-engagement")?.dataset.topic || "cosmology";
      const current = getDiscoveryEngagement(id);
      if (action.dataset.feedAction === "less") {
        discoveryHidden.add(id); discoveryMutedTopics.add(topic); discoveryEngagement[id] = {...current, topic, hidden: true};
        persistDiscoveryProfile(); card?.remove();
        const status = $("#discover-status"); if (status) status.textContent = "Got it. ASTRA will show fewer similar discoveries on this browser.";
        return;
      }
      const key = action.dataset.feedAction === "like" ? "liked" : "saved";
      discoveryEngagement[id] = {...current, topic, [key]: !current[key]};
      persistDiscoveryProfile();
      action.setAttribute("aria-pressed", String(discoveryEngagement[id][key]));
      action.textContent = key === "liked" ? (discoveryEngagement[id][key] ? "♥ LIKED" : "♡ LIKE") : (discoveryEngagement[id][key] ? "✓ SAVED" : "＋ SAVE");
      return;
    }
  });
  const DISCOVERY_BATCH_SIZE = 12;
  let discoverySeen = new Set();
  let discoveryShown = new Set();
  let discoveryPage = 1;
  let discoveryLoading = false;
  let discoveryExhausted = false;
  let discoveryObserver = null;
  let discoverySentinel = null;
  let discoverySource = "all";
  let discoveryRequestToken = 0;

  try {
    const saved = JSON.parse(localStorage.getItem(DISCOVERY_SEEN_KEY) || "[]");
    if (Array.isArray(saved)) discoverySeen = new Set(saved.filter(value => typeof value === "string").slice(-3000));
  } catch (_) {
    discoverySeen = new Set();
  }

  function saveSeenDiscoveries() {
    try {
      localStorage.setItem(DISCOVERY_SEEN_KEY, JSON.stringify([...discoverySeen].slice(-3000)));
    } catch (_) {
      // The feed remains usable when browser storage is unavailable.
    }
  }

  function observeDiscoveryCards(root) {
    if (!root || !("IntersectionObserver" in window)) return;
    if (!discoveryObserver) {
      discoveryObserver = new IntersectionObserver(entries => {
        let changed = false;
        entries.forEach(entry => {
          if (entry.isIntersecting && entry.intersectionRatio >= 0.55) {
            const id = entry.target.dataset.discoveryId;
            if (id && !discoverySeen.has(id)) {
              discoverySeen.add(id);
              changed = true;
            }
            discoveryObserver.unobserve(entry.target);
          }
        });
        if (changed) saveSeenDiscoveries();
      }, { threshold: [0.55] });
    }
    root.querySelectorAll(".discovery-card[data-discovery-id]").forEach(card => {
      if (!discoverySeen.has(card.dataset.discoveryId)) discoveryObserver.observe(card);
    });
  }

  function ensureDiscoverySentinel(main) {
    if (!main) return;
    discoverySentinel = main.querySelector(".discovery-feed-sentinel");
    if (!discoverySentinel) {
      discoverySentinel = document.createElement("div");
      discoverySentinel.className = "discovery-feed-sentinel";
      discoverySentinel.setAttribute("aria-live", "polite");
      discoverySentinel.setAttribute("role", "button");
      discoverySentinel.setAttribute("tabindex", "0");
      discoverySentinel.addEventListener("click", loadMoreDiscoveries);
      discoverySentinel.addEventListener("keydown", event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); loadMoreDiscoveries(); } });
      main.appendChild(discoverySentinel);
    }
    if ("IntersectionObserver" in window) {
      const loader = new IntersectionObserver(entries => {
        if (entries.some(entry => entry.isIntersecting)) loadMoreDiscoveries();
      }, { rootMargin: "700px 0px" });
      loader.observe(discoverySentinel);
      discoverySentinel._astraObserver = loader;
    }
  }

  async function loadMoreDiscoveries() {
    const main = $("#discoveries");
    const status = $("#discover-status");
    if (!main || discoveryLoading || discoveryExhausted) return;
    discoveryLoading = true;
    const requestToken = discoveryRequestToken;
    if (discoverySentinel) discoverySentinel.textContent = "FINDING MORE DISCOVERIES…";
    try {
      const raw = await window.ASTRA_API.discoveries(discoverySource, DISCOVERY_BATCH_SIZE, discoveryPage, true, activeDiscoveryInterests());
      if (requestToken !== discoveryRequestToken) return;
      const items = normalize(raw);
      // Viewed history is for analytics, not a reason to hide content after a reload.
      // Only suppress items already rendered in this feed session or explicitly hidden by the visitor.
      const fresh = items.filter(item => !discoveryShown.has(item.id) && !discoveryHidden.has(item.id));
      fresh.forEach(item => discoveryShown.add(item.id));
      const sentinel = discoverySentinel;
      if (fresh.length) {
        const fragment = document.createElement("div");
        fragment.innerHTML = fresh.map(item => discoveryCard(item, true)).join("");
        const cards = [...fragment.children];
        cards.forEach(card => main.insertBefore(card, sentinel || null));
        observeDiscoveryCards(main);
      }
      discoveryPage += 1;
      if (items.length < DISCOVERY_BATCH_SIZE) discoveryExhausted = true;
      if (discoverySentinel) {
        discoverySentinel.textContent = discoveryExhausted
          ? (discoveryShown.size ? "YOU'RE CAUGHT UP. CHECK BACK AS NEW OBSERVATIONS ARRIVE." : "NO DISCOVERIES ARE AVAILABLE RIGHT NOW.")
          : "SCROLL TO CONTINUE EXPLORING";
      }
      if (status) {
        status.textContent = discoveryShown.size
          ? `${discoveryShown.size} new discoveries in this session · viewed items are remembered in this browser.`
          : "Checking for discoveries you have not viewed yet…";
      }
      if (!fresh.length && !discoveryExhausted && discoveryPage <= 4) {
        discoveryLoading = false;
        return loadMoreDiscoveries();
      }
    } catch (error) {
      if (requestToken === discoveryRequestToken) {
        if (discoverySentinel) discoverySentinel.textContent = "COULD NOT LOAD MORE. USE REFRESH TO TRY AGAIN.";
        if (status) status.textContent = safe(error.message);
      }
    } finally {
      if (requestToken === discoveryRequestToken) discoveryLoading = false;
    }
  }

  async function loadDiscoveries(source = "all") {
    const main = $("#discoveries"), status = $("#discover-status");
    if (!main) return;
    const requestToken = ++discoveryRequestToken;
    discoverySource = source;
    loadFeaturedHomeDiscoveries(source);
    discoveryPage = 1;
    discoveryLoading = false;
    discoveryExhausted = false;
    discoveryShown = new Set();
    if (discoveryObserver) discoveryObserver.disconnect();
    if (discoverySentinel?._astraObserver) discoverySentinel._astraObserver.disconnect();
    discoverySentinel = null;
    main.innerHTML = '<div class="loading-state">Refreshing your discovery stream…</div>';
    try {
      const raw = await window.ASTRA_API.discoveries(source, DISCOVERY_BATCH_SIZE, 1, true, activeDiscoveryInterests());
      if (requestToken !== discoveryRequestToken) return;
      const items = normalize(raw);
      // Previously viewed items remain available on a fresh visit; "less like this" is the only persistent hide action.
      const fresh = items.filter(item => !discoveryHidden.has(item.id));
      fresh.forEach(item => discoveryShown.add(item.id));
      main.innerHTML = "";
      const html = fresh.map(item => discoveryCard(item, true)).join("");
      if (html) main.insertAdjacentHTML("beforeend", html);
      discoveryPage = 2;
      if (items.length < DISCOVERY_BATCH_SIZE && source === "ESA") discoveryExhausted = true;
      ensureDiscoverySentinel(main);
      observeDiscoveryCards(main);
      if (status) status.textContent = fresh.length
        ? `${fresh.length} new discoveries · viewed items are remembered in this browser.`
        : "You've seen these observations. Finding more discoveries…";
      if (discoverySentinel) discoverySentinel.textContent = discoveryExhausted
        ? "YOU'RE CAUGHT UP. CHECK BACK AS NEW OBSERVATIONS ARRIVE."
        : "SCROLL TO CONTINUE EXPLORING";
      if (!fresh.length && !discoveryExhausted) loadMoreDiscoveries();
    } catch (error) {
      if (requestToken !== discoveryRequestToken) return;
      const message = `<div class="loading-state">${safe(error.message)}<br><br>The discovery sources may be temporarily unavailable. Please try refreshing.</div>`;
      main.innerHTML = message;
      if (status) status.textContent = "Discovery service unavailable.";
    }
  }
  renderDiscoveryPreferences();
  function showPage(id, options = {}) {
    const target = document.getElementById(id) ? id : "home";
    document.body.classList.toggle("investigation-mode", target === "investigate");
    document.body.classList.toggle("investigation-has-conversation", target === "investigate" && !!document.querySelector("#chat-messages .user-message"));
    Array.from(document.querySelectorAll(".page")).forEach(page => page.classList.toggle("active-page", page.id === target));
    Array.from(document.querySelectorAll(".main-nav a")).forEach(link => {
      const active = link.getAttribute("href") === `#${target}`;
      link.classList.toggle("active", active);
      if (active) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
    $(".main-nav")?.classList.remove("open");
    $(".menu-toggle")?.setAttribute("aria-expanded", "false");
    if (options.updateHistory && location.hash !== `#${target}`) {
      history.pushState({ astraPage: target }, "", `#${target}`);
    }
    window.scrollTo({ top: 0, behavior: "instant" });
    if (target === "discover") loadDiscoveries(currentSource);
    setHeroAutoplay(target === "home");
  }
  const heroSlides = [
    {
      image: "https://cdn.esawebb.org/archives/images/wallpaper2/weic2205a.jpg",
      title: "Explore the Universe.",
      emphasis: "Investigate the Unknown.",
      description: "Discover the science behind the cosmos through astronomical observations, trusted research, and evidence-grounded AI investigation.",
      caption: "DEEP FIELD — INFRARED OBSERVATION"
    },
    {
      image: "https://cdn.esawebb.org/archives/images/wallpaper4/pillarsofcreation_composite.jpg",
      title: "Discover Where",
      emphasis: "Stars Are Born.",
      description: "Look into stellar nurseries and explore how clouds of gas and dust become the stars that illuminate galaxies.",
      caption: "PILLARS OF CREATION — EAGLE NEBULA"
    },
    {
      image: "https://cdn.esawebb.org/archives/images/wallpaper4/potm2402a.jpg",
      title: "See the Universe",
      emphasis: "in a New Light.",
      description: "Explore distant galaxies through infrared observations that reveal stars, dust, and the structures hidden within cosmic light.",
      caption: "NGC 1559 — BARRED SPIRAL GALAXY"
    },
    {
      image: "https://cdn.esawebb.org/archives/images/wallpaper4/webb-first-deep-field.jpg",
      title: "Look Beyond",
      emphasis: "What We Know.",
      description: "Journey through a field of distant galaxies and investigate the remarkable scale, history, and evolution of the universe.",
      caption: "WEBB'S FIRST DEEP FIELD — SMACS 0723"
    },
    {
      image: "https://images-assets.nasa.gov/image/PIA12348/PIA12348~orig.jpg",
      title: "Witness the",
      emphasis: "Birth of Stars.",
      description: "Explore the luminous clouds and stellar nurseries where new stars begin their lives.",
      caption: "STELLAR NURSERY — NASA OBSERVATION"
    },
    {
      image: "https://images-assets.nasa.gov/image/PIA16884/PIA16884~orig.jpg",
      title: "A Universe of",
      emphasis: "Hidden Structures.",
      description: "Trace the vast structures, distant light, and galaxies that shape the observable cosmos.",
      caption: "DEEP SPACE STRUCTURES — NASA"
    },
    {
      image: "https://assets.science.nasa.gov/dynamicimage/assets/science/astro/universe/2023/09/Black_Hole_Face_on_View-1.png",
      title: "Enter the Realm",
      emphasis: "of Black Holes.",
      description: "Investigate gravity at its most extreme and the physics that shape the space around compact objects.",
      caption: "BLACK HOLE PHYSICS — NASA"
    },
    {
      image: "https://images-assets.nasa.gov/image/PIA22091/PIA22091~thumb.jpg",
      title: "Worlds Beyond",
      emphasis: "Our Solar System.",
      description: "Explore planetary systems and the search for worlds orbiting distant stars.",
      caption: "EXOPLANET EXPLORATION — NASA"
    },
    {
      image: "https://images-assets.nasa.gov/image/PIA17011/PIA17011~orig.jpg",
      title: "Follow the Light",
      emphasis: "Across Space.",
      description: "See how observations reveal the life cycles of stars and the environments around them.",
      caption: "COSMIC LIGHT — NASA"
    },
    {
      image: "https://images-assets.nasa.gov/image/PIA15017/PIA15017~orig.jpg",
      title: "Discover the",
      emphasis: "Scale of Everything.",
      description: "Take a wider view of the cosmos, from nearby stellar neighbourhoods to the distant universe.",
      caption: "COSMIC PERSPECTIVE — NASA"
    }
  ];
  const hero = $(".hero");
  const heroImages = hero ? Array.from(hero.querySelectorAll(".hero-image, .hero-image-next")) : [];
  const heroTitle = hero?.querySelector(".hero-content h1");
  const heroDescription = hero?.querySelector(".hero-content > p");
  const heroCaption = $("#hero-slide-caption");
  const heroCount = $("#hero-slide-count");
  const heroDots = Array.from(document.querySelectorAll(".hero-slide-dot"));
  let activeHeroSlide = 0;
  let heroTimer = null;

  const heroImageCache = new Map();
  let heroTransitionToken = 0;
  let heroCopyTimer = null;
  function preloadHeroImage(index) {
    if (heroImageCache.has(index)) return heroImageCache.get(index);
    const image = new Image();
    image.src = heroSlides[index].image;
    const ready = typeof image.decode === "function"
      ? image.decode().catch(() => undefined)
      : new Promise(resolve => {
          image.onload = resolve;
          image.onerror = resolve;
        });
    heroImageCache.set(index, ready);
    return ready;
  }
  function animateHeroCopy(element) {
    if (!element) return;
    element.classList.remove("hero-copy-exit", "hero-copy-enter");
    void element.offsetWidth;
    element.classList.add("hero-copy-enter");
  }
  function showHeroSlide(index) {
    if (!hero || heroImages.length < 2 || !heroTitle || !heroDescription) return;
    const nextIndex = (index + heroSlides.length) % heroSlides.length;
    const token = ++heroTransitionToken;
    const incoming = heroImages.find(image => !image.classList.contains("is-active"));
    const outgoing = heroImages.find(image => image.classList.contains("is-active"));
    if (!incoming || !outgoing || nextIndex === activeHeroSlide) return;
    preloadHeroImage(nextIndex).then(() => {
      if (token !== heroTransitionToken) return;
      incoming.style.backgroundImage = 'url("' + heroSlides[nextIndex].image + '")';
      [heroTitle, heroDescription, heroCaption, heroCount].forEach(element => {
        if (!element) return;
        element.classList.remove("hero-copy-enter");
        element.classList.add("hero-copy-exit");
      });
      window.clearTimeout(heroCopyTimer);
      requestAnimationFrame(() => {
        if (token !== heroTransitionToken) return;
        incoming.classList.add("is-active");
        outgoing.classList.remove("is-active");
      });
      heroCopyTimer = window.setTimeout(() => {
        if (token !== heroTransitionToken) return;
        const slide = heroSlides[nextIndex];
        heroTitle.innerHTML = safe(slide.title) + "<br><em>" + safe(slide.emphasis) + "</em>";
        heroDescription.textContent = slide.description;
        if (heroCaption) heroCaption.textContent = slide.caption;
        if (heroCount) heroCount.textContent = String(nextIndex + 1).padStart(2, "0") + " / " + String(heroSlides.length).padStart(2, "0");
        [heroTitle, heroDescription, heroCaption, heroCount].forEach(animateHeroCopy);
        activeHeroSlide = nextIndex;
        heroDots.forEach((dot, dotIndex) => {
          const selected = dotIndex === nextIndex;
          dot.classList.toggle("is-active", selected);
          if (selected) dot.setAttribute("aria-current", "true");
          else dot.removeAttribute("aria-current");
        });
        preloadHeroImage((nextIndex + 1) % heroSlides.length);
      }, 520);
    });
  }
  function stopHeroAutoplay() {
    if (heroTimer) window.clearInterval(heroTimer);
    heroTimer = null;
  }
  function startHeroAutoplay() {
    stopHeroAutoplay();
    if (!hero || document.hidden) return;
    heroTimer = window.setInterval(() => showHeroSlide(activeHeroSlide + 1), 5000);
  }
  function setHeroAutoplay(enabled) {
    if (enabled && !document.hidden) startHeroAutoplay();
    else stopHeroAutoplay();
  }
  heroSlides.forEach((slide, index) => { if (index !== 0) preloadHeroImage(index); });
  if (heroImages[0]) heroImages[0].style.backgroundImage = 'url("' + heroSlides[0].image + '")';
  if (heroImages[1]) heroImages[1].style.backgroundImage = 'url("' + heroSlides[1].image + '")';
  heroDots.forEach(dot => dot.addEventListener("click", () => {
    showHeroSlide(Number(dot.dataset.heroSlide));
    if (document.querySelector("#home.active-page")) startHeroAutoplay();
  }));
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stopHeroAutoplay();
    else if (document.querySelector("#home.active-page")) startHeroAutoplay();
  });
  if (document.querySelector("#home.active-page")) startHeroAutoplay();

  let currentSource = "all";
  document.addEventListener("click", event => {
    const origin = event.target instanceof Element ? event.target : null;
    const nav = origin?.closest('a[href^="#"]');
    if (nav) {
      const id = nav.getAttribute("href").slice(1);
      if (document.getElementById(id)) {
        event.preventDefault();
        showPage(id, { updateHistory: true });
      }
    }
    const refresh = origin?.closest("[data-refresh-feed]");
    if (refresh) { loadDiscoveries(currentSource); return; }
    const refreshEvents = origin?.closest("[data-refresh-events]");
    if (refreshEvents) { loadEvents(true); return; }
    const filter = origin?.closest("[data-source]");
    if (filter) { currentSource = filter.dataset.source; Array.from(document.querySelectorAll(".filter[data-source]")).forEach(b=>b.classList.toggle("active",b===filter)); loadDiscoveries(currentSource); }
    const prompt = origin?.closest("[data-prompt], [data-question]");
    if (prompt) {
      const q = prompt.dataset.prompt || prompt.dataset.question;
      $("#chat-input").value = q;
      showPage("investigate", { updateHistory: true });
      updateComposer();
      $("#chat-input").focus();
    }
  });
  $(".menu-toggle")?.addEventListener("click", () => {
    const nav = $(".main-nav");
    if (!nav) return;
    const open = nav.classList.toggle("open");
    $(".menu-toggle")?.setAttribute("aria-expanded", String(open));
  });
  window.addEventListener("hashchange", () => {
    showPage(location.hash.slice(1) || "home");
  });

  const chatForm = $("#chat-form"), chatInput = $("#chat-input"), chatMessages = $("#chat-messages"), chatStatus = $("#chat-status");
  const CHAT_STORAGE_KEY = "astra.investigation.conversation.v1";
  const chatHistory = [];
  const welcomeMarkup = $(".minimal-chat-empty")?.outerHTML || "";
  const memoryStatus = $("#memory-status");
  function saveChatHistory() {
    try {
      const compact = chatHistory.slice(-40).map(message => ({
        role: message.role,
        content: String(message.content || "").slice(0, 12000),
        sources: (message.sources || []).slice(0, 8),
        evidence: (message.evidence || []).slice(0, 8).map(item => ({
          content: String(item.content || "").slice(0, 1200),
          source: item.source || null,
          organization: item.organization || null,
          published: item.published || null,
          url: item.url || null
        }))
      }));
      localStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(compact));
      if (memoryStatus) memoryStatus.textContent = "CONVERSATION SAVED ON THIS BROWSER";
    } catch (_) {
      if (memoryStatus) memoryStatus.textContent = "BROWSER STORAGE UNAVAILABLE · THIS CHAT MAY NOT PERSIST";
    }
  }
  function restoreChatHistory() {
    try {
      const saved = JSON.parse(localStorage.getItem(CHAT_STORAGE_KEY) || "[]");
      if (!Array.isArray(saved)) return;
      saved.slice(-40).forEach(message => {
        if (!message || !["user", "assistant"].includes(message.role) || typeof message.content !== "string") return;
        const item = {
          role: message.role,
          content: message.content.slice(0, 12000),
          sources: Array.isArray(message.sources) ? message.sources.slice(0, 8) : [],
          evidence: Array.isArray(message.evidence) ? message.evidence.slice(0, 8) : []
        };
        chatHistory.push(item);
        appendMessage(item.role, item.content, item.sources, item.evidence, false);
      });
      if (chatHistory.length && memoryStatus) memoryStatus.textContent = "PREVIOUS CONVERSATION RESTORED FROM THIS BROWSER";
    } catch (_) {
      if (memoryStatus) memoryStatus.textContent = "SAVED CONVERSATION COULD NOT BE READ";
    }
  }
  const evidenceToggle = $("#evidence-toggle");
  const evidenceDrawer = $("#evidence-drawer");
  const evidenceContent = $("#evidence-content");
  const evidenceClose = $("#evidence-close");
  const evidenceBackdrop = $("#evidence-backdrop");
  function setEvidenceOpen(open) {
    evidenceDrawer?.classList.toggle("is-open", open);
    evidenceBackdrop?.classList.toggle("is-open", open);
    evidenceDrawer?.setAttribute("aria-hidden", String(!open));
    evidenceToggle?.setAttribute("aria-expanded", String(open));
  }
  function renderEvidencePanel(sources) {
    if (!evidenceContent) return;
    evidenceContent.replaceChildren();
    if (!Array.isArray(sources) || !sources.length) {
      const empty = document.createElement("p");
      empty.className = "evidence-empty";
      empty.textContent = "No sources were attached to the latest response. ASTRA should not imply that an unlisted source supports a claim.";
      evidenceContent.appendChild(empty);
      return;
    }
    sources.forEach((source, index) => {
      const title = typeof source === "string" ? source : (source.title || source.name || source.source || "Scientific source");
      const url = typeof source === "object" ? (source.url || source.source_url || "") : "";
      const item = document.createElement("article");
      item.className = "evidence-item";
      const heading = document.createElement("strong");
      heading.textContent = title;
      const meta = document.createElement("small");
      meta.textContent = "RETRIEVED SOURCE / " + String(index + 1).padStart(2, "0");
      item.append(heading, meta);
      if (url && /^https?:\/\//i.test(url)) {
        const link = document.createElement("a");
        link.href = url; link.target = "_blank"; link.rel = "noopener noreferrer";
        link.textContent = "OPEN ORIGINAL SOURCE ↗";
        item.appendChild(link);
      }
      evidenceContent.appendChild(item);
    });
  }
  evidenceToggle?.addEventListener("click", () => setEvidenceOpen(!evidenceDrawer?.classList.contains("is-open")));
  evidenceClose?.addEventListener("click", () => setEvidenceOpen(false));
  evidenceBackdrop?.addEventListener("click", () => setEvidenceOpen(false));
  window.addEventListener("keydown", event => { if (event.key === "Escape") setEvidenceOpen(false); });
  $("#scene-toggle")?.addEventListener("click", () => window.dispatchEvent(new CustomEvent("astra:scene-toggle")));
  function appendMessage(role, content, sources = [], evidence = [], persist = true) {
    const node = document.createElement("article");
    node.className = role === "user" ? "user-message" : "assistant-message";
    const label = role === "user" ? "YOUR QUESTION" : "ASTRA / SCIENTIFIC RESPONSE";
    if (role === "user") {
      $(".research-welcome")?.remove();
      $(".minimal-chat-empty")?.remove();
      document.body.classList.add("investigation-has-conversation");
    }
    node.innerHTML = `<span class="message-label">${label}</span>` + (role === "assistant" ? `<div class="assistant-response-content">${renderAssistantMarkdown(content)}</div>` : `<p>${safe(content).replace(/\n/g,"<br>")}</p>`);
    if (role === "assistant") {
      const actions = document.createElement("div");
      actions.className = "assistant-message-actions";
      actions.innerHTML = '<button type="button" data-copy-response> COPY RESPONSE </button>';
      node.appendChild(actions);
    }

    if (role !== "user") {
      renderEvidencePanel(sources);
      const items = Array.isArray(evidence) ? evidence : [];
      if (items.length) {
        const section = document.createElement("section");
        section.className = "research-evidence";
        const heading = document.createElement("h4");
        heading.textContent = "EVIDENCE / RETRIEVED RESEARCH";
        section.appendChild(heading);
        items.slice(0, 8).forEach((item, index) => {
          const card = document.createElement("article");
          card.className = "research-evidence-card";
          const meta = document.createElement("span");
          meta.className = "research-evidence-meta";
          meta.textContent = [item.organization || "Research source", item.published || ""].filter(Boolean).join(" · ");
          const title = document.createElement("h5");
          title.textContent = item.source || "Scientific source";
          const summary = document.createElement("p");
          const raw = String(item.content || "");
          summary.textContent = raw.length > 560 ? raw.slice(0, 560).trimEnd() + "…" : raw;
          card.append(meta, title, summary);
          if (item.url && /^https?:\/\//i.test(item.url)) {
            const link = document.createElement("a");
            link.href = item.url;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            link.textContent = "OPEN ORIGINAL SOURCE ↗";
            card.appendChild(link);
          }
          section.appendChild(card);
        });
        node.appendChild(section);
      } else if (sources.length) {
        const sourceBox = document.createElement("div");
        sourceBox.className = "source-list";
        const title = document.createElement("strong");
        title.textContent = "SOURCE LINKS";
        sourceBox.appendChild(title);
        sources.forEach(source => {
          const name = typeof source === "string" ? source : (source.title || "Scientific source");
          const url = typeof source === "object" ? source.url : "";
          const link = document.createElement(url ? "a" : "span");
          link.textContent = name;
          if (url && /^https?:\/\//i.test(url)) {
            link.href = url; link.target = "_blank"; link.rel = "noopener noreferrer";
          }
          sourceBox.appendChild(link);
        });
        node.appendChild(sourceBox);
      }
    }
    chatMessages.appendChild(node);
    if (persist) {
      chatHistory.push({ role, content, sources, evidence });
      if (chatHistory.length > 40) chatHistory.splice(0, chatHistory.length - 40);
      saveChatHistory();
    }
    if (role !== "user" && window.MathJax?.typesetPromise) {
      window.MathJax.typesetPromise([node]).catch(() => {});
    }
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }
  const charCount = $("#chat-char-count");
  const sendButton = chatForm.querySelector('button[type="submit"]');
  function updateComposer() {
    if (charCount) charCount.textContent = `${chatInput.value.length} / 1000`;
    chatInput.style.height = "auto";
    chatInput.style.height = Math.min(chatInput.scrollHeight, 168) + "px";
    if (sendButton) sendButton.disabled = !chatInput.value.trim() || sendButton.dataset.busy === "true";
  }
  chatInput.addEventListener("input", updateComposer);
  chatInput.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); if (!sendButton.disabled) chatForm.requestSubmit(); }
  });
  chatMessages.addEventListener("click", async event => {
    const copyButton = event.target.closest("[data-copy-response]");
    if (!copyButton) return;
    const response = copyButton.closest(".assistant-message");
    const textToCopy = response?.querySelector(".assistant-response-content")?.innerText || "";
    if (!textToCopy) return;
    try {
      await navigator.clipboard.writeText(textToCopy);
      copyButton.textContent = "COPIED";
      window.setTimeout(() => { copyButton.textContent = "COPY RESPONSE"; }, 1600);
    } catch (_) {
      copyButton.textContent = "COPY UNAVAILABLE";
      window.setTimeout(() => { copyButton.textContent = "COPY RESPONSE"; }, 1800);
    }
  });
  chatForm.addEventListener("submit", async event => {
    event.preventDefault();
    const question = chatInput.value.trim();
    if (!question || sendButton?.dataset.busy === "true") return;
    appendMessage("user", question);
    chatInput.value = "";
    updateComposer();
    chatStatus.textContent = "ASTRA is examining your question…";
    if (sendButton) { sendButton.disabled = true; sendButton.dataset.busy = "true"; sendButton.setAttribute("aria-label", "Investigating…"); }
    const pending = document.createElement("div");
    pending.className = "investigation-pending";
    pending.setAttribute("role", "status");
    pending.innerHTML = '<span class="pending-orbit"></span><span><strong>Investigating your question</strong><small>Retrieving relevant context and preparing a scientific explanation…</small></span>';
    chatMessages.appendChild(pending);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    try {
      const result = await window.ASTRA_API.investigate(question, chatHistory.slice(0, -1));
      const answer = result.answer || result.response || "The service returned no answer.";
      const sources = result.sources || result.evidence || [];
      pending.remove();
      appendMessage("assistant", answer, Array.isArray(sources) ? sources : [], Array.isArray(result.evidence) ? result.evidence : []);
      chatStatus.textContent = "Response ready · Review the evidence and original sources below.";
    } catch (error) {
      pending.remove();
      appendMessage("assistant", `I couldn't complete this investigation. ${error.message || "The service may be temporarily unavailable."}\\n\\nPlease try again in a moment.`);
      chatStatus.textContent = "The request could not be completed. Your question is still available above.";
    } finally {
      if (sendButton) { sendButton.dataset.busy = "false"; sendButton.disabled = !chatInput.value.trim(); sendButton.setAttribute("aria-label", "Send message"); }
      chatInput.focus();
    }
  });
  restoreChatHistory();
  $("#new-chat-button")?.addEventListener("click", () => {
    if (!chatHistory.length) return;
    if (!window.confirm("Start a new ASTRA conversation? This clears the saved conversation from this browser.")) return;
    chatHistory.length = 0;
    try { localStorage.removeItem(CHAT_STORAGE_KEY); } catch (_) {}
    chatMessages.innerHTML = welcomeMarkup;
    document.body.classList.remove("investigation-has-conversation");
    renderEvidencePanel([]);
    if (memoryStatus) memoryStatus.textContent = "NEW CONVERSATION · MEMORY CLEARED";
    chatStatus.textContent = "A new investigation is ready. ASTRA will no longer use the previous conversation.";
    updateComposer();
    chatInput.focus();
  });
  updateComposer();

 
async function loadEvents(forceRefresh = false) {
    const targets = [$("#events-list"), $("#home-events")].filter(Boolean);
    targets.forEach(target => { target.innerHTML = '<div class="loading-state">Loading the latest astronomy calendar…</div>'; });
    try {
      const result = await window.ASTRA_API.events(forceRefresh);
      const events = Array.isArray(result.events) ? result.events : [];
      const markup = events.length ? events.map(event => `
        <article class="event-row">
          <span class="event-date">${safe(event.date)}</span>
          <div>
            <h3>${safe(event.name)}</h3>
            <p>${safe(event.description)}</p>
            <a href="${safe(event.url)}" target="_blank" rel="noopener noreferrer">EVENT DETAILS ↗</a>
          </div>
          <span class="event-type">${safe(event.type)}</span>
        </article>
      `).join("") : '<div class="loading-state">No upcoming events are currently listed. Check the calendar again soon.</div>';
      targets.forEach(target => { target.innerHTML = markup; });
      const status = $("#events-status");
      if (status) {
        const updated = result.updated_at ? new Date(result.updated_at).toLocaleString() : "just now";
        status.textContent = `Calendar source: ${result.source || "Astronomy calendar"} · Checked ${updated}${result.stale ? " · Showing the last cached update" : ""}`;
      }
    } catch (error) {
      const message = '<div class="loading-state">The live event feed is temporarily unavailable. Please try refreshing in a moment.</div>';
      targets.forEach(target => { target.innerHTML = message; });
      const status = $("#events-status");
      if (status) status.textContent = error.message;
    }
  }

loadEvents();

  const questions=[
    {topic:"dark",q:"Why do astronomers infer the presence of dark matter?",a:["It emits bright visible light","Its gravitational effects influence visible matter and light","It blocks all electromagnetic radiation"],correct:1,why:"Galaxy rotation patterns and gravitational lensing show gravitational effects that visible matter alone cannot fully explain.",concept:"Dark matter is inferred through its gravitational influence; it has not been directly observed emitting light."},
    {topic:"planet",q:"What does the transit method detect when searching for exoplanets?",a:["A small, periodic dip in a star's brightness","Radio signals emitted by the planet","A permanent change in the star's colour"],correct:0,why:"When a planet passes in front of its star from our viewpoint, it blocks a small fraction of the starlight. Repeated dips can reveal an orbiting planet.",concept:"Transit photometry measures changes in a star's observed brightness over time."},
    {topic:"gravity",q:"What is the event horizon of a black hole?",a:["The visible edge of its accretion disk","The boundary beyond which escape is impossible","The region where new stars begin to form"],correct:1,why:"Inside the event horizon, the paths through space-time lead inward; even light cannot escape to a distant observer.",concept:"The event horizon is a causal boundary, not a solid surface."},
    {topic:"planet",q:"What can astronomers learn by analysing the spectrum of a distant object?",a:["Its exact age in every case","Only its distance from Earth","Clues about chemical composition, temperature and motion"],correct:2,why:"Atoms and molecules interact with light at characteristic wavelengths. Spectral features can reveal composition, while shifts and shape provide other physical clues.",concept:"Spectroscopy turns light into evidence about the physical properties of astronomical objects."},
    {topic:"gravity",q:"What do gravitational waves represent?",a:["Ripples in space-time","Variations in Earth's magnetic field","Streams of visible light from distant galaxies"],correct:0,why:"Gravitational waves are disturbances in space-time generated by accelerating masses, such as pairs of orbiting black holes or neutron stars.",concept:"Gravitational-wave observatories measure tiny changes caused by passing distortions in space-time."}
  ];
  const topicNames={all:"Cosmic reasoning",dark:"Dark matter",planet:"Worlds beyond",gravity:"Gravity & extremes"};
  let activeTopic="all",quizSet=[],quizIndex=0,score=0,answered=false,attempted=0;
  function beginLab(topic=activeTopic){
    activeTopic=topic;quizSet=topic==="all"?questions:[...questions.filter(q=>q.topic===topic)];
    quizIndex=0;score=0;attempted=0;answered=false;
    Array.from(document.querySelectorAll("#lab-topics .lab-topic")).forEach(b=>b.classList.toggle("active",b.dataset.topic===topic));
    $("#lab-quiz-title").textContent=topicNames[topic];
    $("#lab-quiz-description").textContent=topic==="all"?"Five questions across astronomy. Immediate feedback. Evidence-led explanations.":quizSet.length+" focused questions · Instant feedback · Scientific context";
    renderQuiz();
  }
  function renderQuiz(){
    const area=$("#quiz-area");if(!area)return;
    $("#lab-score").textContent=score+" / "+quizSet.length;
    $("#lab-progress-fill").style.width=(attempted/quizSet.length*100)+"%";
    $("#lab-progress-caption").textContent=attempted===0?"Mission not started":attempted+" of "+quizSet.length+" questions attempted";
    if(quizIndex>=quizSet.length){
      const pct=Math.round(score/quizSet.length*100);
      const level=pct===100?"Outstanding command of the subject":pct>=60?"Strong progress — keep investigating":"A useful starting point for your next study session";
      area.innerHTML=`<div class="lab-result"><span class="eyebrow">MISSION REPORT / COMPLETE</span><div class="lab-result-score">${score}<small> / ${quizSet.length}</small></div><h3>${pct}% accuracy</h3><p>${level}</p><div class="lab-result-track"><i style="width:${pct}%"></i></div><p class="lab-result-note">Your score reflects correct answers in this session. Revisit the explanations to strengthen your understanding.</p><button class="button button-light" id="quiz-restart">REPEAT MISSION <span>↻</span></button></div>`;
      $("#lab-progress-caption").textContent="Mission complete · "+pct+"% accuracy";return;
    }
    const q=quizSet[quizIndex];answered=false;
    area.innerHTML=`<div class="lab-question-top"><span class="quiz-progress">QUESTION ${String(quizIndex+1).padStart(2,"0")} / ${quizSet.length}</span><span class="lab-topic-tag">${topicNames[q.topic]}</span></div><div class="lab-question-track">${quizSet.map((_,i)=>`<i class="${i<quizIndex?"done":i===quizIndex?"current":""}"></i>`).join("")}</div><h3 class="quiz-question">${q.q}</h3><div class="lab-answer-list">${q.a.map((a,i)=>`<button class="quiz-option" data-answer="${i}"><span class="answer-letter">${String.fromCharCode(65+i)}</span><span>${a}</span><span class="answer-mark"></span></button>`).join("")}</div><div id="quiz-feedback" aria-live="polite"></div><div class="lab-question-footer"><span>SELECT ONE ANSWER</span><span>${quizIndex+1} OF ${quizSet.length}</span></div>`;
    $$(".quiz-option",area).forEach(button=>button.addEventListener("click",()=>{
      if(answered)return;answered=true;attempted++;
      const chosen=Number(button.dataset.answer),correct=chosen===q.correct;if(correct)score++;
      $$(".quiz-option",area).forEach((b,i)=>{b.disabled=true;if(i===q.correct)b.classList.add("answer-correct");else if(i===chosen)b.classList.add("answer-incorrect");});
      $("#lab-score").textContent=score+" / "+quizSet.length;$("#lab-progress-fill").style.width=(attempted/quizSet.length*100)+"%";$("#lab-progress-caption").textContent=attempted+" of "+quizSet.length+" questions attempted";
      $("#quiz-feedback").innerHTML=`<div class="lab-feedback ${correct?"is-correct":"is-incorrect"}"><div class="lab-feedback-heading">${correct?"✓  CORRECT ANALYSIS":"↗  REVIEW THE EVIDENCE"}</div><p>${q.why}</p><div class="lab-concept"><strong>KEY CONCEPT</strong><span>${q.concept}</span></div><button class="button button-light" id="quiz-next">${quizIndex===quizSet.length-1?"VIEW MISSION REPORT":"CONTINUE"} <span>→</span></button></div>`;
      $("#quiz-next").addEventListener("click",()=>{quizIndex++;renderQuiz()});
    }));
  }
  $("#lab-topics")?.querySelectorAll("[data-topic]").forEach(b=>b.addEventListener("click",()=>beginLab(b.dataset.topic)));
  $("#quiz-area")?.addEventListener("click",e=>{if(e.target.closest("#quiz-restart"))beginLab(activeTopic)});
  beginLab();
  loadDiscoveries("all");
  const initial = location.hash.slice(1);
  showPage(initial || "home");

  // Subtle entrance reveals for editorial sections and content cards.
  if ("IntersectionObserver" in window && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const revealTargets = Array.from(document.querySelectorAll(".section-heading, .intro-strip, .feature-story, .domain-card, .science-card, .mystery-banner, .lab-preview, .event-row"));
    revealTargets.forEach(element => element.classList.add("astra-reveal"));
    const revealObserver = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add("astra-visible");
          revealObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -35px 0px" });
    revealTargets.forEach(element => revealObserver.observe(element));
  }

})();