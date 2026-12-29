/**
 * Shared pure-JS trajectory decoder, temporal interpolator, spatial heatmap
 * binner, and streaming GeoJSON Feature scanner used by map.js,
 * geojson-worker.js, and node --test.
 */

const ACTIVE_CAP_TO_CODE = { 0: "W", 1: "C", 2: "C", 3: "D", 4: "P", 7: "T", 8: "B" };
const NAME_TO_CODE = {
  walking: "W",
  cardriving: "D",
  car: "D",
  carrentaldriving: "P",
  petittaxi: "P",
  grandtaxi: "G",
  bus: "B",
  cyclingrentalbike: "C",
  cyclingownbike: "C",
  cycling: "C",
  tram: "T",
  train: "T",
};

export function resolveModeCode(activeCap, routeMain, activeRailKind = "", activeBusKind = "") {
  const rk = activeRailKind ? String(activeRailKind).trim() : "";
  const bk = activeBusKind ? String(activeBusKind).trim() : "";
  const finalize = (code) => {
    if (code === "T" && rk === "Train") return "R";
    if (code === "B" && bk === "GrandTaxi") return "G";
    return code;
  };

  if (activeCap !== undefined && activeCap !== null && typeof activeCap !== "boolean") {
    if (typeof activeCap === "number" && Number.isFinite(activeCap)) {
      const mapped = ACTIVE_CAP_TO_CODE[Math.trunc(activeCap)];
      if (mapped) return finalize(mapped);
    } else if (typeof activeCap === "string" && /^\s*\d+\s*$/.test(activeCap)) {
      const mapped = ACTIVE_CAP_TO_CODE[Number(activeCap.trim())];
      if (mapped) return finalize(mapped);
    } else if (typeof activeCap === "string") {
      const norm = activeCap.toLowerCase().replace(/[^a-z]+/g, "");
      if (NAME_TO_CODE[norm]) return finalize(NAME_TO_CODE[norm]);
    }
  }
  if (routeMain) {
    const norm = String(routeMain).toLowerCase().replace(/[^a-z]+/g, "");
    if (NAME_TO_CODE[norm]) return finalize(NAME_TO_CODE[norm]);
  }
  return "W";
}

export function computeHeatmapGrid(points, bounds, cols = 48, rows = 48) {
  const cells = new Float32Array(cols * rows);
  if (!Array.isArray(points) || points.length === 0 || !bounds) {
    return { cols, rows, cells, max: 0 };
  }
  const spanLon = Math.max(bounds.maxLon - bounds.minLon, 1e-6);
  const spanLat = Math.max(bounds.maxLat - bounds.minLat, 1e-6);
  let max = 0;

  for (let i = 0; i < points.length; i++) {
    const pt = points[i];
    if (!pt || !Number.isFinite(pt.lon) || !Number.isFinite(pt.lat)) continue;
    if (
      pt.lon < bounds.minLon ||
      pt.lon > bounds.maxLon ||
      pt.lat < bounds.minLat ||
      pt.lat > bounds.maxLat
    ) {
      continue;
    }
    const cx = Math.min(cols - 1, Math.max(0, Math.floor(((pt.lon - bounds.minLon) / spanLon) * cols)));
    const cy = Math.min(rows - 1, Math.max(0, Math.floor(((bounds.maxLat - pt.lat) / spanLat) * rows)));
    const idx = cy * cols + cx;
    cells[idx] += 1;
    if (cells[idx] > max) max = cells[idx];
  }
  return { cols, rows, cells, max };
}

export function decodeCitizenTrack(flat, scale = 100000) {
  if (!Array.isArray(flat) || flat.length < 3) return [];
  const count = Math.floor(flat.length / 3);
  const pts = new Array(count);
  let t = 0;
  let lonQ = 0;
  let latQ = 0;
  for (let i = 0; i < count; i++) {
    const base = i * 3;
    if (i === 0) {
      t = flat[0];
      lonQ = flat[1];
      latQ = flat[2];
    } else {
      t += flat[base];
      lonQ += flat[base + 1];
      latQ += flat[base + 2];
    }
    pts[i] = { t, lon: lonQ / scale, lat: latQ / scale };
  }
  return pts;
}

export function decodeTransitTrack(flat, scale = 100000) {
  if (!Array.isArray(flat) || flat.length < 4) return [];
  const count = Math.floor(flat.length / 4);
  const pts = new Array(count);
  let t = 0;
  let lonQ = 0;
  let latQ = 0;
  for (let i = 0; i < count; i++) {
    const base = i * 4;
    if (i === 0) {
      t = flat[0];
      lonQ = flat[1];
      latQ = flat[2];
    } else {
      t += flat[base];
      lonQ += flat[base + 1];
      latQ += flat[base + 2];
    }
    pts[i] = { t, lon: lonQ / scale, lat: latQ / scale, pax: flat[base + 3] };
  }
  return pts;
}

