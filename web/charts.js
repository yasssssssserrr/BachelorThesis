import { escapeHtml } from "./decoder.js";
import { MODE_META } from "./map.js";

const MODE_ORDER = [
  { code: "W", summaryKey: "Walking", cmpKey: "walking_pct", label: "Walking", color: MODE_META.W.color },
  { code: "B", summaryKey: "Bus", cmpKey: "bus_pct", label: "Bus (L300)", color: MODE_META.B.color },
  { code: "C", summaryKey: "CyclingRentalBike", cmpKey: "shared_bike_pct", label: "Shared Bike", color: MODE_META.C.color },
  { code: "T", summaryKey: "Train", cmpKey: "tram_pct", label: "Tram (T1)", color: MODE_META.T.color },
];

export function formatDelta(val, refVal, unit = "", decimals = 1) {
  if (val == null || refVal == null || Number.isNaN(val) || Number.isNaN(refVal)) {
    return { text: "", cls: "" };
  }
  const diff = val - refVal;
  if (Math.abs(diff) < 0.05) return { text: `0${unit}`, cls: "" };
  const sign = diff > 0 ? "+" : "";
  const formatted = decimals === 0 ? Math.round(diff) : diff.toFixed(decimals);
  return { text: `${sign}${formatted}${unit}`, cls: diff > 0 ? "pos" : "neg" };
}

export function renderModeShareBars(container, summary, activeModes, onToggleMode) {
  container.innerHTML = "";
  const shares = summary?.mode_share_pct || {};
  const counts = summary?.mode_counts || {};

  for (const mode of MODE_ORDER) {
    const pct = Number(shares[mode.summaryKey] ?? 0);
    const cnt = Number(counts[mode.summaryKey] ?? 0);
    const isOn = Boolean(activeModes[mode.code]);

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `bar-item${isOn ? "" : " muted"}`;
    btn.setAttribute("aria-pressed", String(isOn));
    btn.title = `Toggle ${mode.label} on map`;
    btn.innerHTML = `
      <span class="bar-item-top">
        <span>${escapeHtml(mode.label)}</span>
        <span class="bar-item-val">${cnt} · ${pct.toFixed(1)}%</span>
      </span>
      <span class="bar-track">
        <span class="bar-fill" style="width:${Math.max(0, Math.min(100, pct))}%;background:${mode.color}"></span>
      </span>
    `;
    btn.addEventListener("click", () => onToggleMode(mode.code));
    container.appendChild(btn);
  }
}

export function renderTopChains(container, summary) {
  container.innerHTML = "";
  const top = summary?.top_sequences || {};
  const entries = Object.entries(top).slice(0, 6);
  if (!entries.length) {
    container.innerHTML = '<p class="muted-copy">No trip chain sequences recorded.</p>';
    return;
  }
  for (const [chain, count] of entries) {
    const row = document.createElement("div");
    row.className = "chain-row";
    const display = chain.replaceAll("Train", "Tram (T1)").replaceAll("CyclingRentalBike", "Shared Bike");
    const nameEl = document.createElement("span");
    nameEl.className = "chain-name";
    nameEl.title = display;
    nameEl.textContent = display;
    const countEl = document.createElement("span");
    countEl.className = "chain-count";
    countEl.textContent = String(count);
    row.append(nameEl, countEl);
    container.appendChild(row);
  }
}

