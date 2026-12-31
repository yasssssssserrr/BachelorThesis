import {
  formatDelta,
  renderComparisonEmissionsSvg,
  renderComparisonModalSplitSvg,
  renderComparisonTable,
  renderComparisonTransitLoadSvg,
  renderModeShareBars,
  renderTopChains,
  renderValidationTable,
} from "./charts.js";
import { escapeHtml } from "./decoder.js";
import { LocalImporter } from "./local-import.js";
import { LINE_COLORS, MODE_META, MobilityMap } from "./map.js";

const $ = (id) => document.getElementById(id);

const ALL_MODES = ["W", "D", "P", "G", "B", "C", "T", "R"];
const ALL_LINES = ["T1", "T2", "T3", "T4", "BW1", "BW2", "GT1", "GT2", "GT3", "GT4", "GT5", "L300", "L7", "L9E", "TNR"];

const LAYER_SPECS = [
  { key: "aoi", label: "Corridor AOI" },
  { key: "buildings", label: "Buildings" },
  { key: "landuse", label: "Landuse Zones" },
  { key: "roads", label: "Road Network" },
  { key: "heatmap", label: "Corridor Demand Heatmap" },
  { key: "busRoute", label: "Bus & Busway (BW1–BW2)" },
  { key: "grandTaxiRoute", label: "Grand Taxi (White GT1–GT5)" },
  { key: "tramTrack", label: "Tramway T1–T4" },
  { key: "oncfRail", label: "ONCF TNR Commuter Rail" },
  { key: "stations", label: "Stations & Bike Hubs" },
  { key: "taxiStands", label: "Petit Taxi (Red) Stands" },
  { key: "parking", label: "Car Parking Hubs" },
  { key: "trails", label: "Agent Trails" },
  { key: "osmTiles", label: "OSM Map Tiles (Online)" },
];

const appState = {
  manifest: null,
  staticLayers: null,
  scenarioCache: new Map(),
  activeScenarioId: "baseline",
  compareMode: false,
  compareScenarioId: "high_frequency",
  comparisonRefId: "baseline",
  localSession: null,
  loadSeqA: 0,
  loadSeqB: 0,
  playing: false,
  timeSec: 4200,
  durationSec: 10800,
  tOriginUnix: 1735714800,
  speed: 30,
  trailSec: 180,
  modes: { W: true, D: true, P: true, G: true, B: true, C: true, T: true, R: true },
  lines: { T1: true, T2: true, T3: true, T4: true, BW1: true, BW2: true, GT1: true, GT2: true, GT3: true, GT4: true, GT5: true, L300: true, L7: true, L9E: true, TNR: true },
  layers: {
    aoi: true,
    landuse: true,
    buildings: true,
    roads: true,
    heatmap: false,
    busRoute: true,
    grandTaxiRoute: true,
    tramTrack: true,
    oncfRail: true,
    stations: true,
    taxiStands: true,
    parking: false,
    trails: true,
    osmTiles: false,
  },
  liveCountsA: { activeCitizens: 0, activeTransit: 0, byMode: {} },
  liveCountsB: { activeCitizens: 0, activeTransit: 0, byMode: {} },
  selectedEntity: null,
  lastFrameMs: 0,
};

let mobilityMap = null;
let mobilityMapB = null;
let localImporter = null;
let syncingCamera = false;

function formatClock(sec, includeSeconds = true) {
  const originOfDay = ((appState.tOriginUnix % 86400) + 86400) % 86400;
  const baseSec = (originOfDay + Math.max(0, Math.min(appState.durationSec, Math.round(sec)))) % 86400;
  const hh = String(Math.floor(baseSec / 3600)).padStart(2, "0");
  const mm = String(Math.floor((baseSec % 3600) / 60)).padStart(2, "0");
  if (!includeSeconds) return `${hh}:${mm}`;
  const ss = String(baseSec % 60).padStart(2, "0");
  return `${hh}:${mm}:${ss}`;
}