export function sampleTrackAtTime(points, tSec) {
  const n = points.length;
  if (n === 0) return null;
  const first = points[0];
  const last = points[n - 1];
  if (tSec < first.t || tSec > last.t) return null;
  if (n === 1 || tSec === first.t) {
    return first.pax !== undefined
      ? { lon: first.lon, lat: first.lat, pax: first.pax }
      : { lon: first.lon, lat: first.lat };
  }
  if (tSec === last.t) {
    return last.pax !== undefined
      ? { lon: last.lon, lat: last.lat, pax: last.pax }
      : { lon: last.lon, lat: last.lat };
  }

  let lo = 0;
  let hi = n - 1;
  while (lo + 1 < hi) {
    const mid = (lo + hi) >> 1;
    if (points[mid].t <= tSec) lo = mid;
    else hi = mid;
  }

  const a = points[lo];
  const b = points[hi];
  const dt = b.t - a.t;
  const frac = dt > 0 ? (tSec - a.t) / dt : 0;
  const lon = a.lon + (b.lon - a.lon) * frac;
  const lat = a.lat + (b.lat - a.lat) * frac;
  if (a.pax !== undefined) {
    return { lon, lat, pax: a.pax };
  }
  return { lon, lat };
}

export function sampleTrailWindow(points, tSec, windowSec) {
  if (!windowSec || windowSec <= 0 || points.length < 2) return [];
  const head = sampleTrackAtTime(points, tSec);
  if (!head) return [];

  const tStart = Math.max(points[0].t, tSec - windowSec);
  const trail = [];
  const tail = sampleTrackAtTime(points, tStart);
  if (tail) trail.push(tail);

  let lo = 0;
  let hi = points.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (points[mid].t <= tStart) lo = mid + 1;
    else hi = mid;
  }

  for (let i = lo; i < points.length && points[i].t < tSec; i++) {
    trail.push({ lon: points[i].lon, lat: points[i].lat });
  }
  trail.push(head);
  return trail;
}