export function renderComparisonTable(tbody, scenarios, activeId, refId, onSelectScenario) {
  tbody.innerHTML = "";
  const ref = scenarios.find((s) => s.id === refId)?.comparison || {};

  for (const scen of scenarios) {
    const c = scen.comparison || {};
    const tr = document.createElement("tr");
    if (scen.id === activeId) tr.className = "active-row";

    const isRef = scen.id === refId;
    const tripsDelta = isRef ? { text: "ref", cls: "" } : formatDelta(c.total_trips, ref.total_trips, "", 0);
    const busDelta = isRef ? { text: "", cls: "" } : formatDelta(c.bus_pct, ref.bus_pct, "pp", 1);
    const bikeDelta = isRef ? { text: "", cls: "" } : formatDelta(c.shared_bike_pct, ref.shared_bike_pct, "pp", 1);
    const tramDelta = isRef ? { text: "", cls: "" } : formatDelta(c.tram_pct, ref.tram_pct, "pp", 1);

    const busUtil = c.bus_peak_utilization_pct != null ? `${Number(c.bus_peak_utilization_pct).toFixed(1)}%` : "N/A";
    const tramUtil = c.tram_peak_utilization_pct != null ? `${Number(c.tram_peak_utilization_pct).toFixed(1)}%` : "N/A";

    tr.innerHTML = `
      <td><strong>${escapeHtml(scen.shortLabel)}</strong> <span class="mono-dim">${escapeHtml(scen.id)}</span></td>
      <td class="num">${Math.round(c.total_trips ?? 0)}<span class="delta-chip ${tripsDelta.cls}">${escapeHtml(tripsDelta.text)}</span></td>
      <td class="num">${Number(c.walking_pct ?? 0).toFixed(1)}%</td>
      <td class="num">${Number(c.bus_pct ?? 0).toFixed(1)}%<span class="delta-chip ${busDelta.cls}">${escapeHtml(busDelta.text)}</span></td>
      <td class="num">${Number(c.shared_bike_pct ?? 0).toFixed(1)}%<span class="delta-chip ${bikeDelta.cls}">${escapeHtml(bikeDelta.text)}</span></td>
      <td class="num">${Number(c.tram_pct ?? 0).toFixed(1)}%<span class="delta-chip ${tramDelta.cls}">${escapeHtml(tramDelta.text)}</span></td>
      <td class="num">${Number(c.multimodal_pct ?? 0).toFixed(1)}%</td>
      <td class="num">${Math.round(c.bus_vehicles_dispatched ?? 0)} / ${Math.round(c.bus_peak_passengers ?? 0)} (${busUtil})</td>
      <td class="num">${Math.round(c.tram_vehicles_dispatched ?? 0)} / ${Math.round(c.tram_peak_passengers ?? 0)} (${tramUtil})</td>
    `;
    tr.addEventListener("click", () => onSelectScenario(scen.id));
    tbody.appendChild(tr);
  }
}

const COMPACT_SCENARIO_LABELS = {
  legacy_unidirectional: "Legacy",
  baseline: "Base",
  high_frequency: "5 min",
  no_shared_bikes: "No Bike",
  tram_disruption: "Outage",
};

function compactScenarioLabel(scen) {
  return COMPACT_SCENARIO_LABELS[scen.id] || scen.shortLabel.slice(0, 7);
}

function niceAxisScale(maxData, stepCandidates, minCeil) {
  const target = Math.max(minCeil, maxData);
  for (const step of stepCandidates) {
    const ceil = Math.ceil(target / step) * step;
    if (ceil / step <= 5) {
      const ticks = [];
      for (let v = 0; v <= ceil; v += step) ticks.push(v);
      return { maxY: ceil, ticks };
    }
  }
  const step = Math.ceil(target / 4);
  return { maxY: step * 4, ticks: [0, step, step * 2, step * 3, step * 4] };
}

function bindBarTooltips(container, selector, hoverEl, defaultText) {
  container.querySelectorAll(selector).forEach((el) => {
    const show = () => {
      if (hoverEl) hoverEl.textContent = el.getAttribute("data-tip") || defaultText;
    };
    const reset = () => {
      if (hoverEl) hoverEl.textContent = defaultText;
    };
    el.addEventListener("mouseenter", show);
    el.addEventListener("mouseleave", reset);
    el.addEventListener("focus", show);
    el.addEventListener("blur", reset);
  });
}