function updateTimeWindowUI() {
  $("time-scrubber").max = String(appState.durationSec);
  const startTxt = formatClock(0, false);
  const endTxt = formatClock(appState.durationSec, false);
  if ($("scrubber-start")) $("scrubber-start").textContent = startTxt;
  if ($("scrubber-end")) $("scrubber-end").textContent = endTxt;
  if ($("overview-window")) $("overview-window").textContent = `${startTxt}–${endTxt}`;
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
  if (mobilityMapB) mobilityMapB.setState({ theme });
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

function syncMapState(patch) {
  mobilityMap?.setState(patch);
  if (appState.compareMode && mobilityMapB) {
    mobilityMapB.setState(patch);
  }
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
        <span class="scenario-option-title">${escapeHtml(scen.shortLabel)}</span>
        <span class="scenario-option-trips">${Math.round(c.total_trips ?? 0)} trips</span>
      </span>
      <span class="mini-stack" aria-hidden="true">
        <span style="width:${c.walking_pct || 0}%;background:${MODE_META.W.color}"></span>
        <span style="width:${c.car_pct || 0}%;background:${MODE_META.D.color}"></span>
        <span style="width:${c.petit_taxi_pct || 0}%;background:${MODE_META.P.color}"></span>
        <span style="width:${c.grand_taxi_pct || 0}%;background:${MODE_META.G.color}"></span>
        <span style="width:${c.bus_pct || 0}%;background:${MODE_META.B.color}"></span>
        <span style="width:${c.shared_bike_pct || 0}%;background:${MODE_META.C.color}"></span>
        <span style="width:${c.tram_pct || 0}%;background:${MODE_META.T.color}"></span>
        <span style="width:${c.train_pct || 0}%;background:${MODE_META.R.color}"></span>
      </span>
      <span class="scenario-option-meta">
        <span>MM ${Number(c.multimodal_pct ?? 0).toFixed(0)}%</span>
        <span>${escapeHtml(delta)}</span>
      </span>
    `;
    btn.addEventListener("click", () => selectScenario(scen.id));
    host.appendChild(btn);
  }
}

function getActiveComparison() {
  if (appState.localSession) return null;
  return getScenarioMeta(appState.activeScenarioId)?.comparison || null;
}

const MODE_CMP_KEY = {
  W: "walking_pct",
  D: "car_pct",
  P: "petit_taxi_pct",
  G: "grand_taxi_pct",
  B: "bus_pct",
  C: "shared_bike_pct",
  T: "tram_pct",
  R: "train_pct",
};

function getDisplayModeShare(code) {
  const cmp = getActiveComparison();
  const cmpVal = cmp?.[MODE_CMP_KEY[code]];
  if (cmpVal != null && Number.isFinite(Number(cmpVal))) return Number(cmpVal);
  return Number(getActiveSummary()?.mode_share_pct?.[MODE_META[code].key] ?? 0);
}

function renderModeToggles(activeCountsByMode = null) {
  const host = $("mode-filters");
  host.innerHTML = "";

  for (const code of ALL_MODES) {
    const meta = MODE_META[code];
    const share = getDisplayModeShare(code);
    const live = activeCountsByMode ? activeCountsByMode[code] ?? 0 : null;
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
      syncMapState({ modes: appState.modes });
      renderRightPanel();
    });
    host.appendChild(label);
  }
}

function renderLineChips() {
  const host = $("line-chips");
  if (!host) return;
  host.innerHTML = "";
  const lines = appState.manifest?.lines || ALL_LINES;
  for (const line of lines) {
    const active = appState.lines[line] !== false;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `line-chip${active ? " active" : ""}`;
    btn.setAttribute("aria-pressed", String(active));
    btn.style.setProperty("--chip-color", LINE_COLORS[line] || "#F58518");
    btn.innerHTML = `<span class="chip-dot"></span>${escapeHtml(line)}`;
    btn.addEventListener("click", () => {
      appState.lines[line] = !(appState.lines[line] !== false);
      renderLineChips();
      syncMapState({ lines: appState.lines });
    });
    host.appendChild(btn);
  }
}

function updateLiveModeStats(byMode) {
  for (const code of ALL_MODES) {
    const el = document.querySelector(`[data-mode-stat="${code}"]`);
    if (!el) continue;
    const share = getDisplayModeShare(code);
    el.textContent = `${byMode[code] ?? 0} live · ${share.toFixed(1)}%`;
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
      syncMapState({ layers: appState.layers });
    });
    host.appendChild(label);
  }
}

function renderKpiCards() {
  const host = $("kpi-grid");
  const summary = getActiveSummary();
  if (!summary) return;

  const activeMeta = getScenarioMeta(appState.activeScenarioId);
  const cmp = !appState.localSession ? activeMeta?.comparison || {} : {};
  const baseCmp = getScenarioMeta("baseline")?.comparison || {};
  const isBaseline = !appState.localSession && appState.activeScenarioId === "baseline";

  const rows = summary.transit_occupancy || [];
  const aggMode = (modeName) => {
    const sub = rows.filter((r) => String(r.mode).startsWith(modeName));
    const disp = sub.reduce((acc, r) => acc + Number(r.vehicles_dispatched || 0), 0);
    const peak = sub.reduce((acc, r) => Math.max(acc, Number(r.peak_passengers || 0)), 0);
    return { disp, peak };
  };
  const busAgg = aggMode("Bus");
  const gtAgg = aggMode("GrandTaxi");
  const tramAgg = aggMode("Tram");
  const railAgg = aggMode("Train");

  const tripsVal =
    !appState.localSession && cmp.replications > 1 && cmp.total_trips_sd != null
      ? `${Math.round(cmp.total_trips)} ±${Math.round(cmp.total_trips_sd)}`
      : String(summary.total_trips ?? 0);

  const tripsDelta =
    isBaseline || appState.localSession
      ? { text: appState.localSession ? "local run" : `${cmp.replications || 1} seeds`, cls: "" }
      : formatDelta(cmp.total_trips ?? summary.total_trips, baseCmp.total_trips, " vs base", 0);

  const mmVal =
    !appState.localSession && cmp.multimodal_pct != null
      ? `${Number(cmp.multimodal_pct).toFixed(1)}%`
      : `${Number(summary.multimodal_share_pct ?? 0).toFixed(1)}%`;

  const mmDelta =
    isBaseline || appState.localSession
      ? { text: `${summary.multimodal_trips ?? 0} trips`, cls: "" }
      : formatDelta(cmp.multimodal_pct ?? summary.multimodal_share_pct, baseCmp.multimodal_pct, " pp", 1);

  const cards = [
    { label: "Total Trips", value: tripsVal, delta: tripsDelta },
    { label: "Multimodal Share", value: mmVal, delta: mmDelta },
    {
      label: "Bus & Grand Taxi (Veh / Peak)",
      value: `${busAgg.disp + gtAgg.disp} / ${Math.max(busAgg.peak, gtAgg.peak)}`,
      delta: { text: `Bus:${busAgg.disp} · GT:${gtAgg.disp}`, cls: "" },
    },
    {
      label: "Tram + ONCF (Veh / Peak)",
      value: `${tramAgg.disp + railAgg.disp} / ${Math.max(tramAgg.peak, railAgg.peak)}`,
      delta: { text: `T:${tramAgg.disp} · R:${railAgg.disp}`, cls: "" },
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
      '<p class="muted-copy">Click any Tram T1–T4 station, ONCF TNR rail station, Bus/BW1–BW2 stop, bike hub, or moving vehicle on the map to inspect live telemetry.</p>';
    return;
  }

  if (sel.kind === "vehicle") {
    const live = mobilityMap.getLiveVehicleState(sel.data.id, sel.data.m, appState.timeSec);
    const modeLabel =
      sel.data.m === "T" ? "Tramway" : sel.data.m === "R" ? "ONCF Rail" : sel.data.m === "G" ? "Grand Taxi (White)" : "Bus";
    if (!live || live.inactive) {
      host.innerHTML = `<strong>${modeLabel} ${escapeHtml(sel.data.line)} · #${escapeHtml(sel.data.id)}</strong><p class="muted-copy">Not active on route at ${formatClock(appState.timeSec)}.</p>`;
      return;
    }
    const util = live.cap > 0 ? `${((live.pax / live.cap) * 100).toFixed(1)}%` : "N/A";
    host.innerHTML = `
      <strong>${modeLabel} ${escapeHtml(live.line)} · #${escapeHtml(live.id)}</strong>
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
    sel.kind === "oncfStation"
      ? "ONCF TNR Rail Station"
      : sel.kind === "tramStation"
        ? st.interchange
          ? `Tramway ${escapeHtml(st.line)} Interchange`
          : "Tramway Station"
        : sel.kind === "taxiStand"
          ? "Petit Taxi (Red) Stand"
          : sel.kind === "busStation"
            ? String(st.line || "").includes("GT")
              ? "Grand Taxi (White) / Bus Stop"
              : "Bus / Busway Stop"
            : "Shared Bike Hub";

  const { nearbyVehicles, nearbyCitizens } = mobilityMap.getNearbySummary(st.lon, st.lat, appState.timeSec);
  const vehText = nearbyVehicles.length
    ? nearbyVehicles.map((v) => `${escapeHtml(v.line)} #${escapeHtml(v.id)} (${escapeHtml(v.pax)} pax)`).join(", ")
    : "None within 80 m";

  const attrLabel = st.capacity ? "Capacity" : st.count ? "Initial Fleet" : "Lines";
  const attrVal = st.capacity
    ? `${escapeHtml(st.capacity)} bikes`
    : st.count
      ? `${escapeHtml(st.count)} red cabs`
      : escapeHtml(st.line || "—");

  host.innerHTML = `
    <strong>${escapeHtml(st.name)}</strong>
    <dl class="inspector-dl">
      <dt>Type</dt><dd>${kindTitle}</dd>
      <dt>${attrLabel}</dt><dd>${attrVal}</dd>
      <dt>Coords</dt><dd>${st.lat.toFixed(4)}, ${st.lon.toFixed(4)}</dd>
      <dt>Vehicles ≤80m</dt><dd>${vehText}</dd>
      <dt>Citizens ≤120m</dt><dd>${nearbyCitizens} active</dd>
    </dl>
  `;
}

