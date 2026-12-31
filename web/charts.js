import { escapeHtml } from "./decoder.js";
import { MODE_META } from "./map.js";

export const MODE_ORDER = [
  { code: "W", summaryKey: "Walking", cmpKey: "walking_pct", sdKey: "walking_pct_sd", label: "Walking", color: MODE_META.W.color },
  { code: "D", summaryKey: "CarDriving", cmpKey: "car_pct", sdKey: "car_pct_sd", label: "Private Car", color: MODE_META.D.color },
  { code: "P", summaryKey: "PetitTaxi", cmpKey: "petit_taxi_pct", sdKey: "petit_taxi_pct_sd", label: "Petit Taxi (Red)", color: MODE_META.P.color },
  { code: "G", summaryKey: "GrandTaxi", cmpKey: "grand_taxi_pct", sdKey: "grand_taxi_pct_sd", label: "Grand Taxi (White)", color: MODE_META.G.color },
  { code: "B", summaryKey: "Bus", cmpKey: "bus_pct", sdKey: "bus_pct_sd", label: "Bus / BW1–BW2", color: MODE_META.B.color },
  { code: "C", summaryKey: "CyclingRentalBike", cmpKey: "shared_bike_pct", sdKey: "shared_bike_pct_sd", label: "Shared Bike", color: MODE_META.C.color },
  { code: "T", summaryKey: "Tram", cmpKey: "tram_pct", sdKey: "tram_pct_sd", label: "Tram T1–T4", color: MODE_META.T.color },
  { code: "R", summaryKey: "Train", cmpKey: "train_pct", sdKey: "train_pct_sd", label: "ONCF TNR", color: MODE_META.R.color },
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

function fmtMeanSd(val, sd, suffix = "%", decimals = 1) {
  if (val == null || Number.isNaN(Number(val))) return "—";
  const m = Number(val).toFixed(decimals);
  if (sd != null && !Number.isNaN(Number(sd)) && Number(sd) > 0) {
    return `${m}${suffix} <span class="sd-dim">±${Number(sd).toFixed(decimals)}</span>`;
  }
  return `${m}${suffix}`;
}

export function renderModeShareBars(container, summary, activeModes, onToggleMode, comparison = null) {
  container.innerHTML = "";
  const shares = summary?.mode_share_pct || {};
  const meanLens = summary?.mode_mean_length_m || {};

  for (const mode of MODE_ORDER) {
    const cmpVal = comparison?.[mode.cmpKey];
    const pct = cmpVal != null && Number.isFinite(Number(cmpVal)) ? Number(cmpVal) : Number(shares[mode.summaryKey] ?? 0);
    const sdVal = comparison?.[mode.sdKey];
    const sdTag = sdVal != null && Number.isFinite(Number(sdVal)) && Number(sdVal) > 0 ? ` ±${Number(sdVal).toFixed(1)}` : "";
    const meanM = meanLens[mode.summaryKey];
    const distTag = meanM != null && Number.isFinite(Number(meanM)) ? ` · ${(Number(meanM) / 1000).toFixed(1)} km` : "";
    const isOn = Boolean(activeModes[mode.code]);

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `bar-item${isOn ? "" : " muted"}`;
    btn.setAttribute("aria-pressed", String(isOn));
    btn.title = `Toggle ${mode.label} on map`;
    btn.innerHTML = `
      <span class="bar-item-top">
        <span>${escapeHtml(mode.label)}</span>
        <span class="bar-item-val">${pct.toFixed(1)}%${escapeHtml(sdTag)}${escapeHtml(distTag)}</span>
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
    const display = chain
      .replaceAll("CarRentalDriving", "Petit Taxi (Red)")
      .replaceAll("CarDriving", "Car")
      .replaceAll("Train", "Rail/Tram")
      .replaceAll("CyclingRentalBike", "Shared Bike");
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
    const carDelta = isRef ? { text: "", cls: "" } : formatDelta(c.car_pct, ref.car_pct, "pp", 1);
    const ptDelta = isRef ? { text: "", cls: "" } : formatDelta(c.petit_taxi_pct, ref.petit_taxi_pct, "pp", 1);
    const gtDelta = isRef ? { text: "", cls: "" } : formatDelta(c.grand_taxi_pct, ref.grand_taxi_pct, "pp", 1);
    const busDelta = isRef ? { text: "", cls: "" } : formatDelta(c.bus_pct, ref.bus_pct, "pp", 1);
    const tramDelta = isRef ? { text: "", cls: "" } : formatDelta(c.tram_pct, ref.tram_pct, "pp", 1);
    const trainDelta = isRef ? { text: "", cls: "" } : formatDelta(c.train_pct, ref.train_pct, "pp", 1);

    const busDisp = Math.round(c.bus_vehicles_dispatched ?? 0);
    const gtDisp = Math.round(c.grand_taxi_vehicles_dispatched ?? 0);
    const tramDisp = Math.round(c.tram_vehicles_dispatched ?? 0);
    const trainDisp = Math.round(c.train_vehicles_dispatched ?? 0);

    tr.innerHTML = `
      <td><strong>${escapeHtml(scen.shortLabel)}</strong> <span class="mono-dim">${escapeHtml(scen.id)}</span></td>
      <td class="num">${fmtMeanSd(c.total_trips, c.total_trips_sd, "", 0)}<span class="delta-chip ${tripsDelta.cls}">${escapeHtml(tripsDelta.text)}</span></td>
      <td class="num">${fmtMeanSd(c.walking_pct, c.walking_pct_sd)}</td>
      <td class="num">${fmtMeanSd(c.car_pct, c.car_pct_sd)}<span class="delta-chip ${carDelta.cls}">${escapeHtml(carDelta.text)}</span></td>
      <td class="num">${fmtMeanSd(c.petit_taxi_pct, c.petit_taxi_pct_sd)}<span class="delta-chip ${ptDelta.cls}">${escapeHtml(ptDelta.text)}</span></td>
      <td class="num">${fmtMeanSd(c.grand_taxi_pct, c.grand_taxi_pct_sd)}<span class="delta-chip ${gtDelta.cls}">${escapeHtml(gtDelta.text)}</span></td>
      <td class="num">${fmtMeanSd(c.bus_pct, c.bus_pct_sd)}<span class="delta-chip ${busDelta.cls}">${escapeHtml(busDelta.text)}</span></td>
      <td class="num">${fmtMeanSd(c.shared_bike_pct, c.shared_bike_pct_sd)}</td>
      <td class="num">${fmtMeanSd(c.tram_pct, c.tram_pct_sd)}<span class="delta-chip ${tramDelta.cls}">${escapeHtml(tramDelta.text)}</span></td>
      <td class="num">${fmtMeanSd(c.train_pct, c.train_pct_sd)}<span class="delta-chip ${trainDelta.cls}">${escapeHtml(trainDelta.text)}</span></td>
      <td class="num">${fmtMeanSd(c.multimodal_pct, c.multimodal_pct_sd)}</td>
      <td class="num">${busDisp} / ${gtDisp} / ${tramDisp} / ${trainDisp}</td>
    `;
    tr.addEventListener("click", () => onSelectScenario(scen.id));
    tbody.appendChild(tr);
  }
}

const COMPACT_SCENARIO_LABELS = {
  legacy_s1_minimal: "Legacy",
  baseline: "Base",
  high_frequency: "Peak",
  low_emission_zone: "LEZ",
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
  const w = 640;
  const h = 300;
  const pad = { top: 18, right: 16, bottom: 76, left: 42 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;

  const maxShare = Math.max(
    0,
    ...scenarios.flatMap((s) => MODE_ORDER.map((m) => Number(s.comparison?.[m.cmpKey] ?? 0)))
  );
  const { maxY, ticks } = niceAxisScale(Math.min(100, maxShare + 5), [20, 25], 60);
  const groupW = plotW / Math.max(scenarios.length, 1);
  const barW = Math.min(15, (groupW * 0.8) / MODE_ORDER.length);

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
        const sd = Number(scen.comparison?.[m.sdKey] ?? 0);
        const bh = Math.max(0, (val / maxY) * plotH);
        const bx = gx + mIdx * barW;
        const by = pad.top + plotH - bh;
        const sdStr = sd > 0 ? ` ± ${sd.toFixed(1)}%` : "";
        const tip = `${scen.shortLabel} · ${m.label}: ${val.toFixed(1)}%${sdStr}`;
        return `<rect class="cmp-bar" tabindex="0" role="img" aria-label="${escapeHtml(tip)}" data-tip="${escapeHtml(tip)}" x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${(barW - 1.5).toFixed(1)}" height="${bh.toFixed(1)}" rx="2" fill="${m.color}" />`;
      }).join("");

      const labelX = pad.left + sIdx * groupW + groupW / 2;
      const label = `<text x="${labelX.toFixed(1)}" y="${pad.top + plotH + 18}" text-anchor="middle" font-size="10.5" font-weight="${isAct ? "700" : "500"}" fill="var(--text)">${escapeHtml(scen.shortLabel)}</text>`;
      return bg + rects + label;
    })
    .join("");

  const legend = MODE_ORDER.map((m, i) => {
    const col = i % 4;
    const row = Math.floor(i / 4);
    const lx = pad.left + col * 146;
    const ly = h - 30 + row * 18;
    return `<rect x="${lx}" y="${ly - 9}" width="10" height="10" rx="2" fill="${m.color}" /><text x="${lx + 14}" y="${ly}" font-size="9.8" fill="var(--secondary)">${m.label}</text>`;
  }).join("");

  container.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="group" aria-label="Modal split comparison chart">${gridLines}${bars}${legend}</svg>`;
  bindBarTooltips(container, ".cmp-bar", hoverEl, "Hover or focus bars for exact shares");
}

export function renderComparisonTransitLoadSvg(container, hoverEl, scenarios, activeId) {
  const w = 640;
  const h = 300;
  const pad = { top: 24, right: 16, bottom: 68, left: 42 };
  const halfW = (w - pad.left - pad.right - 34) / 2;
  const plotH = h - pad.top - pad.bottom;

  const maxDisp = Math.max(
    0,
    ...scenarios.flatMap((s) => [
      Number(s.comparison?.bus_vehicles_dispatched ?? 0),
      Number(s.comparison?.grand_taxi_vehicles_dispatched ?? 0),
      Number(s.comparison?.tram_vehicles_dispatched ?? 0),
      Number(s.comparison?.train_vehicles_dispatched ?? 0),
    ])
  );
  const maxPax = Math.max(
    0,
    ...scenarios.flatMap((s) => [
      Number(s.comparison?.bus_peak_passengers ?? 0),
      Number(s.comparison?.grand_taxi_peak_passengers ?? 0),
      Number(s.comparison?.tram_peak_passengers ?? 0),
      Number(s.comparison?.train_peak_passengers ?? 0),
    ])
  );
  const dispScale = niceAxisScale(maxDisp, [50, 100, 150, 200], 200);
  const paxScale = niceAxisScale(maxPax, [5, 10, 20, 50], 20);

  const panels = [
    {
      title: "Vehicles Dispatched",
      offsetX: pad.left,
      maxY: dispScale.maxY,
      ticks: dispScale.ticks,
      keys: [
        { k: "bus_vehicles_dispatched", label: "Bus/BW1–BW2", color: MODE_META.B.color },
        { k: "grand_taxi_vehicles_dispatched", label: "Grand Taxi (GT1–GT5)", color: MODE_META.G.color },
        { k: "tram_vehicles_dispatched", label: "Tram T1–T4", color: MODE_META.T.color },
        { k: "train_vehicles_dispatched", label: "ONCF TNR", color: MODE_META.R.color },
      ],
      unit: "veh",
    },
    {
      title: "Peak On-Board Pax",
      offsetX: pad.left + halfW + 34,
      maxY: paxScale.maxY,
      ticks: paxScale.ticks,
      keys: [
        { k: "bus_peak_passengers", label: "Bus/BW1–BW2", color: MODE_META.B.color },
        { k: "grand_taxi_peak_passengers", label: "Grand Taxi (GT1–GT5)", color: MODE_META.G.color },
        { k: "tram_peak_passengers", label: "Tram T1–T4", color: MODE_META.T.color },
        { k: "train_peak_passengers", label: "ONCF TNR", color: MODE_META.R.color },
      ],
      unit: "pax",
    },
  ];

  const svgPanels = panels
    .map((p) => {
      const groupW = halfW / Math.max(scenarios.length, 1);
      const barW = Math.min(13, (groupW * 0.76) / p.keys.length);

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
          const gx = p.offsetX + idx * groupW + (groupW - barW * p.keys.length) / 2;
          const isAct = scen.id === activeId;
          const bg = isAct
            ? `<rect x="${p.offsetX + idx * groupW + 2}" y="${pad.top}" width="${groupW - 4}" height="${plotH}" rx="4" fill="var(--accent-tint)" />`
            : "";

          const rects = p.keys
            .map((spec, kIdx) => {
              const val = Math.max(0, Number(scen.comparison?.[spec.k] ?? 0));
              const bh = Math.max(0, (val / p.maxY) * plotH);
              const tip = `${scen.shortLabel} · ${spec.label}: ${Math.round(val)} ${p.unit}`;
              return `<rect class="load-bar" tabindex="0" role="img" aria-label="${escapeHtml(tip)}" data-tip="${escapeHtml(tip)}" x="${(gx + kIdx * barW).toFixed(1)}" y="${(pad.top + plotH - bh).toFixed(1)}" width="${(barW - 1.5).toFixed(1)}" height="${bh.toFixed(1)}" rx="2" fill="${spec.color}" />`;
            })
            .join("");

          const lx = p.offsetX + idx * groupW + groupW / 2;
          const lbl = `<text x="${lx.toFixed(1)}" y="${pad.top + plotH + 16}" text-anchor="middle" font-size="9.5" font-weight="${isAct ? "700" : "500"}" fill="var(--text)">${escapeHtml(compactScenarioLabel(scen))}</text>`;
          return bg + rects + lbl;
        })
        .join("");

      return title + grid + groups;
    })
    .join("");

  const legend = `
    <rect x="${pad.left}" y="${h - 25}" width="10" height="10" rx="2" fill="${MODE_META.B.color}" />
    <text x="${pad.left + 15}" y="${h - 16}" font-size="10" fill="var(--secondary)">Bus / BW1–BW2</text>
    <rect x="${pad.left + 125}" y="${h - 25}" width="10" height="10" rx="2" fill="${MODE_META.G.color}" />
    <text x="${pad.left + 140}" y="${h - 16}" font-size="10" fill="var(--secondary)">Grand Taxi (GT1–GT5)</text>
    <rect x="${pad.left + 290}" y="${h - 25}" width="10" height="10" rx="2" fill="${MODE_META.T.color}" />
    <text x="${pad.left + 305}" y="${h - 16}" font-size="10" fill="var(--secondary)">Tram (T1–T4)</text>
    <rect x="${pad.left + 405}" y="${h - 25}" width="10" height="10" rx="2" fill="${MODE_META.R.color}" />
    <text x="${pad.left + 420}" y="${h - 16}" font-size="10" fill="var(--secondary)">ONCF TNR</text>
  `;

  container.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="group" aria-label="Transit supply and peak load comparison chart">${svgPanels}${legend}</svg>`;
  bindBarTooltips(container, ".load-bar", hoverEl, "Grand Taxi 6 · Bus 105 · BW1/BW2 140 · Tram T1–T4 256 · ONCF TNR 600");
}

