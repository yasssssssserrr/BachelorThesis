/**
 * Dedicated Web Worker for streaming multi-file GeoJSON or scenario JSON import
 * using 2 MB File.slice() chunks so ~200 MB MARS Citizen_trips.geojson files
 * never block the main UI thread.
 */
import { scanGeoJsonFeaturesChunk } from "./decoder.js";

const SCALE = 100000;
const CHUNK_BYTES = 2 * 1024 * 1024;
const ACTIVE_CAP_TO_CODE = { 0: "W", 1: "C", 2: "C", 7: "T", 8: "B" };
const NAME_TO_CODE = {
  walking: "W",
  bus: "B",
  cyclingrentalbike: "C",
  cyclingownbike: "C",
  cycling: "C",
  train: "T",
  tram: "T",
};
const CODE_TO_SUMMARY_KEY = { W: "Walking", B: "Bus", C: "CyclingRentalBike", T: "Train" };

function resolveMode(activeCap, routeMain) {
  if (activeCap !== undefined && activeCap !== null && !Number.isNaN(Number(activeCap))) {
    const mapped = ACTIVE_CAP_TO_CODE[Number(activeCap)];
    if (mapped) return mapped;
  }
  if (routeMain) {
    const norm = String(routeMain).toLowerCase().replace(/[^a-z]+/g, "");
    if (NAME_TO_CODE[norm]) return NAME_TO_CODE[norm];
  }
  return "W";
}

function encodeCoordsDelta(coords, originUnix, stepSec, pax = null) {
  if (!Array.isArray(coords) || coords.length === 0) return [];
  const sampled = [];
  let prevT = null;
  let prevX = null;
  let prevY = null;

  for (let i = 0; i < coords.length; i++) {
    const c = coords[i];
    if (!Array.isArray(c) || c.length < 2) continue;
    const t = c.length >= 4 ? Math.round(Number(c[3]) - originUnix) : i;
    const x = Math.round(Number(c[0]) * SCALE);
    const y = Math.round(Number(c[1]) * SCALE);
    const isEnd = i === 0 || i === coords.length - 1;
    if (!isEnd && prevT !== null && t - prevT < stepSec && x === prevX && y === prevY) continue;
    if (!isEnd && prevT !== null && t - prevT < stepSec) continue;
    if (prevT === null) {
      if (pax === null) sampled.push(t, x, y);
      else sampled.push(t, x, y, pax);
    } else {
      if (pax === null) sampled.push(t - prevT, x - prevX, y - prevY);
      else sampled.push(t - prevT, x - prevX, y - prevY, pax);
    }
    prevT = t;
    prevX = x;
    prevY = y;
  }
  return sampled;
}

