/**
 * Dedicated Web Worker for streaming multi-file GeoJSON or scenario JSON import
 * using 2 MB File.slice() byte chunks + streaming UTF-8 TextDecoder so ~200-450 MB
 * MARS Citizen_trips.geojson files never block the main thread or corrupt UTF-8.
 * Supports both v1 and v2 (6-mode + TrainDriver_trips.geojson) formats.
 */
import {
  groupAndEncodeTransitSegments,
  resolveModeCode,
  scanGeoJsonFeaturesChunk,
  summarizeScenarioBundle,
} from "./decoder.js";

const SCALE = 100000;
const CHUNK_BYTES = 2 * 1024 * 1024;
const LINE_CAPS = { T1: 256, T2: 256, T3: 256, T4: 256, TNR: 600, BW1: 140, BW2: 140, GT1: 6, GT2: 6, GT3: 6, GT4: 6, GT5: 6, L300: 105, L7: 105, L9E: 105 };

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
    let minRawT = Infinity;
    let maxRawT = -Infinity;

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
          const isTrain = agentType === "traindriver" || lower.includes("traindriver");

          if (isBus || isTram || isTrain) {
            const line = String(props.Line || (isTram ? "T1" : isTrain ? "TNR" : "L300"));
            const isGt = isBus && line.toUpperCase().startsWith("GT");
            const m = isTram ? "T" : isTrain ? "R" : isGt ? "G" : "B";
            const cap = LINE_CAPS[line] || (isTram ? 256 : isTrain ? 600 : isGt ? 6 : 105);
            rawTransitSegments.push({
              m,
              id: Number.isFinite(Number(props.StableId)) ? Number(props.StableId) : rawTransitSegments.length,
              line,
              cap,
              pax: Math.max(0, Number(props.PassengerAmount ?? 0)),
              coords,
            });
          } else {
            const railKind = props.ActiveRailKind || "";
            const busKind = props.ActiveBusKind || "";
            const legMode = resolveModeCode(props.ActiveCapability, props.RouteMainModality, railKind, busKind);
            const mainMode = resolveModeCode(null, props.RouteMainModality, railKind, busKind);
            const rawChain = String(props.RouteModalities || props.RouteMainModality || "Walking");
            const tokens = rawChain.split(/[;,>|_\-\s]+/).filter(Boolean);
            const chainStr = tokens.join(" > ") || "Walking";

            const flat = encodeCitizenDelta(coords, tOriginUnix, 15);
            if (flat.length >= 3) {
              if (flat[0] < minRawT) minRawT = flat[0];
              let endT = flat[0];
              for (let k = 3; k < flat.length; k += 3) endT += flat[k];
              if (endT > maxRawT) maxRawT = endT;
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
    for (const tr of transit) {
      if (tr.p.length >= 4) {
        if (tr.p[0] < minRawT) minRawT = tr.p[0];
        let endT = tr.p[0];
        for (let k = 4; k < tr.p.length; k += 4) endT += tr.p[k];
        if (endT > maxRawT) maxRawT = endT;
      }
    }
    // Auto-normalize non-07:00 runs so dropped custom time windows remain visible in [0, durationSec]
    let effectiveOrigin = tOriginUnix;
    let durationSec = 10800;
    if (Number.isFinite(minRawT) && (minRawT < -3600 || minRawT > 86400)) {
      effectiveOrigin = tOriginUnix + minRawT;
      for (const c of citizens) if (c.p.length >= 3) c.p[0] -= minRawT;
      for (const tr of transit) if (tr.p.length >= 4) tr.p[0] -= minRawT;
      durationSec = Math.max(600, maxRawT - minRawT);
    } else if (Number.isFinite(maxRawT) && maxRawT > durationSec) {
      durationSec = maxRawT;
    }

    const bundle = { id: "local_session", tOriginUnix: effectiveOrigin, durationSec, scale: SCALE, citizens, transit };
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