function renderCompareDeltaBar() {
  const bar = $("compare-delta-bar");
  if (!bar) return;
  bar.hidden = !appState.compareMode;
  if (!appState.compareMode) return;

  const metaA = appState.localSession
    ? { shortLabel: "Local" }
    : getScenarioMeta(appState.activeScenarioId);
  const metaB = getScenarioMeta(appState.compareScenarioId);
  const cA = appState.localSession
    ? {
        car_pct: appState.localSession.summary?.mode_share_pct?.CarDriving,
        bus_pct: appState.localSession.summary?.mode_share_pct?.Bus,
        tram_pct: appState.localSession.summary?.mode_share_pct?.Tram,
        train_pct: appState.localSession.summary?.mode_share_pct?.Train,
      }
    : metaA?.comparison || {};
  const cB = metaB?.comparison || {};

  const dCar = formatDelta(cB.car_pct, cA.car_pct, "pp", 1);
  const dBus = formatDelta(cB.bus_pct, cA.bus_pct, "pp", 1);
  const dTram = formatDelta(cB.tram_pct, cA.tram_pct, "pp", 1);
  const dRail = formatDelta(cB.train_pct, cA.train_pct, "pp", 1);
  const liveDiff = appState.liveCountsB.activeCitizens - appState.liveCountsA.activeCitizens;
  const liveStr = liveDiff > 0 ? `+${liveDiff}` : String(liveDiff);

  bar.innerHTML = `
    <span><strong>${escapeHtml(metaB?.shortLabel || "B")}</strong> vs <strong>${escapeHtml(metaA?.shortLabel || "A")}</strong>:</span>
    <span>Live Citizens <strong>${liveStr}</strong></span>
    <span>Car <strong class="delta-chip ${dCar.cls}">${escapeHtml(dCar.text || "0pp")}</strong></span>
    <span>Bus/BW <strong class="delta-chip ${dBus.cls}">${escapeHtml(dBus.text || "0pp")}</strong></span>
    <span>Tram <strong class="delta-chip ${dTram.cls}">${escapeHtml(dTram.text || "0pp")}</strong></span>
    <span>ONCF TNR <strong class="delta-chip ${dRail.cls}">${escapeHtml(dRail.text || "0pp")}</strong></span>
  `;
}