export function renderComparisonEmissionsSvg(container, hoverEl, scenarios, activeId) {
  if (!container) return;
  const w = 640;
  const h = 280;
  const pad = { top: 24, right: 16, bottom: 66, left: 46 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;

  const maxCo2 = Math.max(
    10,
    ...scenarios.map((s) => Number(s.emissions?.total_co2_kg ?? 0))
  );
  const { maxY, ticks } = niceAxisScale(maxCo2 * 1.1, [50, 100, 200, 250], 150);
  const groupW = plotW / Math.max(scenarios.length, 1);
  const barW = Math.min(44, groupW * 0.56);

  const grid = ticks
    .map((v) => {
      const y = pad.top + plotH - (v / maxY) * plotH;
      return `
        <line x1="${pad.left}" y1="${y}" x2="${w - pad.right}" y2="${y}" stroke="var(--line)" stroke-dasharray="3 3" />
        <text x="${pad.left - 8}" y="${y + 4}" text-anchor="end" font-size="9.5" fill="var(--tertiary)" font-family="var(--mono)">${v} kg</text>
      `;
    })
    .join("");

  const stacks = scenarios
    .map((scen, idx) => {
      const em = scen.emissions || {};
      const car = Math.max(0, Number(em.car_co2_kg ?? 0));
      const taxi = Math.max(0, Number(em.taxi_co2_kg ?? 0));
      const bus = Math.max(0, Number(em.bus_co2_kg ?? 0));
      const rail = Math.max(0, Number(em.rail_co2_kg ?? 0));
      const total = Number(em.total_co2_kg ?? car + taxi + bus + rail);
      const gpkm = Number(em.co2_g_per_pkm ?? 0);
      const gpkm2030 = em.co2_2030_g_per_pkm != null ? Number(em.co2_2030_g_per_pkm) : null;
      const gx = pad.left + idx * groupW + (groupW - barW) / 2;
      const isAct = scen.id === activeId;

      const bg = isAct
        ? `<rect x="${pad.left + idx * groupW + 4}" y="${pad.top}" width="${groupW - 8}" height="${plotH}" rx="6" fill="var(--accent-tint)" />`
        : "";

      const hCar = (car / maxY) * plotH;
      const hTaxi = (taxi / maxY) * plotH;
      const hBus = (bus / maxY) * plotH;
      const hRail = (rail / maxY) * plotH;
      const yCar = pad.top + plotH - hCar;
      const yTaxi = yCar - hTaxi;
      const yBus = yTaxi - hBus;
      const yRail = yBus - hRail;
      const reTag = gpkm2030 != null ? ` · 2030 52% RE: ${gpkm2030.toFixed(1)} g/pkm` : "";
      const tip = `${scen.shortLabel} · ${total.toFixed(1)} kg CO₂e (${gpkm.toFixed(1)} g/pkm${reTag}) — Car ${car.toFixed(1)} · Taxis ${taxi.toFixed(1)} · Bus ${bus.toFixed(1)} · Rail ${rail.toFixed(1)} kg`;

      const rects = `
        <g class="em-bar" tabindex="0" role="img" aria-label="${escapeHtml(tip)}" data-tip="${escapeHtml(tip)}">
          <rect x="${gx.toFixed(1)}" y="${yCar.toFixed(1)}" width="${barW.toFixed(1)}" height="${hCar.toFixed(1)}" fill="${MODE_META.D.color}" />
          <rect x="${gx.toFixed(1)}" y="${yTaxi.toFixed(1)}" width="${barW.toFixed(1)}" height="${hTaxi.toFixed(1)}" fill="${MODE_META.P.color}" />
          <rect x="${gx.toFixed(1)}" y="${yBus.toFixed(1)}" width="${barW.toFixed(1)}" height="${hBus.toFixed(1)}" fill="${MODE_META.B.color}" />
          <rect x="${gx.toFixed(1)}" y="${yRail.toFixed(1)}" width="${barW.toFixed(1)}" height="${hRail.toFixed(1)}" rx="2" fill="${MODE_META.R.color}" />
        </g>
        <text x="${(gx + barW / 2).toFixed(1)}" y="${Math.max(pad.top + 10, yRail - 5).toFixed(1)}" text-anchor="middle" font-size="9.5" font-family="var(--mono)" fill="var(--secondary)">${gpkm.toFixed(0)} g/pkm</text>
        <text x="${(gx + barW / 2).toFixed(1)}" y="${pad.top + plotH + 18}" text-anchor="middle" font-size="10" font-weight="${isAct ? "700" : "500"}" fill="var(--text)">${escapeHtml(scen.shortLabel)}</text>
      `;
      return bg + rects;
    })
    .join("");

  const legend = `
    <rect x="${pad.left}" y="${h - 24}" width="10" height="10" rx="2" fill="${MODE_META.D.color}" />
    <text x="${pad.left + 14}" y="${h - 15}" font-size="9.8" fill="var(--secondary)">Car (171)</text>
    <rect x="${pad.left + 90}" y="${h - 24}" width="10" height="10" rx="2" fill="${MODE_META.P.color}" />
    <text x="${pad.left + 104}" y="${h - 15}" font-size="9.8" fill="var(--secondary)">Red/White Taxis (48–135)</text>
    <rect x="${pad.left + 260}" y="${h - 24}" width="10" height="10" rx="2" fill="${MODE_META.B.color}" />
    <text x="${pad.left + 274}" y="${h - 15}" font-size="9.8" fill="var(--secondary)">Bus/BW (82)</text>
    <rect x="${pad.left + 365}" y="${h - 24}" width="10" height="10" rx="2" fill="${MODE_META.R.color}" />
    <text x="${pad.left + 379}" y="${h - 15}" font-size="9.8" fill="var(--secondary)">Tram/TNR (28–41 g/pkm)</text>
  `;

  container.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="group" aria-label="Operational CO2e emissions comparison">${grid}${stacks}${legend}</svg>`;
  bindBarTooltips(container, ".em-bar", hoverEl, "Morocco ONEE grid 577 g CO₂e/kWh (Ember 2024)");
}

export function renderValidationTable(tbody, summaryEl, validation) {
  if (!tbody) return;
  const modes = validation?.modes || [];
  if (!modes.length) {
    tbody.innerHTML = '<tr><td colspan="5" class="muted-copy">Validation benchmarks unavailable.</td></tr>';
    return;
  }
  if (summaryEl) {
    summaryEl.textContent = `${validation.within_range_count}/${validation.total_modes} modes within published Casablanca PDU / Casa Transports ranges · MAE ${Number(validation.mae_pp ?? 0).toFixed(2)} pp`;
  }
  tbody.innerHTML = modes
    .map(
      (m) => `
      <tr>
        <td><strong>${escapeHtml(m.label)}</strong></td>
        <td class="num">${Number(m.simulated_pct).toFixed(1)}%</td>
        <td class="num">${Number(m.benchmark_low_pct).toFixed(1)}–${Number(m.benchmark_high_pct).toFixed(1)}%</td>
        <td class="num">${Number(m.abs_error_pp).toFixed(1)} pp</td>
        <td><span class="pill-tag${m.within_range ? "" : " local"}">${m.within_range ? "In Range" : "Outside"}</span></td>
      </tr>`
    )
    .join("");
}
