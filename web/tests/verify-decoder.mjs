import assert from "node:assert/strict";
import test from "node:test";

import {
  computeHeatmapGrid,
  decodeCitizenTrack,
  decodeTransitTrack,
  escapeHtml,
  groupAndEncodeTransitSegments,
  resolveModeCode,
  sampleTrackAtTime,
  sampleTrailWindow,
  scanGeoJsonFeaturesChunk,
  summarizeScenarioBundle,
} from "../decoder.js";

test("decodeCitizenTrack handles single-point and delta-encoded tracks cleanly", () => {
  const single = decodeCitizenTrack([120, -765123, 3354123], 100000);
  assert.equal(single.length, 1);
  assert.deepEqual(single[0], { t: 120, lon: -7.65123, lat: 33.54123 });

  const multi = decodeCitizenTrack([0, -765000, 3354000, 30, 100, -50, 30, 0, 0], 100000);
  assert.equal(multi.length, 3);
  assert.deepEqual(multi[1], { t: 30, lon: -7.649, lat: 33.5395 });
  assert.deepEqual(multi[2], { t: 60, lon: -7.649, lat: 33.5395 });
});

test("decodeTransitTrack reconstructs timestamps, coordinates, and passenger counts", () => {
  const tr = decodeTransitTrack([10, -767000, 3353500, 0, 20, 500, 100, 4, 20, 500, 100, 2], 100000);
  assert.equal(tr.length, 3);
  assert.equal(tr[0].pax, 0);
  assert.equal(tr[1].pax, 4);
  assert.equal(tr[2].t, 50);
  assert.equal(tr[2].pax, 2);
});

test("resolveModeCode handles all 8 Casablanca modes (incl. Petit & Grand Taxi) and v1 fallback", () => {
  assert.equal(resolveModeCode(0, "Bus", ""), "W");
  assert.equal(resolveModeCode(2, "Walking", ""), "C");
  assert.equal(resolveModeCode(3, "CarDriving", ""), "D");
  assert.equal(resolveModeCode(4, "CarRentalDriving", ""), "P");
  assert.equal(resolveModeCode(7, "Train", "Tram"), "T");
  assert.equal(resolveModeCode(7, "Train", "Train"), "R");
  assert.equal(resolveModeCode(7, "Train", undefined), "T"); // v1 fallback
  assert.equal(resolveModeCode(8, "Bus", ""), "B");
  assert.equal(resolveModeCode(8, "Bus", "", "GrandTaxi"), "G");
  assert.equal(resolveModeCode(null, "CarDriving", ""), "D");
  assert.equal(resolveModeCode(null, "CarRentalDriving", ""), "P");
  assert.equal(resolveModeCode(null, "Train", "Train"), "R");
});

test("computeHeatmapGrid bins coordinates deterministically and handles empty input", () => {
  const bounds = { minLon: -7.685, maxLon: -7.600, minLat: 33.495, maxLat: 33.582 };
  const empty = computeHeatmapGrid([], bounds, 10, 10);
  assert.equal(empty.max, 0);
  assert.equal(empty.cells.length, 100);

  const pts = [
    { lon: -7.65, lat: 33.54 },
    { lon: -7.65, lat: 33.54 },
    { lon: -7.62, lat: 33.57 },
    { lon: -99.0, lat: 0.0 }, // out-of-bounds ignored
  ];
  const grid = computeHeatmapGrid(pts, bounds, 10, 10);
  assert.equal(grid.max, 2);
  let sum = 0;
  for (let i = 0; i < grid.cells.length; i++) sum += grid.cells[i];
  assert.equal(sum, 3);
});