function renderRightPanel() {
  renderKpiCards();
  const summary = getActiveSummary();
  const comparison = getActiveComparison();
  renderModeShareBars($("mode-share-bars"), summary, appState.modes, (code) => {
    appState.modes[code] = !appState.modes[code];
    syncMapState({ modes: appState.modes });
    renderModeToggles();
    renderRightPanel();
  }, comparison);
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
  renderComparisonEmissionsSvg($("chart-emissions"), $("chart-emissions-hover"), scenarios, activeId);
  renderValidationTable($("validation-table")?.querySelector("tbody"), $("validation-summary-text"), appState.manifest?.validation);
}

async function fetchScenarioBundle(scenarioId) {
  if (appState.scenarioCache.has(scenarioId)) {
    return appState.scenarioCache.get(scenarioId);
  }
  const meta = getScenarioMeta(scenarioId);
  if (!meta) throw new Error(`Unknown scenario ${scenarioId}`);
  const resp = await fetch(`./${meta.dataFile}`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  const bundle = await resp.json();
  appState.scenarioCache.set(scenarioId, bundle);
  return bundle;
}

async function selectScenario(scenarioId) {
  const meta = getScenarioMeta(scenarioId);
  if (!meta) return;

  localImporter?.cancel(false);
  appState.localSession = null;
  appState.activeScenarioId = scenarioId;
  appState.tOriginUnix = appState.manifest.window?.tOriginUnix || 1735714800;
  appState.durationSec = appState.manifest.window?.durationSec || 10800;
  if (appState.timeSec > appState.durationSec) appState.timeSec = Math.min(4200, appState.durationSec);
  updateTimeWindowUI();
  updateClockUI();
  syncMapState({ timeSec: appState.timeSec });
  $("local-session-box").hidden = true;
  $("map-session-pill").textContent = "Verified Run";
  $("map-session-pill").classList.remove("local");
  $("overview-scenario-name").textContent = meta.label;
  $("overview-scenario-desc").textContent = meta.description;
  if ($("compare-badge-a")) $("compare-badge-a").textContent = `A: ${meta.shortLabel}`;

  renderScenarioCards();
  renderModeToggles();
  renderRightPanel();
  renderComparisonSection();
  renderCompareDeltaBar();

  const mySeq = ++appState.loadSeqA;
  if (appState.scenarioCache.has(scenarioId)) {
    mobilityMap.setScenarioData(appState.scenarioCache.get(scenarioId));
    renderEntityInspector();
    setStatus("");
    return;
  }

  setStatus(`Loading ${meta.label} trajectories…`);
  try {
    const bundle = await fetchScenarioBundle(scenarioId);
    if (mySeq !== appState.loadSeqA || appState.localSession) return;
    mobilityMap.setScenarioData(bundle);
    renderEntityInspector();
    setStatus("");
  } catch (err) {
    if (mySeq === appState.loadSeqA) {
      setStatus(`Failed to load ${meta.label}: ${err.message}`);
    }
  }
}

async function selectCompareScenario(scenarioId) {
  const meta = getScenarioMeta(scenarioId);
  if (!meta || !mobilityMapB) return;
  appState.compareScenarioId = scenarioId;
  if ($("compare-badge-b")) $("compare-badge-b").textContent = `B: ${meta.shortLabel}`;
  renderCompareDeltaBar();

  const mySeq = ++appState.loadSeqB;
  try {
    const bundle = await fetchScenarioBundle(scenarioId);
    if (mySeq !== appState.loadSeqB || !appState.compareMode) return;
    mobilityMapB.setScenarioData(bundle);
    mobilityMapB.setCamera(mobilityMap.getCamera(), false);
  } catch (err) {
    if (mySeq === appState.loadSeqB) {
      setStatus(`Failed to load comparison scenario ${meta.label}: ${err.message}`);
    }
  }
}

function setCompareMode(enabled) {
  appState.compareMode = enabled;
  $("btn-mode-single").classList.toggle("active", !enabled);
  $("btn-mode-compare").classList.toggle("active", enabled);
  $("compare-scenario-select").hidden = !enabled;
  $("canvas-stage").classList.toggle("compare-mode", enabled);
  $("pane-b").hidden = !enabled;
  $("compare-badge-a").hidden = !enabled;
  renderCompareDeltaBar();

  if (enabled && mobilityMapB) {
    mobilityMapB.setState({
      timeSec: appState.timeSec,
      modes: appState.modes,
      lines: appState.lines,
      layers: appState.layers,
      trailSec: appState.trailSec,
      theme: document.documentElement.dataset.theme || "light",
    });
    mobilityMapB.setCamera(mobilityMap.getCamera(), false);
    selectCompareScenario(appState.compareScenarioId);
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
  syncMapState({ timeSec: appState.timeSec });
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
    syncMapState({ timeSec: appState.timeSec });
    if (appState.selectedEntity) renderEntityInspector();
  });

  $("btn-step-fwd").addEventListener("click", () => {
    setPlaying(false);
    appState.timeSec = Math.min(appState.durationSec, appState.timeSec + 60);
    updateClockUI();
    syncMapState({ timeSec: appState.timeSec });
    if (appState.selectedEntity) renderEntityInspector();
  });

  $("time-scrubber").addEventListener("input", (ev) => {
    setPlaying(false);
    appState.timeSec = Number(ev.target.value);
    updateClockUI();
    syncMapState({ timeSec: appState.timeSec });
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
      syncMapState({ trailSec: appState.trailSec });
    });
  });

  $("btn-zoom-in").addEventListener("click", () => mobilityMap.zoomBy(1.35));
  $("btn-zoom-out").addEventListener("click", () => mobilityMap.zoomBy(1 / 1.35));
  $("btn-reset-view").addEventListener("click", () => mobilityMap.resetView());

  $("btn-mode-single").addEventListener("click", () => setCompareMode(false));
  $("btn-mode-compare").addEventListener("click", () => setCompareMode(true));

  const cmpSel = $("compare-scenario-select");
  cmpSel.innerHTML = appState.manifest.scenarios
    .map(
      (s) =>
        `<option value="${escapeHtml(s.id)}" ${s.id === appState.compareScenarioId ? "selected" : ""}>Compare: ${escapeHtml(s.shortLabel)}</option>`
    )
    .join("");
  cmpSel.addEventListener("change", () => selectCompareScenario(cmpSel.value));

  const expandBtn = $("btn-expand");
  const workspaceGrid = $("workspace-grid");
  const setExpanded = (on) => {
    workspaceGrid.classList.toggle("expanded", on);
    expandBtn.setAttribute("aria-pressed", String(on));
    expandBtn.textContent = on ? "Restore" : "Expand";
    if (!on) expandBtn.focus();
  };
  expandBtn.addEventListener("click", () => setExpanded(!workspaceGrid.classList.contains("expanded")));

  const mobileToggle = $("mobile-controls-toggle");
  const controlsPanel = $("controls-panel");
  mobileToggle.addEventListener("click", () => {
    const open = controlsPanel.classList.toggle("open");
    mobileToggle.setAttribute("aria-expanded", String(open));
  });

  $("btn-load-local").addEventListener("click", () => $("local-file-input").click());

  // Copy BibTeX button
  const copyBtn = $("btn-copy-bibtex");
  if (copyBtn) {
    copyBtn.addEventListener("click", async () => {
      const text = $("bibtex-code")?.textContent || "";
      try {
        await navigator.clipboard.writeText(text);
        copyBtn.textContent = "Copied!";
        setTimeout(() => {
          copyBtn.textContent = "Copy BibTeX";
        }, 1800);
      } catch {
        copyBtn.textContent = "Select & Copy";
      }
    });
  }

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

  document.querySelectorAll("[data-nav]").forEach((link) => {
    link.addEventListener("click", () => {
      document.querySelectorAll("[data-nav]").forEach((a) => a.classList.toggle("active", a === link));
    });
  });

  const refSel = $("comparison-ref-select");
  refSel.innerHTML = appState.manifest.scenarios
    .map(
      (s) =>
        `<option value="${escapeHtml(s.id)}" ${s.id === appState.comparisonRefId ? "selected" : ""}>${escapeHtml(s.shortLabel)}</option>`
    )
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
      appState.loadSeqA++;
      appState.localSession = { bundle, summary, fileNames };
      appState.tOriginUnix = Number.isFinite(bundle.tOriginUnix)
        ? bundle.tOriginUnix
        : (appState.manifest.window?.tOriginUnix || 1735714800);
      appState.durationSec =
        bundle.durationSec && Number.isFinite(bundle.durationSec)
          ? Math.max(600, Math.round(bundle.durationSec))
          : (appState.manifest.window?.durationSec || 10800);
      if (appState.timeSec > appState.durationSec) {
        appState.timeSec = Math.round(appState.durationSec * 0.35);
      }
      updateTimeWindowUI();
      updateClockUI();
      syncMapState({ timeSec: appState.timeSec });
      $("local-session-meta").textContent = `Loaded locally: ${fileNames.join(", ")} (${bundle.citizens.length} citizen legs, ${bundle.transit.length} transit runs).`;
      $("map-session-pill").textContent = "Local File Session";
      $("map-session-pill").classList.add("local");
      $("overview-scenario-name").textContent = "Local File Session";
      $("overview-scenario-desc").textContent = fileNames.join(" + ");
      if ($("compare-badge-a")) $("compare-badge-a").textContent = "A: Local";

      mobilityMap.setScenarioData(bundle);
      renderScenarioCards();
      renderModeToggles();
      renderRightPanel();
      renderComparisonSection();
      renderCompareDeltaBar();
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
  setStatus("Loading CasablancaBox v5 map layers and verified simulation manifest…");

  mobilityMap = new MobilityMap(
    $("mobility-canvas"),
    $("map-tooltip"),
    $("scale-bar-line"),
    $("scale-bar-label"),
    $("osm-attribution")
  );
  mobilityMapB = new MobilityMap($("mobility-canvas-b"), $("map-tooltip-b"), null, null, null);

  const initThemeName = document.documentElement.dataset.theme || "light";
  mobilityMap.setState({ theme: initThemeName });
  mobilityMapB.setState({ theme: initThemeName });

  mobilityMap.onCameraChange((cam) => {
    if (!appState.compareMode || syncingCamera) return;
    syncingCamera = true;
    mobilityMapB.setCamera(cam, false);
    syncingCamera = false;
  });
  mobilityMapB.onCameraChange((cam) => {
    if (!appState.compareMode || syncingCamera) return;
    syncingCamera = true;
    mobilityMap.setCamera(cam, false);
    syncingCamera = false;
  });

  mobilityMap.onSelect((hit) => {
    appState.selectedEntity = hit;
    renderEntityInspector();
  });

  mobilityMap.onCounts((counts) => {
    appState.liveCountsA = counts;
    $("overview-active-citizens").textContent = String(counts.activeCitizens);
    $("overview-active-transit").textContent = String(counts.activeTransit);
    updateLiveModeStats(counts.byMode);
    if (appState.compareMode) renderCompareDeltaBar();
  });

  mobilityMapB.onCounts((counts) => {
    appState.liveCountsB = counts;
    if (appState.compareMode) renderCompareDeltaBar();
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
    appState.tOriginUnix = appState.manifest.window?.tOriginUnix || 1735714800;
    appState.durationSec = appState.manifest.window?.durationSec || 10800;
    updateTimeWindowUI();

    if (appState.manifest.sampling) {
      const s = appState.manifest.sampling;
      $("sampling-provenance-text").innerHTML =
        `Browser playback bundles are exported directly from raw 1-second MARS GeoJSON trajectories via ` +
        `<code>casablanca-eval export-web</code> at <code>${s.citizenStepSec}s</code> citizen / ` +
        `<code>${s.transitStepSec}s</code> transit cadence with ${s.coordDecimals}-decimal quantization (~1.1 m), ` +
        `stationary plateau collapsing, and exact preservation of every transit <code>PassengerAmount</code> change. ` +
        `Each scenario is executed across 3 stochastic replications (<code>seed_1..seed_3</code>) on .NET 10 + ` +
        `<code>Mars.Life.Simulations 5.3.1</code>, reporting mean ± sample SD in the comparison table.`;
    }

    mobilityMap.setStaticLayers(appState.staticLayers, appState.manifest.bounds);
    mobilityMapB.setStaticLayers(appState.staticLayers, appState.manifest.bounds);
    renderLineChips();
    renderLayerToggles();
    bindPlaybackAndControls();
    initLocalImporter();
    updateClockUI();

    const initialId = appState.manifest.defaultScenario || appState.manifest.scenarios?.[0]?.id;
    if (initialId) await selectScenario(initialId);
  } catch (err) {
    setStatus(`Initialization error: ${err.message}`);
  }
}

bootstrap();
