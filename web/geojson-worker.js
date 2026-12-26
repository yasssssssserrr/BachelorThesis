/**
 * Dedicated Web Worker for streaming multi-file GeoJSON or scenario JSON import
 * using 2 MB File.slice() byte chunks + streaming UTF-8 TextDecoder so ~200 MB
 * MARS Citizen_trips.geojson files never block the main thread or corrupt UTF-8.
 */
import {
  groupAndEncodeTransitSegments,
  scanGeoJsonFeaturesChunk,
  summarizeScenarioBundle,
} from "./decoder.js";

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

function resolveMode(activeCap, routeMain) {
  if (activeCap !== undefined && activeCap !== null && typeof activeCap !== "boolean") {
    if (typeof activeCap === "number" && Number.isFinite(activeCap)) {
      const mapped = ACTIVE_CAP_TO_CODE[Math.trunc(activeCap)];
      if (mapped) return mapped;
    } else if (typeof activeCap === "string" && /^\s*\d+\s*$/.test(activeCap)) {
      const mapped = ACTIVE_CAP_TO_CODE[Number(activeCap.trim())];
      if (mapped) return mapped;
    }
  }
  if (routeMain) {
    const norm = String(routeMain).toLowerCase().replace(/[^a-z]+/g, "");
    if (NAME_TO_CODE[norm]) return NAME_TO_CODE[norm];
  }
  return "W";
}

function encodeCitizenDelta(coords, originUnix, stepSec) {
  if (!Array.isArray(coords) || coords.length === 0) return [];
  const raw = [];
  for (let i = 0; i < coords.length; i++) {
    const c = coords[i];
    if (!Array.isArray(c) || c.length < 2) continue;
    const lon = Number(c[0]);
    const lat = Number(c[1]);
    if (!Number.isFinite(lon) || !Number.isFinite(lat)) continue;
    const t = c.length >= 4 && Number.isFinite(Number(c[3])) ? Math.round(Number(c[3]) - originUnix) : i;
    raw.push([t, Math.round(lon * SCALE), Math.round(lat * SCALE)]);
  }
  if (!raw.length) return [];
  if (raw.length === 1) return [raw[0][0], raw[0][1], raw[0][2]];

  raw.sort((a, b) => a[0] - b[0]);
  const flat = [raw[0][0], raw[0][1], raw[0][2]];
  let prevT = raw[0][0];
  let prevX = raw[0][1];
  let prevY = raw[0][2];

  for (let i = 1; i < raw.length; i++) {
    const [t, x, y] = raw[i];
    const isEnd = i === raw.length - 1;
    if (!isEnd && t - prevT < stepSec) continue;
    flat.push(t - prevT, x - prevX, y - prevY);
    prevT = t;
    prevX = x;
    prevY = y;
  }
  return flat;
}

self.onmessage = async (ev) => {
  const { files, tOriginUnix = 1735714800 } = ev.data;
  try {
    const totalBytes = files.reduce((acc, f) => acc + (f.size || 0), 0) || 1;
    let processedBytes = 0;
    let featureCount = 0;

    // Safe peek for single pre-exported scenario JSON bundle (never read huge GeoJSON into memory)
    if (files.length === 1 && files[0].name.toLowerCase().endsWith(".json") && files[0].size < 25 * 1024 * 1024) {
      const head = await files[0].slice(0, 512).text();
      if (!head.includes('"FeatureCollection"')) {
        const parsed = JSON.parse(await files[0].text());
        if (parsed && Array.isArray(parsed.citizens)) {
          const computedSummary = summarizeScenarioBundle(parsed);
          self.postMessage({
            type: "done",
            bundle: parsed,
            summary: computedSummary,
            fileNames: [files[0].name],
          });
          return;
        }
      }
    }

    const citizens = [];
    const rawTransitSegments = [];

    for (const file of files) {
      const lower = file.name.toLowerCase();
      const textDecoder = new TextDecoder("utf-8");
      let offset = 0;
      let remainder = "";

      while (offset < file.size) {
        const end = Math.min(file.size, offset + CHUNK_BYTES);
        const eof = end >= file.size;
        const buf = await file.slice(offset, end).arrayBuffer();
        const text = textDecoder.decode(buf, { stream: !eof }) + (eof ? textDecoder.decode() : "");
        processedBytes += end - offset;
        offset = end;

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
            rawTransitSegments.push({
              m: isTram ? "T" : "B",
              id: Number.isFinite(Number(props.StableId)) ? Number(props.StableId) : rawTransitSegments.length,
              line: String(props.Line || (isTram ? "T1" : "L300")),
              cap: isTram ? 256 : 105,
              pax: Math.max(0, Number(props.PassengerAmount ?? 0)),
              coords,
            });
          } else {
            const legMode = resolveMode(props.ActiveCapability, props.RouteMainModality);
            const mainMode = resolveMode(null, props.RouteMainModality);
            const rawChain = String(props.RouteModalities || props.RouteMainModality || "Walking");
            const tokens = rawChain.split(/[;,>|_\-\s]+/).filter(Boolean);
            const chainStr = tokens.join(" > ") || "Walking";

            const flat = encodeCitizenDelta(coords, tOriginUnix, 15);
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

    const transit = groupAndEncodeTransitSegments(rawTransitSegments, tOriginUnix, 10, SCALE);
    const bundle = { id: "local_session", tOriginUnix, scale: SCALE, citizens, transit };
    const summary = summarizeScenarioBundle(bundle);

    self.postMessage({
      type: "done",
      bundle,
      summary,
      fileNames: files.map((f) => f.name),
    });
  } catch (err) {
    self.postMessage({ type: "error", message: err?.message || String(err) });
  }
};
