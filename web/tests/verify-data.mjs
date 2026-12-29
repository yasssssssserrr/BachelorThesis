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

test("web/data total footprint stays within 6 MB budget", () => {
  let total = 0;
  const walk = (dir) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else total += fs.statSync(full).size;
    }
  };
  walk(dataDir);
  assert.ok(total > 100_000, `Expected non-trivial web/data payload, got ${total} bytes`);
  assert.ok(total <= 6 * 1024 * 1024, `web/data exceeded 6 MiB budget: ${total} bytes`);
});

test("static_layers.json contains valid Casablanca Corridor v2 geometries and stations", () => {
  const staticPath = path.join(dataDir, "static_layers.json");
  const layers = parseStrictJson(staticPath);
  assert.ok(layers.aoi.length >= 1, "AOI polygon missing");
  assert.ok(layers.roads.length > 500, "Road network unexpectedly small");
  assert.ok(layers.tramNetwork.length >= 4, "Tram T1-T4 network missing");
  assert.ok(layers.tramStations.length >= 45, "Expected >=45 Tram T1-T4 stations");
  assert.ok(layers.tramStations.some((s) => s.interchange), "Expected multi-line tram interchanges");
  assert.ok(layers.oncfStations.length >= 4, "Expected >=4 ONCF TNR stations");
  assert.ok(layers.oncfRail.length >= 1, "ONCF TNR rail track missing");
  assert.ok(layers.busStations.length >= 50, "Expected >=50 bus stations");
  assert.equal(layers.bikeStations.length, 12, "Expected 12 shared bike hubs");
  assert.ok(layers.carParking.length >= 60, "Expected >=60 car parking hubs");

  const bikeIds = new Set(layers.bikeStations.map((b) => b.id));
  assert.equal(bikeIds.size, layers.bikeStations.length, "Bike hub IDs must be unique");
  for (const b of layers.bikeStations) {
    assert.equal(b.capacity, 12, `Expected bike hub capacity 12, got ${b.capacity}`);
  }

  for (const st of [
    ...layers.tramStations,
    ...layers.oncfStations,
    ...layers.busStations,
    ...layers.bikeStations,
  ]) {
    assert.ok(st.lon > -7.75 && st.lon < -7.55, `Station lon out of corridor bounds: ${st.lon}`);
    assert.ok(st.lat > 33.45 && st.lat < 33.62, `Station lat out of corridor bounds: ${st.lat}`);
  }
});

test("manifest.json and all 6 scenario bundles match results/scenario_comparison.csv", () => {
  const manifest = parseStrictJson(path.join(dataDir, "manifest.json"));
  const csvRows = parseCsvRows(resultsCsv);
  assert.equal(manifest.version, "5.0.0");
  assert.deepEqual(manifest.modes, ["W", "D", "P", "G", "B", "C", "T", "R"]);
  assert.ok(manifest.lines.includes("T3") && manifest.lines.includes("T4") && manifest.lines.includes("BW2") && manifest.lines.includes("GT1"));
  assert.ok(manifest.validation && Array.isArray(manifest.validation.modes) && manifest.validation.modes.length === 8);
  assert.equal(manifest.scenarios.length, 6);
  assert.equal(manifest.defaultScenario, "baseline");

  const csvByScenario = new Map(csvRows.map((r) => [r.scenario, r]));
  for (const scen of manifest.scenarios) {
    const csvRow = csvByScenario.get(scen.id);
    assert.ok(csvRow, `Scenario ${scen.id} missing from results/scenario_comparison.csv`);

    const bundle = parseStrictJson(path.join(repoRoot, "web", scen.dataFile));
    assert.equal(bundle.id, scen.id);
    assert.equal(bundle.scale, 100000);
    assert.ok(bundle.citizens.length > 0, `No citizen segments in ${scen.id}`);

    for (const c of bundle.citizens) {
      assert.ok(["W", "D", "P", "G", "B", "C", "T", "R"].includes(c.m), `Invalid mode ${c.m}`);
      assert.equal(c.p.length % 3, 0, "Citizen track array length must be multiple of 3");
      assert.ok(c.p.length >= 3);
      for (let i = 0; i < c.p.length; i++) {
        assert.ok(Number.isFinite(c.p[i]));
        if (i >= 3 && i % 3 === 0) assert.ok(c.p[i] >= 0, `Negative citizen dt at index ${i}`);
      }
    }
    for (const tr of bundle.transit) {
      assert.ok(["B", "G", "T", "R"].includes(tr.m), `Invalid transit mode ${tr.m}`);
      assert.equal(tr.p.length % 4, 0, "Transit track array length must be multiple of 4");
      assert.ok(tr.p.length >= 4);
      for (let i = 0; i < tr.p.length; i++) {
        assert.ok(Number.isFinite(tr.p[i]));
        if (i >= 4 && i % 4 === 0) assert.ok(tr.p[i] >= 0, `Negative transit dt at index ${i}`);
      }
    }

    if (scen.id === "tram_disruption") {
      assert.equal(bundle.transit.filter((t) => t.m === "T").length, 0);
      assert.equal(scen.comparison.tram_peak_utilization_pct, null);
    }
  }
});