test("sampleTrackAtTime handles before/after bounds, midpoint interpolation, single-point, and zero-dt", () => {
  const track = decodeCitizenTrack([100, -765000, 3354000, 100, 1000, 2000], 100000);
  assert.equal(sampleTrackAtTime(track, 50), null);
  assert.equal(sampleTrackAtTime(track, 250), null);

  const mid = sampleTrackAtTime(track, 150);
  assert.ok(mid);
  assert.ok(Math.abs(mid.lon - -7.645) < 1e-6);
  assert.ok(Math.abs(mid.lat - 33.55) < 1e-6);

  const single = decodeCitizenTrack([120, -765123, 3354123], 100000);
  const hit = sampleTrackAtTime(single, 120);
  assert.ok(hit && Number.isFinite(hit.lon) && Number.isFinite(hit.lat));
  assert.equal(sampleTrackAtTime(single, 121), null);

  const zeroDt = [
    { t: 10, lon: -7.65, lat: 33.54 },
    { t: 10, lon: -7.64, lat: 33.55 },
  ];
  const zeroHit = sampleTrackAtTime(zeroDt, 10);
  assert.ok(zeroHit && Number.isFinite(zeroHit.lon) && Number.isFinite(zeroHit.lat));

  const transit = decodeTransitTrack([0, -767000, 3353500, 2, 100, 1000, 0, 5], 100000);
  const tMid = sampleTrackAtTime(transit, 50);
  assert.equal(tMid.pax, 2);
  const tEnd = sampleTrackAtTime(transit, 100);
  assert.equal(tEnd.pax, 5);
});

test("sampleTrailWindow returns bounded polyline ending at current interpolated position", () => {
  const track = decodeCitizenTrack([0, -765000, 3354000, 60, 600, 0, 60, 600, 0], 100000);
  const trail = sampleTrailWindow(track, 90, 60);
  assert.ok(trail.length >= 2);
  assert.ok(Math.abs(trail[0].lon - -7.647) < 1e-5);
  assert.ok(Math.abs(trail[trail.length - 1].lon - -7.641) < 1e-5);
});

test("scanGeoJsonFeaturesChunk extracts 100% of features across tiny arbitrary chunk boundaries", () => {
  const payload = JSON.stringify({
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        geometry: { type: "LineString", coordinates: [[-7.65, 33.54, 0, 1735714800]] },
        properties: { StableId: 1, RouteMainModality: "Walking", meta: { nested: true } },
      },
      {
        type: "Feature",
        geometry: { type: "LineString", coordinates: [[-7.64, 33.55, 0, 1735714900]] },
        properties: { StableId: 2, RouteMainModality: "Bus", note: 'escaped "quote" and } brace' },
      },
      {
        type: "Feature",
        geometry: { type: "LineString", coordinates: [[-7.63, 33.53, 0, 1735715000]] },
        properties: { StableId: 3, RouteMainModality: "Train", ActiveRailKind: "Train" },
      },
    ],
  });

  let tail = "";
  const features = [];
  for (let i = 0; i < payload.length; i += 37) {
    const chunk = payload.slice(i, i + 37);
    const eof = i + 37 >= payload.length;
    const res = scanGeoJsonFeaturesChunk(tail + chunk, eof);
    features.push(...res.features);
    tail = res.remainder;
  }

  assert.equal(features.length, 3);
  assert.deepEqual(
    features.map((f) => f.properties.StableId),
    [1, 2, 3]
  );
  assert.equal(features[0].properties.meta.nested, true);
  assert.equal(features[1].properties.note, 'escaped "quote" and } brace');
});

test("escapeHtml neutralizes HTML tags and attribute breakouts", () => {
  assert.equal(
    escapeHtml('<img src=x onerror="alert(1)">\'&'),
    "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;&#39;&amp;"
  );
  assert.equal(escapeHtml(null), "");
  assert.equal(escapeHtml(42), "42");
});

