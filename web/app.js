import {
  formatDelta,
  renderComparisonModalSplitSvg,
  renderComparisonTable,
  renderComparisonTransitLoadSvg,
  renderModeShareBars,
  renderTopChains,
} from "./charts.js";
import { escapeHtml } from "./decoder.js";
import { LocalImporter } from "./local-import.js";
import { MODE_META, MobilityMap } from "./map.js";

const $ = (id) => document.getElementById(id);

const LAYER_SPECS = [
  { key: "aoi", label: "Sidi Maârouf AOI" },
  { key: "buildings", label: "Buildings" },
  { key: "landuse", label: "Landuse Zones" },
  { key: "roads", label: "Road Network" },
  { key: "busRoute", label: "Bus L300 Route" },
  { key: "tramTrack", label: "Tram T1 Track" },
  { key: "stations", label: "Stations & Bike Hubs" },
  { key: "trails", label: "Agent Trails" },
  { key: "osmTiles", label: "OSM Map Tiles (Online)" },
];

const appState = {
  manifest: null,
  staticLayers: null,
  scenarioCache: new Map(),
  activeScenarioId: "baseline",
  comparisonRefId: "baseline",
  localSession: null, // { bundle, summary, fileNames }
  loadSeq: 0, // Monotonic guard against out-of-order scenario fetches
  playing: false,
  timeSec: 4200, // Start at 08:10:00 morning peak
  durationSec: 10800,
  speed: 30,
  trailSec: 180,
  modes: { W: true, B: true, C: true, T: true },
  layers: {
    aoi: true,
    landuse: true,
    buildings: true,
    roads: true,
    busRoute: true,
    tramTrack: true,
    stations: true,
    trails: true,
    osmTiles: false,
  },
  selectedEntity: null,
  lastFrameMs: 0,
};

let mobilityMap = null;
let localImporter = null;

function formatClock(sec) {
  const baseSec = 7 * 3600 + Math.max(0, Math.min(appState.durationSec, Math.round(sec)));
  const hh = String(Math.floor(baseSec / 3600)).padStart(2, "0");
  const mm = String(Math.floor((baseSec % 3600) / 60)).padStart(2, "0");
  const ss = String(baseSec % 60).padStart(2, "0");
  return `${hh}:${mm}:${ss}`;
}

function setStatus(message) {
  const el = $("status-banner");
  if (!message) {
    el.hidden = true;
    el.textContent = "";
    return;
  }
  el.textContent = message;
  el.hidden = false;
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("casablanca-theme", theme);
  $("theme-icon-sun").hidden = theme !== "dark";
  $("theme-icon-moon").hidden = theme === "dark";
  if (mobilityMap) mobilityMap.setState({ theme });
}

function initTheme() {
  const saved = localStorage.getItem("casablanca-theme");
  const preferred =
    saved || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  applyTheme(preferred);
  $("theme-toggle").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    applyTheme(next);
  });
}

function getScenarioMeta(id) {
  return appState.manifest?.scenarios?.find((s) => s.id === id) || null;
}

function getActiveSummary() {
  if (appState.localSession) return appState.localSession.summary;
  return getScenarioMeta(appState.activeScenarioId)?.summary || null;
}

function renderScenarioCards() {
  const host = $("scenario-list");
  host.innerHTML = "";
  const baseline = getScenarioMeta("baseline")?.comparison;

  for (const scen of appState.manifest.scenarios) {
    const c = scen.comparison || {};
    const isSelected = !appState.localSession && scen.id === appState.activeScenarioId;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.role = "radio";
    btn.setAttribute("aria-checked", String(isSelected));
    btn.className = `scenario-option${isSelected ? " selected" : ""}`;

    const delta =
      scen.id === "baseline"
        ? "reference"
        : `${formatDelta(c.total_trips, baseline?.total_trips, " trips", 0).text} vs base`;

    btn.innerHTML = `
      <span class="scenario-option-top">
        <span class="scenario-option-title">${scen.shortLabel}</span>
        <span class="scenario-option-trips">${Math.round(c.total_trips ?? 0)} trips</span>
      </span>
      <span class="mini-stack" aria-hidden="true">
        <span style="width:${c.walking_pct || 0}%;background:${MODE_META.W.color}"></span>
        <span style="width:${c.bus_pct || 0}%;background:${MODE_META.B.color}"></span>
        <span style="width:${c.shared_bike_pct || 0}%;background:${MODE_META.C.color}"></span>
        <span style="width:${c.tram_pct || 0}%;background:${MODE_META.T.color}"></span>
      </span>
      <span class="scenario-option-meta">
        <span>MM ${Number(c.multimodal_pct ?? 0).toFixed(0)}%</span>
        <span>${delta}</span>
      </span>
    `;
    btn.addEventListener("click", () => selectScenario(scen.id));
    host.appendChild(btn);
  }
}

