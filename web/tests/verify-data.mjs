import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, "../..");
const dataDir = path.join(repoRoot, "web", "data");
const resultsCsv = path.join(repoRoot, "results", "scenario_comparison.csv");

function parseStrictJson(filePath) {
  const raw = fs.readFileSync(filePath, "utf8");
  assert.doesNotMatch(raw, /\bNaN\b|\bInfinity\b/, `Non-standard JSON token in ${filePath}`);
  return JSON.parse(raw);
}

function parseCsvRows(filePath) {
  const lines = fs.readFileSync(filePath, "utf8").trim().split(/\r?\n/);
  const headers = lines[0].split(",");
  return lines.slice(1).map((line) => {
    const vals = line.split(",");
    const row = {};
    headers.forEach((h, i) => {
      row[h] = vals[i];
    });
    return row;
  });
}

test("web/data total footprint stays within 4 MB budget", () => {
  let total = 0;
  const walk = (dir) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else total += fs.statSync(full).size;
    }
  };
  walk(dataDir);
  assert.ok(total > 50_000, `Expected non-trivial web/data payload, got ${total} bytes`);
  assert.ok(total <= 4_000_000, `web/data exceeded 4 MB budget: ${total} bytes`);
});

test("static_layers.json contains valid Casablanca geometries and stations", () => {
  const layers = parseStrictJson(path.join(dataDir, "static_layers.json"));
  assert.ok(layers.aoi.length >= 1, "AOI polygon missing");
  assert.ok(layers.roads.length > 50, "Road network unexpectedly small");
  assert.ok(layers.tramTrack.length >= 1, "Tram T1 track missing");
  assert.equal(layers.tramStations.length, 5, "Expected 5 Tram T1 stations");
  assert.ok(layers.busStations.length >= 10, "Expected Bus L300 stations");
  assert.ok(layers.bikeStations.length >= 1, "Expected shared bike hubs");

  for (const st of [...layers.tramStations, ...layers.busStations, ...layers.bikeStations]) {
    assert.ok(st.lon > -7.8 && st.lon < -7.4, `Station lon out of Casablanca bounds: ${st.lon}`);
    assert.ok(st.lat > 33.4 && st.lat < 33.7, `Station lat out of Casablanca bounds: ${st.lat}`);
  }
});

test("manifest.json and all 5 scenario bundles match results/scenario_comparison.csv", () => {
  const manifest = parseStrictJson(path.join(dataDir, "manifest.json"));
  const csvRows = parseCsvRows(resultsCsv);
  assert.equal(manifest.scenarios.length, 5);
  assert.equal(manifest.defaultScenario, "baseline");

  const csvByScenario = new Map(csvRows.map((r) => [r.scenario, r]));
  for (const scen of manifest.scenarios) {
    const csvRow = csvByScenario.get(scen.id);
    assert.ok(csvRow, `Scenario ${scen.id} missing from results/scenario_comparison.csv`);
    assert.equal(Number(scen.summary.total_trips), Number(csvRow.total_trips));

    const bundle = parseStrictJson(path.join(repoRoot, "web", scen.dataFile));
    assert.equal(bundle.id, scen.id);
    assert.equal(bundle.scale, 100000);
    assert.ok(bundle.citizens.length > 0, `No citizen segments in ${scen.id}`);

    // Validate delta-encoded track lengths and finite values
    for (const c of bundle.citizens) {
      assert.ok(["W", "B", "C", "T"].includes(c.m), `Invalid mode ${c.m}`);
      assert.equal(c.p.length % 3, 0, "Citizen track array length must be multiple of 3");
      assert.ok(c.p.length >= 3);
      for (const v of c.p) assert.ok(Number.isFinite(v));
    }
    for (const tr of bundle.transit) {
      assert.ok(["B", "T"].includes(tr.m));
      assert.equal(tr.p.length % 4, 0, "Transit track array length must be multiple of 4");
      assert.ok(tr.p.length >= 4);
    }

    if (scen.id === "tram_disruption") {
      assert.equal(bundle.transit.filter((t) => t.m === "T").length, 0);
      assert.equal(scen.comparison.tram_peak_utilization_pct, null);
    }
  }
});