test("groupAndEncodeTransitSegments merges features by StableId, sorts timestamps, and preserves pax changes", () => {
  const origin = 1735714800;
  const merged = groupAndEncodeTransitSegments(
    [
      {
        m: "B",
        id: 7,
        line: "BW1",
        cap: 140,
        pax: 4,
        coords: [
          [-7.65, 33.54, 0, origin + 30],
          [Number.NaN, 33.54, 0, origin + 35],
          [-7.64, 33.54, 0, origin + 50],
        ],
      },
      {
        m: "B",
        id: 7,
        line: "BW1",
        cap: 140,
        pax: 1,
        coords: [
          [-7.66, 33.53, 0, origin + 0],
          [-7.655, 33.535, 0, origin + 20],
        ],
      },
    ],
    origin,
    10
  );
  assert.equal(merged.length, 1);
  assert.equal(merged[0].id, 7);
  const decoded = decodeTransitTrack(merged[0].p, 100000);
  assert.equal(decoded[0].t, 0);
  assert.equal(decoded[0].pax, 1);
  assert.ok(decoded.some((pt) => pt.t === 30 && pt.pax === 4));
  assert.equal(decoded[decoded.length - 1].t, 50);
  assert.ok(decoded.every((pt) => Number.isFinite(pt.lon) && Number.isFinite(pt.lat)));
});

test("summarizeScenarioBundle computes 6-mode summary including CarDriving, Tram, and ONCF Rail", () => {
  const bundle = {
    id: "tram_disruption",
    scale: 100000,
    citizens: [
      { m: "W", mm: "W", c: "Walking", l: 300, p: [0, -765000, 3354000] },
      { m: "D", mm: "D", c: "Walking > CarDriving > Walking", l: 3500, p: [0, -765000, 3354000] },
      { m: "B", mm: "B", c: "Walking > Bus > Walking", l: 1800, p: [0, -765000, 3354000] },
      { m: "R", mm: "R", c: "Walking > Train > Walking", l: 5200, p: [0, -765000, 3354000] },
    ],
    transit: [
      { m: "B", id: 1, line: "BW1", cap: 140, p: [0, -765000, 3354000, 6, 30, 100, 0, 9] },
      { m: "R", id: 5, line: "TNR", cap: 600, p: [0, -765000, 3354000, 3, 30, 100, 0, 12] },
    ],
  };
  const summary = summarizeScenarioBundle(bundle);
  assert.equal(summary.total_trips, 4);
  assert.equal(summary.mode_counts.Walking, 1);
  assert.equal(summary.mode_counts.CarDriving, 1);
  assert.equal(summary.mode_counts.Bus, 1);
  assert.equal(summary.mode_counts.Tram, 0);
  assert.equal(summary.mode_counts.Train, 1);
  assert.equal(summary.multimodal_trips, 3);
  const busRow = summary.transit_occupancy.find((r) => r.mode === "Bus");
  const tramRow = summary.transit_occupancy.find((r) => r.mode === "Tram");
  const trainRow = summary.transit_occupancy.find((r) => r.mode === "Train");
  assert.equal(busRow.vehicles_dispatched, 1);
  assert.equal(busRow.peak_passengers, 9);
  assert.equal(tramRow.vehicles_dispatched, 0);
  assert.equal(tramRow.peak_utilization_pct, null);
  assert.equal(trainRow.vehicles_dispatched, 1);
  assert.equal(trainRow.peak_passengers, 12);
});

test("TextDecoder stream preserves UTF-8 multibyte chars split across chunk boundaries", () => {
  const raw = JSON.stringify({
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        geometry: { type: "Point", coordinates: [-7.65, 33.54] },
        properties: { name: "Sidi Maârouf · Facultés" },
      },
    ],
  });
  const bytes = new TextEncoder().encode(raw);
  const aIdx = bytes.indexOf(0xc3);
  assert.ok(aIdx > 0);
  const dec = new TextDecoder("utf-8");
  let tail = "";
  const feats = [];
  for (const [slice, isLast] of [
    [bytes.subarray(0, aIdx + 1), false],
    [bytes.subarray(aIdx + 1), true],
  ]) {
    const chunk = dec.decode(slice, { stream: !isLast }) + (isLast ? dec.decode() : "");
    const res = scanGeoJsonFeaturesChunk(tail + chunk, isLast);
    feats.push(...res.features);
    tail = res.remainder;
  }
  assert.equal(feats.length, 1);
  assert.equal(feats[0].properties.name, "Sidi Maârouf · Facultés");
});
