(() => {
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const fallbackImages = [
    "https://cdn.esawebb.org/archives/images/wallpaper2/weic2205a.jpg",
    "https://images-assets.nasa.gov/image/PIA16884/PIA16884~orig.jpg",
    "https://images-assets.nasa.gov/image/PIA15017/PIA15017~orig.jpg"
  ];
  const safe = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const imageFor = (item, index) => {
  const image = item.image_url;

  if (image && /^https?:\/\//i.test(image)) {
    return image;
  }

  return fallbackImages[index % fallbackImages.length];
};
  function normalize(items) {
    const list = Array.isArray(items) ? items : (items.results || items.discoveries || items.data || []);
    return list.map((item, index) => ({
      title: item.title || item.name || "Astronomical observation",
      description: item.description || item.summary || "Explore this observation and its scientific context.",
      source: item.source || item.organization || "ASTRA",
      date: item.date || item.published || "",
      image_url: imageFor(item, index),
      source_url: item.source_url || item.url || item.link || ""
    }));
  }
  
function discoveryCard(item) {
    const description = String(item.description || "");
    const preview = description.slice(0, 190);

    const fullDescription = description.length > 190
        ? `
            <details class="discovery-details">
                <summary>READ FULL DESCRIPTION</summary>
                <p>${safe(description)}</p>
            </details>
        `
        : "";

    return `
        <article class="discovery-card">
            <div class="discovery-image"
                 style="background-image:url('${safe(item.image_url).replace(/['()]/g, "")}')">
            </div>

            <div class="discovery-copy">
                <div class="discovery-meta">
                    <span>${safe(item.source).toUpperCase()}</span>
                    <span>${safe(item.date)}</span>
                </div>

                <h3>${safe(item.title)}</h3>

                <p>
                    ${safe(preview)}${description.length > 190 ? "…" : ""}
                </p>

                ${fullDescription}

                ${item.source_url
                    ? `<a href="${safe(item.source_url)}"
                         target="_blank"
                         rel="noopener noreferrer">
                         READ ORIGINAL SOURCE ↗
                       </a>`
                    : `<span class="tag">SOURCE LINK NOT PROVIDED</span>`
                }
            </div>
        </article>
    `;
}

  async function loadDiscoveries(source = "all") {
    const main = $("#discoveries"), home = $("#home-discoveries"), status = $("#discover-status");
    if (main) main.innerHTML = '<div class="loading-state">Retrieving observations from the ASTRA backend…</div>';
    if (home) home.innerHTML = '<div class="loading-state">Retrieving astronomical observations…</div>';
    try {
      const raw = await window.ASTRA_API.discoveries(source, 12);
      const items = normalize(raw);
      const html = items.length ? items.map(discoveryCard).join("") : '<div class="loading-state">No discoveries were returned by the backend.</div>';
      if (main) main.innerHTML = html;
      if (home) home.innerHTML = items.slice(0,3).map(discoveryCard).join("") || html;
      if (status) status.textContent = `${items.length} observations returned by the connected discovery service.`;
    } catch (error) {
      const message = `<div class="loading-state">${safe(error.message)}<br><br>Start the FastAPI backend, then refresh this page.</div>`;
      if (main) main.innerHTML = message;
      if (home) home.innerHTML = message;
      if (status) status.textContent = "Discovery service unavailable.";
    }
  }
  function showPage(id) {
    const target = document.getElementById(id) ? id : "home";
    $$(".page").forEach(page => page.classList.toggle("active-page", page.id === target));
    $$(".main-nav a").forEach(link => link.classList.toggle("active", link.getAttribute("href") === `#${target}`));
    $(".main-nav").classList.remove("open");
    $(".menu-toggle").setAttribute("aria-expanded","false");
    window.scrollTo({top:0,behavior:"instant"});
    if (target === "discover") loadDiscoveries(currentSource);
  }
  let currentSource = "all";
  document.addEventListener("click", event => {
    const nav = event.target.closest('a[href^="#"]');
    if (nav) { const id = nav.getAttribute("href").slice(1); if (document.getElementById(id)) { event.preventDefault(); history.replaceState(null,"",`#${id}`); showPage(id); } }
    const refresh = event.target.closest("[data-refresh-feed]");
    if (refresh) { loadDiscoveries(currentSource); return; }
    const refreshEvents = event.target.closest("[data-refresh-events]");
    if (refreshEvents) { loadEvents(true); return; }
    const filter = event.target.closest("[data-source]");
    if (filter) { currentSource = filter.dataset.source; $(".filter[data-source]").forEach(b=>b.classList.toggle("active",b===filter)); loadDiscoveries(currentSource); }
    const prompt = event.target.closest("[data-prompt], [data-question]");
    if (prompt) { const q = prompt.dataset.prompt || prompt.dataset.question; $("#chat-input").value=q; history.replaceState(null,"","#investigate"); showPage("investigate"); $("#chat-input").focus(); }
  });
  $(".menu-toggle").addEventListener("click", () => { const open=$(".main-nav").classList.toggle("open"); $(".menu-toggle").setAttribute("aria-expanded",String(open)); });

  const chatForm = $("#chat-form"), chatInput = $("#chat-input"), chatMessages = $("#chat-messages"), chatStatus = $("#chat-status");
  function appendMessage(role, content, sources = []) {
    const node = document.createElement("div"); node.className = role === "user" ? "user-message" : "assistant-message";
    const label = role === "user" ? "YOUR QUESTION" : "ASTRA / RESPONSE";
    node.innerHTML = `<span class="message-label">${label}</span><p>${safe(content).replace(/\n/g,"<br>")}</p>`;
    if (sources.length && role !== "user") {
      const sourceBox = document.createElement("div"); sourceBox.className="source-list"; sourceBox.innerHTML="<strong>RETRIEVED SOURCES</strong>";
      sources.forEach(source => {
        const title = typeof source === "string" ? source : (source.title || source.name || source.source || "Scientific source");
        const url = typeof source === "object" ? (source.url || source.source_url) : "";
        const a = document.createElement(url ? "a" : "span"); a.textContent = title;
        if (url) { a.href=url; a.target="_blank"; a.rel="noopener"; }
        sourceBox.appendChild(a);
      });
      node.appendChild(sourceBox);
    }
    chatMessages.appendChild(node); chatMessages.scrollTop=chatMessages.scrollHeight;
  }
  chatForm.addEventListener("submit", async event => {
    event.preventDefault(); const question=chatInput.value.trim(); if(question.length<3)return;
    appendMessage("user",question); chatInput.value=""; chatStatus.textContent="Retrieving evidence and generating a response…";
    const submit=chatForm.querySelector("button"); submit.disabled=true; submit.textContent="Investigating…";
    try {
      const result=await window.ASTRA_API.investigate(question);
      const answer=result.answer || result.response || "The service returned no answer.";
      const sources=result.sources || result.evidence || [];
      appendMessage("assistant",answer,Array.isArray(sources)?sources:[]);
      chatStatus.textContent="Response received. Review the source references and verify important claims at origin.";
    } catch(error) { appendMessage("assistant",`Investigation could not be completed: ${error.message}`); chatStatus.textContent="Backend request failed."; }
    finally { submit.disabled=false; submit.innerHTML='Submit question <span>↑</span>'; }
  });

 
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
    {q:"Why do astronomers infer the presence of dark matter?",a:["It emits bright visible light","Its gravitational effects influence visible matter and light","It blocks all electromagnetic radiation"],correct:1,why:"Evidence includes gravitational effects such as galaxy rotation patterns and gravitational lensing."},
    {q:"What does a transit method detect when searching for exoplanets?",a:["A small dip in a star's brightness","Radio signals from the planet","A change in the star's color only"],correct:0,why:"A planet passing in front of its star can cause a small, periodic decrease in observed brightness."},
    {q:"What is the event horizon of a black hole?",a:["The surface of its accretion disk","The boundary beyond which escape is impossible","The point where stars are born"],correct:1,why:"The event horizon is a boundary in space-time beyond which events cannot affect an outside observer."},
    {q:"What kind of information can a spectrum provide?",a:["Only an object's distance","Chemical composition, temperature, and motion clues","The exact age of every object"],correct:1,why:"Spectral lines and continuum features reveal physical properties, including composition, temperature, and motion."},
    {q:"What do gravitational waves measure?",a:["Ripples in space-time","Changes in Earth's magnetic field","Visible light from distant galaxies"],correct:0,why:"Gravitational waves are disturbances in space-time produced by accelerating massive objects."}
  ];
  let quizIndex=0,score=0,answered=false;
  function renderQuiz() {
    const area=$("#quiz-area"); if(quizIndex>=questions.length){area.innerHTML=`<p class="quiz-progress">ASSESSMENT COMPLETE</p><h3 class="quiz-question">You scored ${score} / ${questions.length}</h3><p class="quiz-feedback">Review the explanations and revisit any concepts that need strengthening.</p><button class="button button-light" id="quiz-restart">Try again <span>↻</span></button>`;$("#quiz-restart").addEventListener("click",()=>{quizIndex=0;score=0;answered=false;renderQuiz()});return;}
    const q=questions[quizIndex];answered=false;
    area.innerHTML=`<div class="quiz-progress">QUESTION ${String(quizIndex+1).padStart(2,"0")} / ${questions.length}</div><h3 class="quiz-question">${q.q}</h3><div>${q.a.map((a,i)=>`<button class="quiz-option" data-answer="${i}">${String.fromCharCode(65+i)}. ${a}</button>`).join("")}</div><div id="quiz-feedback"></div>`;
    $$(".quiz-option",area).forEach(button=>button.addEventListener("click",()=>{if(answered)return;answered=true;const correct=Number(button.dataset.answer)===q.correct;if(correct)score++;$$(".quiz-option",area).forEach((b,i)=>{b.disabled=true;if(i===q.correct)b.classList.add("selected")});$("#quiz-feedback").innerHTML=`<div class="quiz-feedback">${correct?"Correct.":"Not quite."} ${q.why}<br><br><button class="button button-light" id="quiz-next">${quizIndex===questions.length-1?"See result":"Next question"} <span>→</span></button></div>`;$("#quiz-next").addEventListener("click",()=>{quizIndex++;renderQuiz()});}));
  }
  renderQuiz(); loadDiscoveries("all");
  const initial=location.hash.slice(1); if(initial)showPage(initial);

  // Subtle entrance reveals for editorial sections and content cards.
  if ("IntersectionObserver" in window && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const revealTargets = $(".section-heading, .intro-strip, .feature-story, .domain-card, .science-card, .mystery-banner, .lab-preview, .event-row");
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