function renderModeToggles(activeCountsByMode = null) {
  const host = $("mode-filters");
  host.innerHTML = "";
  const summary = getActiveSummary();

  for (const code of ["W", "B", "C", "T"]) {
    const meta = MODE_META[code];
    const share = Number(summary?.mode_share_pct?.[meta.key] ?? 0);
    const live = activeCountsByMode ? activeCountsByMode[code] : null;
    const label = document.createElement("label");
    label.className = "toggle-row";
    label.innerHTML = `
      <input type="checkbox" ${appState.modes[code] ? "checked" : ""} data-mode="${code}" />
      <span class="mode-swatch" style="background:${meta.color}"></span>
      <span>${meta.label}</span>
      <span class="toggle-stat" data-mode-stat="${code}">${live !== null ? `${live} live · ` : ""}${share.toFixed(1)}%</span>
    `;
    label.querySelector("input").addEventListener("change", (ev) => {
      appState.modes[code] = ev.target.checked;
      mobilityMap.setState({ modes: appState.modes });
      renderRightPanel();
    });
    host.appendChild(label);
  }
}

function updateLiveModeStats(byMode) {
  const summary = getActiveSummary();
  for (const code of ["W", "B", "C", "T"]) {
    const el = document.querySelector(`[data-mode-stat="${code}"]`);
    if (!el) continue;
    const share = Number(summary?.mode_share_pct?.[MODE_META[code].key] ?? 0);
    el.textContent = `${byMode[code]} live · ${share.toFixed(1)}%`;
  }
}

function renderLayerToggles() {
  const host = $("layer-toggles");
  host.innerHTML = "";
  for (const spec of LAYER_SPECS) {
    const label = document.createElement("label");
    label.className = "toggle-row";
    label.innerHTML = `
      <input type="checkbox" ${appState.layers[spec.key] ? "checked" : ""} />
      <span>${spec.label}</span>
    `;
    label.querySelector("input").addEventListener("change", (ev) => {
      appState.layers[spec.key] = ev.target.checked;
      mobilityMap.setState({ layers: appState.layers });
    });
    host.appendChild(label);
  }
}

function renderKpiCards() {
  const host = $("kpi-grid");
  const summary = getActiveSummary();
  if (!summary) return;

  const baseCmp = getScenarioMeta("baseline")?.comparison || {};
  const isBaseline = !appState.localSession && appState.activeScenarioId === "baseline";

  const busRow = (summary.transit_occupancy || []).find((r) => r.mode === "Bus") || {};
  const tramRow = (summary.transit_occupancy || []).find((r) => String(r.mode).startsWith("Tram")) || {};

  const tripsDelta = isBaseline || appState.localSession
    ? { text: appState.localSession ? "local run" : "reference", cls: "" }
    : formatDelta(summary.total_trips, baseCmp.total_trips, " vs base", 0);
  const mmDelta = isBaseline || appState.localSession
    ? { text: `${summary.multimodal_trips ?? 0} trips`, cls: "" }
    : formatDelta(summary.multimodal_share_pct, baseCmp.multimodal_pct, " pp", 1);

  const busUtil = busRow.peak_utilization_pct != null ? `${Number(busRow.peak_utilization_pct).toFixed(1)}% cap` : "N/A";
  const tramUtil = tramRow.peak_utilization_pct != null ? `${Number(tramRow.peak_utilization_pct).toFixed(1)}% cap` : "N/A";

  const cards = [
    { label: "Total Trips", value: String(summary.total_trips ?? 0), delta: tripsDelta },
    { label: "Multimodal Share", value: `${Number(summary.multimodal_share_pct ?? 0).toFixed(1)}%`, delta: mmDelta },
    {
      label: "Bus L300 (Veh / Peak)",
      value: `${busRow.vehicles_dispatched ?? 0} / ${busRow.peak_passengers ?? 0}`,
      delta: { text: busUtil, cls: "" },
    },
    {
      label: "Tram T1 (Veh / Peak)",
      value: `${tramRow.vehicles_dispatched ?? 0} / ${tramRow.peak_passengers ?? 0}`,
      delta: { text: tramUtil, cls: "" },
    },
  ];

  host.innerHTML = cards
    .map(
      (c) => `
    <div class="kpi-card">
      <span class="kpi-label">${c.label}</span>
      <span class="kpi-value">${c.value}</span>
      <span class="kpi-delta ${c.delta.cls}">${c.delta.text}</span>
    </div>`
    )
    .join("");
}