self.onmessage = async (ev) => {
  const { files, tOriginUnix = 1735714800 } = ev.data;
  try {
    const totalBytes = files.reduce((acc, f) => acc + (f.size || 0), 0) || 1;
    let processedBytes = 0;
    let featureCount = 0;

    // Fast path: single pre-exported scenario JSON bundle
    if (files.length === 1 && files[0].name.endsWith(".json") && !files[0].name.endsWith(".geojson")) {
      const parsed = JSON.parse(await files[0].text());
      if (parsed && Array.isArray(parsed.citizens)) {
        self.postMessage({ type: "done", bundle: parsed, summary: null, fileNames: [files[0].name] });
        return;
      }
    }

    const citizens = [];
    const transit = [];
    const modeCounts = { Walking: 0, Bus: 0, CyclingRentalBike: 0, Train: 0 };
    const chainCounts = new Map();
    let multimodalTrips = 0;
    let busVehicles = new Set();
    let tramVehicles = new Set();
    let busPeak = 0;
    let tramPeak = 0;

    for (const file of files) {
      const lower = file.name.toLowerCase();
      let offset = 0;
      let remainder = "";

      while (offset < file.size) {
        const end = Math.min(file.size, offset + CHUNK_BYTES);
        const text = await file.slice(offset, end).text();
        offset = end;
        processedBytes += text.length;
        const eof = offset >= file.size;

        const { features, remainder: nextRem } = scanGeoJsonFeaturesChunk(remainder + text, eof);
        remainder = nextRem;

        for (const feat of features) {
          featureCount++;
          const props = feat.properties || {};
          const geom = feat.geometry || {};
          let coords = geom.coordinates || [];
          if (geom.type === "MultiLineString") coords = coords.flat();
          if (!coords.length) continue;

          const agentType = String(props.agent_type || "").toLowerCase();
          const isBus = agentType === "busdriver" || lower.includes("busdriver");
          const isTram = agentType === "tramdriver" || lower.includes("tramdriver");

          if (isBus || isTram) {
            const sid = Number(props.StableId ?? transit.length);
            const pax = Math.max(0, Number(props.PassengerAmount ?? 0));
            const flat = encodeCoordsDelta(coords, tOriginUnix, 10, pax);
            if (flat.length >= 4) {
              transit.push({
                m: isTram ? "T" : "B",
                id: sid,
                line: String(props.Line || (isTram ? "T1" : "L300")),
                cap: isTram ? 256 : 105,
                p: flat,
              });
              if (isTram) {
                tramVehicles.add(sid);
                tramPeak = Math.max(tramPeak, pax);
              } else {
                busVehicles.add(sid);
                busPeak = Math.max(busPeak, pax);
              }
            }
          } else {
            const legMode = resolveMode(props.ActiveCapability, props.RouteMainModality);
            const mainMode = resolveMode(null, props.RouteMainModality);
            const summaryKey = CODE_TO_SUMMARY_KEY[mainMode] || "Walking";
            modeCounts[summaryKey] = (modeCounts[summaryKey] || 0) + 1;

            const rawChain = String(props.RouteModalities || props.RouteMainModality || "Walking");
            const tokens = rawChain.split(/[;,>|_\-\s]+/).filter(Boolean);
            const chainStr = tokens.join(" > ") || summaryKey;
            chainCounts.set(chainStr, (chainCounts.get(chainStr) || 0) + 1);
            if (tokens.length > 1) multimodalTrips++;

            const flat = encodeCoordsDelta(coords, tOriginUnix, 15, null);
            if (flat.length >= 3) {
              citizens.push({
                m: legMode,
                mm: mainMode,
                c: chainStr,
                l: Math.round(Number(props.RouteLength || 0)),
                p: flat,
              });
            }
          }
        }

        const pct = Math.min(99, Math.round((processedBytes / totalBytes) * 100));
        self.postMessage({ type: "progress", pct, features: featureCount });
      }
    }

    const totalTrips = citizens.length;
    const modeSharePct = {};
    for (const [k, v] of Object.entries(modeCounts)) {
      modeSharePct[k] = totalTrips > 0 ? Number(((v / totalTrips) * 100).toFixed(2)) : 0;
    }
    const topSequences = Object.fromEntries(
      [...chainCounts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 10)
    );

    const summary = {
      scenario: "local_session",
      total_trips: totalTrips,
      mode_counts: modeCounts,
      mode_share_pct: modeSharePct,
      multimodal_trips: multimodalTrips,
      multimodal_share_pct: totalTrips > 0 ? Number(((multimodalTrips / totalTrips) * 100).toFixed(2)) : 0,
      top_sequences: topSequences,
      transit_occupancy: [
        {
          mode: "Bus",
          line: "L300",
          vehicles_dispatched: busVehicles.size,
          peak_passengers: busPeak,
          peak_utilization_pct: busVehicles.size > 0 ? Number(((busPeak / 105) * 100).toFixed(2)) : null,
        },
        {
          mode: "Tram (T1)",
          line: "T1",
          vehicles_dispatched: tramVehicles.size,
          peak_passengers: tramPeak,
          peak_utilization_pct: tramVehicles.size > 0 ? Number(((tramPeak / 256) * 100).toFixed(2)) : null,
        },
      ],
    };

    self.postMessage({
      type: "done",
      bundle: { id: "local_session", tOriginUnix, scale: SCALE, citizens, transit },
      summary,
      fileNames: files.map((f) => f.name),
    });
  } catch (err) {
    self.postMessage({ type: "error", message: err?.message || String(err) });
  }
};