const FEATURE_PREFIX_RE = /\{\s*"type"\s*:\s*"Feature"/g;

export function scanGeoJsonFeaturesChunk(buffer, eof = false) {
  const features = [];
  FEATURE_PREFIX_RE.lastIndex = 0;
  let searchPos = 0;
  let lastConsumed = 0;

  while (searchPos < buffer.length) {
    FEATURE_PREFIX_RE.lastIndex = searchPos;
    const match = FEATURE_PREFIX_RE.exec(buffer);
    if (!match) {
      const keepLen = eof ? 0 : Math.min(32, buffer.length - lastConsumed);
      return {
        features,
        remainder: keepLen > 0 ? buffer.slice(buffer.length - keepLen) : "",
      };
    }

    const start = match.index;
    let depth = 0;
    let inString = false;
    let escaped = false;
    let end = -1;

    for (let i = start; i < buffer.length; i++) {
      const ch = buffer.charCodeAt(i);
      if (inString) {
        if (escaped) {
          escaped = false;
        } else if (ch === 92) {
          escaped = true;
        } else if (ch === 34) {
          inString = false;
        }
      } else {
        if (ch === 34) {
          inString = true;
        } else if (ch === 123) {
          depth++;
        } else if (ch === 125) {
          depth--;
          if (depth === 0) {
            end = i + 1;
            break;
          }
        }
      }
    }

    if (end === -1) {
      return {
        features,
        remainder: eof ? "" : buffer.slice(start),
      };
    }

    try {
      const parsed = JSON.parse(buffer.slice(start, end));
      if (parsed && parsed.type === "Feature") {
        features.push(parsed);
      }
    } catch {
      // Ignore malformed fragment
    }
    searchPos = end;
    lastConsumed = end;
  }

  return { features, remainder: "" };
}

const HTML_ESCAPE_MAP = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

export function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value).replace(/[&<>"']/g, (ch) => HTML_ESCAPE_MAP[ch]);
}

export function groupAndEncodeTransitSegments(rawSegments, originUnix, stepSec = 10, scale = 100000) {
  const byKey = new Map();
  for (const seg of rawSegments) {
    const key = `${seg.m}:${seg.id}`;
    if (!byKey.has(key)) {
      byKey.set(key, { m: seg.m, id: seg.id, line: seg.line, cap: seg.cap, raw: [] });
    }
    const bucket = byKey.get(key);
    const pax = Math.max(0, Math.round(Number(seg.pax) || 0));
    const coords = seg.coords || [];
    for (let i = 0; i < coords.length; i++) {
      const c = coords[i];
      if (!Array.isArray(c) || c.length < 2) continue;
      const lon = Number(c[0]);
      const lat = Number(c[1]);
      if (!Number.isFinite(lon) || !Number.isFinite(lat)) continue;
      const tVal = c.length >= 4 && Number.isFinite(Number(c[3])) ? Math.round(Number(c[3]) - originUnix) : i;
      bucket.raw.push([tVal, Math.round(lon * scale), Math.round(lat * scale), pax]);
    }
  }

  const out = [];
  for (const bucket of byKey.values()) {
    if (!bucket.raw.length) continue;
    bucket.raw.sort((a, b) => a[0] - b[0]);

    const dedup = [];
    for (const pt of bucket.raw) {
      if (dedup.length && dedup[dedup.length - 1][0] === pt[0]) {
        dedup[dedup.length - 1] = pt;
      } else {
        dedup.push(pt);
      }
    }

    const sampled = [dedup[0]];
    for (let i = 1; i < dedup.length - 1; i++) {
      const prevKept = sampled[sampled.length - 1];
      const prevRaw = dedup[i - 1];
      const curr = dedup[i];
      const paxChanged = curr[3] !== prevRaw[3] || curr[3] !== prevKept[3];
      if (paxChanged || curr[0] - prevKept[0] >= stepSec) {
        sampled.push(curr);
      }
    }
    if (dedup.length > 1 && sampled[sampled.length - 1] !== dedup[dedup.length - 1]) {
      sampled.push(dedup[dedup.length - 1]);
    }

    const flat = [sampled[0][0], sampled[0][1], sampled[0][2], sampled[0][3]];
    let prevT = sampled[0][0];
    let prevX = sampled[0][1];
    let prevY = sampled[0][2];
    for (let i = 1; i < sampled.length; i++) {
      const [t, x, y, pax] = sampled[i];
      flat.push(t - prevT, x - prevX, y - prevY, pax);
      prevT = t;
      prevX = x;
      prevY = y;
    }

    out.push({ m: bucket.m, id: bucket.id, line: bucket.line, cap: bucket.cap, p: flat });
  }
  return out;
}

const CODE_TO_SUMMARY_KEY = {
  W: "Walking",
  D: "CarDriving",
  P: "PetitTaxi",
  G: "GrandTaxi",
  B: "Bus",
  C: "CyclingRentalBike",
  T: "Tram",
  R: "Train",
};

export function summarizeScenarioBundle(bundle) {
  const citizens = Array.isArray(bundle?.citizens) ? bundle.citizens : [];
  const transit = Array.isArray(bundle?.transit) ? bundle.transit : [];

  const modeCounts = {
    Walking: 0,
    CarDriving: 0,
    PetitTaxi: 0,
    GrandTaxi: 0,
    Bus: 0,
    CyclingRentalBike: 0,
    Tram: 0,
    Train: 0,
  };
  const chainCounts = new Map();
  let multimodalTrips = 0;

  for (const c of citizens) {
    const key = CODE_TO_SUMMARY_KEY[c.mm || c.m] || "Walking";
    modeCounts[key] = (modeCounts[key] || 0) + 1;
    const chainStr = String(c.c || key);
    chainCounts.set(chainStr, (chainCounts.get(chainStr) || 0) + 1);
    if (chainStr.includes(">") || chainStr.includes("_")) multimodalTrips++;
  }

  const totalTrips = citizens.length;
  const modeSharePct = {};
  for (const [k, v] of Object.entries(modeCounts)) {
    modeSharePct[k] = totalTrips > 0 ? Number(((v / totalTrips) * 100).toFixed(2)) : 0;
  }

  const summarizeTransitMode = (modeCode, label, defaultLine, defaultCap) => {
    const vehicles = transit.filter((t) => t.m === modeCode);
    const ids = new Set();
    let peak = 0;
    let peakUtil = null;
    for (const v of vehicles) {
      ids.add(v.id);
      let vPeak = 0;
      const pts = v.p || [];
      for (let i = 3; i < pts.length; i += 4) {
        if (pts[i] > vPeak) vPeak = pts[i];
      }
      if (vPeak > peak) peak = vPeak;
      const cap = v.cap || defaultCap;
      if (cap > 0) {
        const u = (vPeak / cap) * 100;
        if (peakUtil === null || u > peakUtil) peakUtil = u;
      }
    }
    const dispatched = ids.size;
    return {
      mode: label,
      line: vehicles[0]?.line || defaultLine,
      vehicles_dispatched: dispatched,
      peak_passengers: peak,
      peak_utilization_pct: dispatched > 0 && peakUtil !== null ? Number(peakUtil.toFixed(2)) : null,
    };
  };

  return {
    scenario: bundle?.id || "local_session",
    total_trips: totalTrips,
    mode_counts: modeCounts,
    mode_share_pct: modeSharePct,
    multimodal_trips: multimodalTrips,
    multimodal_share_pct: totalTrips > 0 ? Number(((multimodalTrips / totalTrips) * 100).toFixed(2)) : 0,
    top_sequences: Object.fromEntries(
      [...chainCounts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 10)
    ),
    transit_occupancy: [
      summarizeTransitMode("T", "Tram", "T1–T4", 256),
      summarizeTransitMode("R", "Train", "TNR", 600),
      summarizeTransitMode("G", "GrandTaxi", "GT", 6),
      summarizeTransitMode("B", "Bus", "Bus", 105),
    ],
  };
}
