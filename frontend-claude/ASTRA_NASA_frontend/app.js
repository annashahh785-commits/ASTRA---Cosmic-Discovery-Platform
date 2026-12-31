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
    const list = Array.isArray(items) ? items : (items.items || items.results || items.discoveries || items.data || []);
    return list.map((item, index) => ({
      title: item.title || item.name || "Astronomical observation",
      description: item.description || item.summary || "Explore this observation and its scientific context.",
      source: item.source || item.organization || "ASTRA",
      date: item.date || item.published || "",
      image_url: item.image_url || "",
      source_url: item.source_url || item.url || item.link || "",
      category: item.category || "general",
      publisher_type: item.publisher_type || "official",
      content_type: item.content_type || "news"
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

  const discoveryState = { source: "all", category: "all", type: "all", q: "", sort: "newest", offset: 0, limit: 12, hasMore: true, loading: false, requestId: 0 };
  let discoveryObserver = null;
  function currentDiscoveryFilters() {
    return {
      source: $("#discover-source")?.value || discoveryState.source,
      category: $("#discover-category")?.value || discoveryState.category,
      type: $("#discover-type")?.value || discoveryState.type,
      q: $("#discover-search")?.value.trim() || "",
      sort: $("#discover-sort")?.value || discoveryState.sort
    };
  }
  function discoveryCard(item) {
    const description = String(item.description || "");
    const image = item.image_url && /^https:\/\//i.test(item.image_url) ? item.image_url : "";
    const link = item.source_url && /^https:\/\//i.test(item.source_url) ? item.source_url : "";
    const preview = description.slice(0, 220);
    return `
      <article class="discovery-card">
        ${image ? `<img class="discovery-image" src="${safe(image)}" alt="" loading="lazy" decoding="async">` : '<div class="discovery-image discovery-image-placeholder" aria-hidden="true"></div>'}
        <div class="discovery-copy">
          <div class="discovery-meta"><span>${safe(item.source || "ASTRA")}</span><span>${safe(item.date || "Date unavailable")}</span></div>
          <span class="discovery-category">${safe(String(item.category || "general").replace(/-/g, " "))} · ${safe(item.publisher_type || "publisher")}</span>
          <h3>${safe(item.title)}</h3>
          <p>${safe(preview)}${description.length > 220 ? "…" : ""}</p>
          ${description.length > 220 ? `<details class="discovery-details"><summary>Read full summary</summary><p>${safe(description)}</p></details>` : ""}
          ${link ? `<a href="${safe(link)}" target="_blank" rel="noopener noreferrer">READ ORIGINAL SOURCE ↗</a>` : '<span class="tag">SOURCE LINK UNAVAILABLE</span>'}
        </div>
      </article>`;
  }
  async function loadDiscoveries({ reset = true, refresh = false } = {}) {
    const main = $("#discoveries"), home = $("#home-discoveries"), status = $("#discover-status");
    if (!main) return;
    if (reset) {
      discoveryState.offset = 0;
      discoveryState.hasMore = true;
      discoveryState.requestId += 1;
      discoveryState.loading = false;
      main.innerHTML = '<div class="loading-state">Retrieving discoveries from connected space sources…</div>';
    }
    if (discoveryState.loading) return;
    const requestId = discoveryState.requestId;
    discoveryState.loading = true;
    const loadButton = $("#discover-load-more");
    if (loadButton) loadButton.disabled = true;
    try {
      const filters = currentDiscoveryFilters();
      Object.assign(discoveryState, filters);
      const result = await window.ASTRA_API.discoveries({ ...filters, offset: discoveryState.offset, limit: discoveryState.limit, refresh });
      if (requestId !== discoveryState.requestId) return;
      const sourceSelect = $("#discover-source");
      if (sourceSelect && Array.isArray(result.sources)) {
        const selectedSource = filters.source;
        const options = result.sources.map(source => '<option value="' + safe(source) + '">' + safe(source) + '</option>').join("");
        sourceSelect.innerHTML = '<option value="all">All publishers</option>' + options;
        sourceSelect.value = result.sources.includes(selectedSource) ? selectedSource : "all";
        discoveryState.source = sourceSelect.value;
      }
      const items = normalize(result);
      const html = items.map(discoveryCard).join("");
      if (reset) main.innerHTML = html || '<div class="loading-state">No discoveries match these filters. Try broadening your search.</div>';
      else if (html) main.insertAdjacentHTML("beforeend", html);
      discoveryState.offset = Number(result.offset || 0) + items.length;
      discoveryState.hasMore = Boolean(result.has_more);
      if (loadButton) {
        loadButton.hidden = !discoveryState.hasMore;
        loadButton.disabled = false;
      }
      if (status) status.textContent = `${result.total ?? items.length} matching items · ${items.length} loaded in this request · Feed refreshes from available publishers periodically.`;
      if (home && reset) home.innerHTML = items.slice(0, 3).map(discoveryCard).join("") || '<div class="loading-state">No featured discoveries are available right now.</div>';
    } catch (error) {
      if (requestId !== discoveryState.requestId) return;
      if (reset) main.innerHTML = `<div class="loading-state">${safe(error.message)}. Please try refreshing the feed.</div>`;
      if (status) status.textContent = "The discovery service is temporarily unavailable.";
      if (loadButton) loadButton.hidden = true;
    } finally {
      if (requestId === discoveryState.requestId) {
        discoveryState.loading = false;
        if (loadButton) loadButton.disabled = false;
      }
    }
  }
  function setupDiscoveryFeed() {
    const form = $("#discover-filters");
    form?.addEventListener("submit", event => { event.preventDefault(); loadDiscoveries({ reset: true }); });
    ["#discover-source", "#discover-category", "#discover-type", "#discover-sort"].forEach(selector => {
      $(selector)?.addEventListener("change", () => loadDiscoveries({ reset: true }));
    });
    $("#discover-clear")?.addEventListener("click", () => {
      ["#discover-source", "#discover-category", "#discover-type", "#discover-sort"].forEach(selector => { if ($(selector)) $(selector).selectedIndex = 0; });
      if ($("#discover-search")) $("#discover-search").value = "";
      loadDiscoveries({ reset: true });
    });
    $("#discover-load-more")?.addEventListener("click", () => loadDiscoveries({ reset: false }));
    if ("IntersectionObserver" in window && $("#discover-load-more")) {
      discoveryObserver?.disconnect();
      discoveryObserver = new IntersectionObserver(entries => {
        if (entries.some(entry => entry.isIntersecting) && discoveryState.hasMore && !discoveryState.loading) {
          loadDiscoveries({ reset: false });
        }
      }, { rootMargin: "500px 0px" });
      discoveryObserver.observe($("#discover-load-more"));
    }
  }
  function showPage(id) {
    const target = document.getElementById(id) ? id : "home";
    document.body.classList.toggle("investigation-mode", target === "investigate");
    $$(".page").forEach(page => page.classList.toggle("active-page", page.id === target));
    $$(".main-nav a").forEach(link => link.classList.toggle("active", link.getAttribute("href") === `#${target}`));
    $(".main-nav").classList.remove("open");
    $(".menu-toggle").setAttribute("aria-expanded","false");
    window.scrollTo({top:0,behavior:"instant"});
    if (target === "discover") loadDiscoveries({ reset: true });
  }
  setupDiscoveryFeed();
  document.addEventListener("click", event => {
    const nav = event.target.closest('a[href^="#"]');
    if (nav) { const id = nav.getAttribute("href").slice(1); if (document.getElementById(id)) { event.preventDefault(); history.replaceState(null,"",`#${id}`); showPage(id); } }
    const refresh = event.target.closest("[data-refresh-feed]");
    if (refresh) { loadDiscoveries({ reset: true, refresh: true }); return; }
    const refreshEvents = event.target.closest("[data-refresh-events]");
    if (refreshEvents) { loadEvents(true); return; }
    const prompt = event.target.closest("[data-prompt], [data-question]");
    if (prompt) { const q = prompt.dataset.prompt || prompt.dataset.question; $("#chat-input").value=q; history.replaceState(null,"","#investigate"); showPage("investigate"); $("#chat-input").focus(); }
  });
  $(".menu-toggle").addEventListener("click", () => { const open=$(".main-nav").classList.toggle("open"); $(".menu-toggle").setAttribute("aria-expanded",String(open)); });

  const chatForm = $("#chat-form"), chatInput = $("#chat-input"), chatMessages = $("#chat-messages"), chatStatus = $("#chat-status");
  function appendMessage(role, content, sources = []) {
    const node = document.createElement("div"); node.className = role === "user" ? "user-message" : "assistant-message";
    const label = role === "user" ? "YOUR QUESTION" : "ASTRA / RESPONSE";
    if (role === "user") $(".intelligence-welcome")?.remove();
    node.innerHTML = `<span class="message-label">${label}</span>` + (role === "assistant" ? renderAssistantMarkdown(content) : `<p>${safe(content).replace(/\n/g,"<br>")}</p>`);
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
  chatInput.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); chatForm.requestSubmit(); }
  });
  chatForm.addEventListener("submit", async event => {
    event.preventDefault(); const question=chatInput.value.trim(); if(question.length<3)return;
    appendMessage("user",question); chatInput.value=""; chatStatus.textContent="Retrieving evidence and generating a response…";
    const submit=chatForm.querySelector("button"); submit.disabled=true; submit.setAttribute("aria-label","Investigating…");
    try {
      const result=await window.ASTRA_API.investigate(question);
      const answer=result.answer || result.response || "The service returned no answer.";
      const sources=result.sources || result.evidence || [];
      appendMessage("assistant",answer,Array.isArray(sources)?sources:[]);
      chatStatus.textContent="Response received. Review the source references and verify important claims at origin.";
    } catch(error) { appendMessage("assistant",`Investigation could not be completed: ${error.message}`); chatStatus.textContent="Backend request failed."; }
    finally { submit.disabled=false; submit.setAttribute("aria-label","Send question"); }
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
    $$("#lab-topics .lab-topic").forEach(b=>b.classList.toggle("active",b.dataset.topic===topic));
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
  loadDiscoveries({ reset: true });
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