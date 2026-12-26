/**
 * Shared pure-JS trajectory decoder, temporal interpolator, and streaming
 * GeoJSON Feature scanner used by map.js, geojson-worker.js, and node --test.
 */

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

  // Binary search for largest index lo where points[lo].t <= tSec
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

  // Binary search for first keyframe strictly after tStart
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

/**
 * Scan a text buffer for complete GeoJSON Feature objects using string-aware
 * brace matching so nested properties, escaped quotes, and arbitrary chunk
 * boundaries never drop or corrupt features.
 */
export function scanGeoJsonFeaturesChunk(buffer, eof = false) {
  const features = [];
  FEATURE_PREFIX_RE.lastIndex = 0;
  let searchPos = 0;
  let lastConsumed = 0;

  while (searchPos < buffer.length) {
    FEATURE_PREFIX_RE.lastIndex = searchPos;
    const match = FEATURE_PREFIX_RE.exec(buffer);
    if (!match) {
      // Keep a short tail in case '{"type":"Feature"' splits across chunks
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
          // backslash
          escaped = true;
        } else if (ch === 34) {
          // double quote
          inString = false;
        }
      } else {
        if (ch === 34) {
          inString = true;
        } else if (ch === 123) {
          // '{'
          depth++;
        } else if (ch === 125) {
          // '}'
          depth--;
          if (depth === 0) {
            end = i + 1;
            break;
          }
        }
      }
    }

    if (end === -1) {
      // Incomplete feature spanning chunk boundary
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

/**
 * Group per-feature transit segments by (mode, StableId), sort chronologically,
 * filter non-finite coordinates, preserve passenger-count transitions, and
 * delta-encode into flat `[t0, lon0_e5, lat0_e5, pax0, dt, dlon, dlat, pax, ...]`.
 */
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

    // Deduplicate identical timestamps (keep latest pax)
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

const CODE_TO_SUMMARY_KEY = { W: "Walking", B: "Bus", C: "CyclingRentalBike", T: "Train" };

/**
 * Compute a scenario summary object directly from a decoded/compact scenario bundle
 * (used when dropping a pre-exported scenario `.json` locally).
 */
export function summarizeScenarioBundle(bundle) {
  const citizens = Array.isArray(bundle?.citizens) ? bundle.citizens : [];
  const transit = Array.isArray(bundle?.transit) ? bundle.transit : [];

  const modeCounts = { Walking: 0, Bus: 0, CyclingRentalBike: 0, Train: 0 };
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

  const summarizeTransitMode = (modeCode, label, defaultLine, cap) => {
    const vehicles = transit.filter((t) => t.m === modeCode);
    const ids = new Set();
    let peak = 0;
    for (const v of vehicles) {
      ids.add(v.id);
      const pts = v.p || [];
      for (let i = 3; i < pts.length; i += 4) {
        if (pts[i] > peak) peak = pts[i];
      }
    }
    const dispatched = ids.size;
    return {
      mode: label,
      line: vehicles[0]?.line || defaultLine,
      vehicles_dispatched: dispatched,
      peak_passengers: peak,
      peak_utilization_pct: dispatched > 0 && cap > 0 ? Number(((peak / cap) * 100).toFixed(2)) : null,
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
      summarizeTransitMode("B", "Bus", "L300", 105),
      summarizeTransitMode("T", "Tram (T1)", "T1", 256),
    ],
  };
}
