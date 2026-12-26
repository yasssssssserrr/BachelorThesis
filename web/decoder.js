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