export function renderComparisonModalSplitSvg(container, hoverEl, scenarios, activeId) {
  const w = 620;
  const h = 290;
  const pad = { top: 18, right: 16, bottom: 68, left: 42 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;

  const maxShare = Math.max(
    0,
    ...scenarios.flatMap((s) => MODE_ORDER.map((m) => Number(s.comparison?.[m.cmpKey] ?? 0)))
  );
  const { maxY, ticks } = niceAxisScale(Math.min(100, maxShare + 5), [20, 25], 75);
  const groupW = plotW / Math.max(scenarios.length, 1);
  const barW = Math.min(20, (groupW * 0.76) / MODE_ORDER.length);

  const gridLines = ticks
    .map((val) => {
      const y = pad.top + plotH - (val / maxY) * plotH;
      return `
        <line x1="${pad.left}" y1="${y}" x2="${w - pad.right}" y2="${y}" stroke="var(--line)" stroke-dasharray="3 3" />
        <text x="${pad.left - 8}" y="${y + 4}" text-anchor="end" font-size="10" fill="var(--tertiary)" font-family="var(--mono)">${val}%</text>
      `;
    })
    .join("");

  const bars = scenarios
    .map((scen, sIdx) => {
      const gx = pad.left + sIdx * groupW + (groupW - barW * MODE_ORDER.length) / 2;
      const isAct = scen.id === activeId;
      const bg = isAct
        ? `<rect x="${pad.left + sIdx * groupW + 4}" y="${pad.top}" width="${groupW - 8}" height="${plotH}" rx="6" fill="var(--accent-tint)" />`
        : "";

      const rects = MODE_ORDER.map((m, mIdx) => {
        const val = Math.max(0, Number(scen.comparison?.[m.cmpKey] ?? 0));
        const bh = Math.max(0, (val / maxY) * plotH);
        const bx = gx + mIdx * barW;
        const by = pad.top + plotH - bh;
        const tip = `${scen.shortLabel} · ${m.label}: ${val.toFixed(1)}%`;
        return `<rect class="cmp-bar" tabindex="0" role="img" aria-label="${escapeHtml(tip)}" data-tip="${escapeHtml(tip)}" x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${(barW - 2).toFixed(1)}" height="${bh.toFixed(1)}" rx="2" fill="${m.color}" />`;
      }).join("");

      const labelX = pad.left + sIdx * groupW + groupW / 2;
      const label = `<text x="${labelX.toFixed(1)}" y="${pad.top + plotH + 18}" text-anchor="middle" font-size="10.5" font-weight="${isAct ? "700" : "500"}" fill="var(--text)">${escapeHtml(scen.shortLabel)}</text>`;
      return bg + rects + label;
    })
    .join("");

  const legend = MODE_ORDER.map((m, i) => {
    const lx = pad.left + i * 136;
    const ly = h - 16;
    return `<rect x="${lx}" y="${ly - 9}" width="10" height="10" rx="2" fill="${m.color}" /><text x="${lx + 15}" y="${ly}" font-size="11" fill="var(--secondary)">${m.label}</text>`;
  }).join("");

  container.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="group" aria-label="Modal split comparison chart">${gridLines}${bars}${legend}</svg>`;
  bindBarTooltips(container, ".cmp-bar", hoverEl, "Hover or focus bars for exact shares");
}

export function renderComparisonTransitLoadSvg(container, hoverEl, scenarios, activeId) {
  const w = 620;
  const h = 290;
  const pad = { top: 24, right: 16, bottom: 68, left: 40 };
  const halfW = (w - pad.left - pad.right - 34) / 2;
  const plotH = h - pad.top - pad.bottom;

  const maxDisp = Math.max(
    0,
    ...scenarios.flatMap((s) => [
      Number(s.comparison?.bus_vehicles_dispatched ?? 0),
      Number(s.comparison?.tram_vehicles_dispatched ?? 0),
    ])
  );
  const maxPax = Math.max(
    0,
    ...scenarios.flatMap((s) => [
      Number(s.comparison?.bus_peak_passengers ?? 0),
      Number(s.comparison?.tram_peak_passengers ?? 0),
    ])
  );
  const dispScale = niceAxisScale(maxDisp, [20, 25, 50], 80);
  const paxScale = niceAxisScale(maxPax, [4, 5, 10, 20], 16);

  const panels = [
    {
      title: "Vehicles Dispatched",
      offsetX: pad.left,
      maxY: dispScale.maxY,
      ticks: dispScale.ticks,
      busKey: "bus_vehicles_dispatched",
      tramKey: "tram_vehicles_dispatched",
      unit: "veh",
    },
    {
      title: "Peak On-Board Pax",
      offsetX: pad.left + halfW + 34,
      maxY: paxScale.maxY,
      ticks: paxScale.ticks,
      busKey: "bus_peak_passengers",
      tramKey: "tram_peak_passengers",
      unit: "pax",
    },
  ];

  const svgPanels = panels
    .map((p) => {
      const groupW = halfW / Math.max(scenarios.length, 1);
      const barW = Math.min(18, (groupW * 0.72) / 2);

      const title = `<text x="${p.offsetX + halfW / 2}" y="13" text-anchor="middle" font-size="11" font-weight="650" fill="var(--secondary)">${p.title}</text>`;
      const grid = p.ticks
        .map((v) => {
          const y = pad.top + plotH - (v / p.maxY) * plotH;
          return `
            <line x1="${p.offsetX}" y1="${y}" x2="${p.offsetX + halfW}" y2="${y}" stroke="var(--line)" stroke-dasharray="3 3" />
            <text x="${p.offsetX - 6}" y="${y + 4}" text-anchor="end" font-size="9.5" fill="var(--tertiary)" font-family="var(--mono)">${v}</text>
          `;
        })
        .join("");

      const groups = scenarios
        .map((scen, idx) => {
          const gx = p.offsetX + idx * groupW + (groupW - barW * 2) / 2;
          const isAct = scen.id === activeId;
          const bVal = Math.max(0, Number(scen.comparison?.[p.busKey] ?? 0));
          const tVal = Math.max(0, Number(scen.comparison?.[p.tramKey] ?? 0));
          const bH = Math.max(0, (bVal / p.maxY) * plotH);
          const tH = Math.max(0, (tVal / p.maxY) * plotH);

          const bg = isAct
            ? `<rect x="${p.offsetX + idx * groupW + 2}" y="${pad.top}" width="${groupW - 4}" height="${plotH}" rx="4" fill="var(--accent-tint)" />`
            : "";

          const bTip = `${scen.shortLabel} · Bus L300: ${Math.round(bVal)} ${p.unit}`;
          const tTip = `${scen.shortLabel} · Tram T1: ${Math.round(tVal)} ${p.unit}`;
          const bRect = `<rect class="load-bar" tabindex="0" role="img" aria-label="${escapeHtml(bTip)}" data-tip="${escapeHtml(bTip)}" x="${gx.toFixed(1)}" y="${(pad.top + plotH - bH).toFixed(1)}" width="${(barW - 2).toFixed(1)}" height="${bH.toFixed(1)}" rx="2" fill="${MODE_META.B.color}" />`;
          const tRect = `<rect class="load-bar" tabindex="0" role="img" aria-label="${escapeHtml(tTip)}" data-tip="${escapeHtml(tTip)}" x="${(gx + barW).toFixed(1)}" y="${(pad.top + plotH - tH).toFixed(1)}" width="${(barW - 2).toFixed(1)}" height="${tH.toFixed(1)}" rx="2" fill="${MODE_META.T.color}" />`;

          const lx = p.offsetX + idx * groupW + groupW / 2;
          const shortCode = compactScenarioLabel(scen);
          const lbl = `<text x="${lx.toFixed(1)}" y="${pad.top + plotH + 16}" text-anchor="middle" font-size="9.5" font-weight="${isAct ? "700" : "500"}" fill="var(--text)">${escapeHtml(shortCode)}</text>`;
          return bg + bRect + tRect + lbl;
        })
        .join("");

      return title + grid + groups;
    })
    .join("");

  const legend = `
    <rect x="${pad.left}" y="${h - 25}" width="10" height="10" rx="2" fill="${MODE_META.B.color}" />
    <text x="${pad.left + 15}" y="${h - 16}" font-size="11" fill="var(--secondary)">Bus (L300)</text>
    <rect x="${pad.left + 120}" y="${h - 25}" width="10" height="10" rx="2" fill="${MODE_META.T.color}" />
    <text x="${pad.left + 135}" y="${h - 16}" font-size="11" fill="var(--secondary)">Tram (T1)</text>
  `;

  container.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="group" aria-label="Transit supply and peak load comparison chart">${svgPanels}${legend}</svg>`;
  bindBarTooltips(container, ".load-bar", hoverEl, "EvoBus cap. 105 · Citadis cap. 256");
}