function renderEntityInspector() {
  const host = $("entity-inspector");
  const sel = appState.selectedEntity;
  if (!sel) {
    host.innerHTML =
      '<p class="muted-copy">Click any Tram T1 station, Bus L300 stop, bike hub, or moving vehicle on the map to inspect live telemetry.</p>';
    return;
  }

  if (sel.kind === "vehicle") {
    const live = mobilityMap.getLiveVehicleState(sel.data.id, sel.data.m, appState.timeSec);
    const modeLabel = sel.data.m === "T" ? "Tramway T1" : "Bus L300";
    if (!live || live.inactive) {
      host.innerHTML = `<strong>${modeLabel} · Vehicle #${escapeHtml(sel.data.id)}</strong><p class="muted-copy">Not active on route at ${formatClock(appState.timeSec)}.</p>`;
      return;
    }
    const util = live.cap > 0 ? `${((live.pax / live.cap) * 100).toFixed(1)}%` : "N/A";
    host.innerHTML = `
      <strong>${modeLabel} · Vehicle #${escapeHtml(live.id)}</strong>
      <dl class="inspector-dl">
        <dt>Line</dt><dd>${escapeHtml(live.line)}</dd>
        <dt>On Board</dt><dd>${escapeHtml(live.pax)} / ${escapeHtml(live.cap)} (${util})</dd>
        <dt>Position</dt><dd>${live.lat.toFixed(4)}, ${live.lon.toFixed(4)}</dd>
        <dt>Clock</dt><dd>${formatClock(appState.timeSec)}</dd>
      </dl>
    `;
    return;
  }

  const st = sel.data;
  const kindTitle =
    sel.kind === "tramStation"
      ? "Tram T1 Station"
      : sel.kind === "busStation"
        ? "Bus L300 Stop"
        : "Shared Bike Hub";

  const { nearbyVehicles, nearbyCitizens } = mobilityMap.getNearbySummary(st.lon, st.lat, appState.timeSec);
  const vehText = nearbyVehicles.length
    ? nearbyVehicles.map((v) => `${escapeHtml(v.line)} #${escapeHtml(v.id)} (${escapeHtml(v.pax)} pax)`).join(", ")
    : "None within 60 m";

  host.innerHTML = `
    <strong>${escapeHtml(st.name)}</strong>
    <dl class="inspector-dl">
      <dt>Type</dt><dd>${kindTitle}</dd>
      <dt>${st.capacity ? "Capacity" : "Line"}</dt><dd>${st.capacity ? `${escapeHtml(st.capacity)} bikes` : escapeHtml(st.line || "—")}</dd>
      <dt>Coords</dt><dd>${st.lat.toFixed(4)}, ${st.lon.toFixed(4)}</dd>
      <dt>Vehicles ≤60m</dt><dd>${vehText}</dd>
      <dt>Citizens ≤100m</dt><dd>${nearbyCitizens} active</dd>
    </dl>
  `;
}

function renderRightPanel() {
  renderKpiCards();
  const summary = getActiveSummary();
  renderModeShareBars($("mode-share-bars"), summary, appState.modes, (code) => {
    // Clicking a bar toggles that mode cleanly
    appState.modes[code] = !appState.modes[code];
    mobilityMap.setState({ modes: appState.modes });
    renderModeToggles();
    renderRightPanel();
  });
  renderTopChains($("top-chains-list"), summary);
  renderEntityInspector();
}

function renderComparisonSection() {
  const scenarios = appState.manifest.scenarios;
  const activeId = appState.localSession ? "" : appState.activeScenarioId;
  renderComparisonTable(
    $("comparison-table").querySelector("tbody"),
    scenarios,
    activeId,
    appState.comparisonRefId,
    (id) => {
      selectScenario(id);
      const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      document.getElementById("workspace")?.scrollIntoView({ behavior: reduced ? "auto" : "smooth" });
    }
  );
  renderComparisonModalSplitSvg($("chart-modal-split"), $("chart-modal-hover"), scenarios, activeId);
  renderComparisonTransitLoadSvg($("chart-transit-load"), $("chart-transit-hover"), scenarios, activeId);
}

async function selectScenario(scenarioId) {
  const meta = getScenarioMeta(scenarioId);
  if (!meta) return;

  localImporter?.cancel(false);
  appState.localSession = null;
  appState.activeScenarioId = scenarioId;
  $("local-session-box").hidden = true;
  $("map-session-pill").textContent = "Verified Run";
  $("map-session-pill").classList.remove("local");
  $("overview-scenario-name").textContent = meta.label;
  $("overview-scenario-desc").textContent = meta.description;

  renderScenarioCards();
  renderModeToggles();
  renderRightPanel();
  renderComparisonSection();

  const mySeq = ++appState.loadSeq;
  if (appState.scenarioCache.has(scenarioId)) {
    mobilityMap.setScenarioData(appState.scenarioCache.get(scenarioId));
    renderEntityInspector();
    setStatus("");
    return;
  }

  setStatus(`Loading ${meta.label} trajectories…`);
  try {
    const resp = await fetch(`./${meta.dataFile}`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const bundle = await resp.json();
    appState.scenarioCache.set(scenarioId, bundle);

    // Guard against out-of-order async scenario switches
    if (mySeq !== appState.loadSeq || appState.localSession) return;
    mobilityMap.setScenarioData(bundle);
    renderEntityInspector();
    setStatus("");
  } catch (err) {
    if (mySeq === appState.loadSeq) {
      setStatus(`Failed to load ${meta.label}: ${err.message}`);
    }
  }
}

function updateClockUI() {
  const text = formatClock(appState.timeSec);
  $("map-clock-readout").textContent = text;
  $("overview-clock").textContent = text;
  $("time-scrubber").value = String(Math.round(appState.timeSec));
}

function setPlaying(shouldPlay) {
  appState.playing = shouldPlay;
  $("btn-play").setAttribute("aria-pressed", String(shouldPlay));
  $("icon-play").hidden = shouldPlay;
  $("icon-pause").hidden = !shouldPlay;
  $("play-label").textContent = shouldPlay ? "Pause" : "Play";
  if (shouldPlay) {
    appState.lastFrameMs = performance.now();
    requestAnimationFrame(tickPlayback);
  }
}

function tickPlayback(nowMs) {
  if (!appState.playing) return;
  const dtReal = Math.min(0.1, (nowMs - appState.lastFrameMs) / 1000);
  appState.lastFrameMs = nowMs;
  appState.timeSec += dtReal * appState.speed;
  if (appState.timeSec >= appState.durationSec) {
    appState.timeSec = appState.durationSec;
    setPlaying(false);
  }
  updateClockUI();
  mobilityMap.setState({ timeSec: appState.timeSec });
  if (appState.selectedEntity) renderEntityInspector();
  if (appState.playing) requestAnimationFrame(tickPlayback);
}

function bindPlaybackAndControls() {
  $("btn-play").addEventListener("click", () => {
    if (appState.timeSec >= appState.durationSec) appState.timeSec = 0;
    setPlaying(!appState.playing);
  });

  $("btn-step-back").addEventListener("click", () => {
    setPlaying(false);
    appState.timeSec = Math.max(0, appState.timeSec - 60);
    updateClockUI();
    mobilityMap.setState({ timeSec: appState.timeSec });
    if (appState.selectedEntity) renderEntityInspector();
  });

  $("btn-step-fwd").addEventListener("click", () => {
    setPlaying(false);
    appState.timeSec = Math.min(appState.durationSec, appState.timeSec + 60);
    updateClockUI();
    mobilityMap.setState({ timeSec: appState.timeSec });
    if (appState.selectedEntity) renderEntityInspector();
  });

  $("time-scrubber").addEventListener("input", (ev) => {
    setPlaying(false);
    appState.timeSec = Number(ev.target.value);
    updateClockUI();
    mobilityMap.setState({ timeSec: appState.timeSec });
    if (appState.selectedEntity) renderEntityInspector();
  });

  document.querySelectorAll("[data-speed]").forEach((btn) => {
    btn.addEventListener("click", () => {
      appState.speed = Number(btn.dataset.speed);
      document.querySelectorAll("[data-speed]").forEach((b) => b.classList.toggle("active", b === btn));
    });
  });

  document.querySelectorAll("[data-trail]").forEach((btn) => {
    btn.addEventListener("click", () => {
      appState.trailSec = Number(btn.dataset.trail);
      document.querySelectorAll("[data-trail]").forEach((b) => b.classList.toggle("active", b === btn));
      mobilityMap.setState({ trailSec: appState.trailSec });
    });
  });

  $("btn-zoom-in").addEventListener("click", () => mobilityMap.zoomBy(1.35));
  $("btn-zoom-out").addEventListener("click", () => mobilityMap.zoomBy(1 / 1.35));
  $("btn-reset-view").addEventListener("click", () => mobilityMap.resetView());

  const expandBtn = $("btn-expand");
  const workspaceGrid = $("workspace-grid");
  const setExpanded = (on) => {
    workspaceGrid.classList.toggle("expanded", on);
    expandBtn.setAttribute("aria-pressed", String(on));
    expandBtn.textContent = on ? "Restore" : "Expand";
    if (!on) expandBtn.focus();
  };
  expandBtn.addEventListener("click", () => setExpanded(!workspaceGrid.classList.contains("expanded")));

  // Mobile controls disclosure
  const mobileToggle = $("mobile-controls-toggle");
  const controlsPanel = $("controls-panel");
  mobileToggle.addEventListener("click", () => {
    const open = controlsPanel.classList.toggle("open");
    mobileToggle.setAttribute("aria-expanded", String(open));
  });

  // Trigger local file input via real accessible button
  $("btn-load-local").addEventListener("click", () => $("local-file-input").click());

  // Keyboard shortcuts (avoid hijacking buttons, links, inputs, or radio groups)
  document.addEventListener("keydown", (ev) => {
    const active = document.activeElement;
    const tag = active?.tagName;
    const interactive =
      tag === "INPUT" ||
      tag === "SELECT" ||
      tag === "TEXTAREA" ||
      tag === "BUTTON" ||
      tag === "A" ||
      tag === "LABEL" ||
      Boolean(active?.closest('[role="radiogroup"]'));

    if (ev.key === "Escape" && workspaceGrid.classList.contains("expanded")) {
      setExpanded(false);
      return;
    }
    if (interactive) return;

    if (ev.key === " ") {
      ev.preventDefault();
      $("btn-play").click();
    } else if (ev.key === "ArrowLeft") {
      ev.preventDefault();
      $("btn-step-back").click();
    } else if (ev.key === "ArrowRight") {
      ev.preventDefault();
      $("btn-step-fwd").click();
    }
  });

  // Active nav highlight on scroll/click
  document.querySelectorAll("[data-nav]").forEach((link) => {
    link.addEventListener("click", () => {
      document.querySelectorAll("[data-nav]").forEach((a) => a.classList.toggle("active", a === link));
    });
  });

  // Comparison reference selector
  const refSel = $("comparison-ref-select");
  refSel.innerHTML = appState.manifest.scenarios
    .map((s) => `<option value="${s.id}" ${s.id === appState.comparisonRefId ? "selected" : ""}>${s.shortLabel}</option>`)
    .join("");
  refSel.addEventListener("change", () => {
    appState.comparisonRefId = refSel.value;
    renderComparisonSection();
  });
}

function initLocalImporter() {
  localImporter = new LocalImporter({
    fileInput: $("local-file-input"),
    dropTarget: $("canvas-stage"),
    dropOverlay: $("drop-overlay"),
    onStart: (names) => {
      setPlaying(false);
      $("local-session-box").hidden = false;
      $("local-progress-wrap").hidden = false;
      $("local-progress-fill").style.width = "4%";
      $("local-progress-text").textContent = "Reading…";
      $("local-session-meta").textContent = `Parsing ${names.join(", ")} locally…`;
      setStatus(`Streaming ${names.length} local file(s) in Web Worker…`);
    },
    onProgress: (pct, features) => {
      $("local-progress-fill").style.width = `${pct}%`;
      $("local-progress-text").textContent = `${pct}% (${features} features)`;
    },
    onComplete: ({ bundle, summary, fileNames }) => {
      $("local-progress-wrap").hidden = true;
      appState.loadSeq++; // Invalidate any pending verified scenario fetch
      appState.localSession = {
        bundle,
        summary,
        fileNames,
      };
      $("local-session-meta").textContent = `Loaded locally: ${fileNames.join(", ")} (${bundle.citizens.length} citizen legs, ${bundle.transit.length} transit runs).`;
      $("map-session-pill").textContent = "Local File Session";
      $("map-session-pill").classList.add("local");
      $("overview-scenario-name").textContent = "Local File Session";
      $("overview-scenario-desc").textContent = fileNames.join(" + ");

      mobilityMap.setScenarioData(bundle);
      renderScenarioCards();
      renderModeToggles();
      renderRightPanel();
      renderComparisonSection();
      setStatus("");
    },
    onError: (msg) => {
      $("local-progress-wrap").hidden = true;
      setStatus(`Local import error: ${msg}`);
    },
    onCancel: () => {
      $("local-progress-wrap").hidden = true;
      if (appState.localSession) {
        const { fileNames, bundle } = appState.localSession;
        $("local-session-meta").textContent = `Loaded locally: ${fileNames.join(", ")} (${bundle.citizens.length} citizen legs, ${bundle.transit.length} transit runs).`;
      } else {
        $("local-session-box").hidden = true;
      }
      setStatus("Local import cancelled.");
    },
  });

  $("btn-cancel-import").addEventListener("click", () => localImporter.cancel(true));
  $("btn-exit-local").addEventListener("click", () => {
    localImporter.cancel(false);
    selectScenario(appState.activeScenarioId || appState.manifest.defaultScenario);
  });
}

async function bootstrap() {
  initTheme();
  setStatus("Loading Sidi Maârouf map layers and verified simulation manifest…");

  mobilityMap = new MobilityMap(
    $("mobility-canvas"),
    $("map-tooltip"),
    $("scale-bar-line"),
    $("scale-bar-label"),
    $("osm-attribution")
  );
  mobilityMap.setState({ theme: document.documentElement.dataset.theme || "light" });

  mobilityMap.onSelect((hit) => {
    appState.selectedEntity = hit;
    renderEntityInspector();
  });

  mobilityMap.onCounts(({ activeCitizens, activeTransit, byMode }) => {
    $("overview-active-citizens").textContent = String(activeCitizens);
    $("overview-active-transit").textContent = String(activeTransit);
    updateLiveModeStats(byMode);
  });

  try {
    const [manifestResp, layersResp] = await Promise.all([
      fetch("./data/manifest.json"),
      fetch("./data/static_layers.json"),
    ]);
    if (!manifestResp.ok || !layersResp.ok) {
      throw new Error("Could not load web/data/manifest.json or static_layers.json");
    }

    appState.manifest = await manifestResp.json();
    appState.staticLayers = await layersResp.json();
    appState.durationSec = appState.manifest.window?.durationSec || 10800;
    $("time-scrubber").max = String(appState.durationSec);

    if (appState.manifest.sampling) {
      const s = appState.manifest.sampling;
      $("sampling-provenance-text").innerHTML =
        `Browser playback bundles are exported directly from the raw 1-second MARS GeoJSON trajectories via ` +
        `<code>casablanca-eval export-web</code> at <code>${s.citizenStepSec}s</code> citizen / ` +
        `<code>${s.transitStepSec}s</code> transit cadence with ${s.coordDecimals}-decimal quantization (~1.1 m), ` +
        `stationary plateau collapsing, and exact preservation of every transit <code>PassengerAmount</code> change. ` +
        `Each scenario is a single morning-peak run because MARS 5.3.0 <code>Globals</code> exposes no config-level RNG seed; ` +
        `Tram T1 serves 5 stops along the northern edge of the Sidi Maârouf AOI, bounding its intra-AOI mode share.`;
    }

    mobilityMap.setStaticLayers(appState.staticLayers, appState.manifest.bounds);
    renderLayerToggles();
    bindPlaybackAndControls();
    initLocalImporter();
    updateClockUI();

    await selectScenario(appState.manifest.defaultScenario || appState.manifest.scenarios[0].id);
  } catch (err) {
    setStatus(`Initialization error: ${err.message}`);
  }
}

bootstrap();
