import {
  computeHeatmapGrid,
  decodeCitizenTrack,
  decodeTransitTrack,
  escapeHtml,
  sampleTrackAtTime,
  sampleTrailWindow,
} from "./decoder.js";

export const MODE_META = {
  W: { key: "Walking", label: "Walking", color: "#4C78A8" },
  D: { key: "CarDriving", label: "Private Car", color: "#8B5CF6" },
  P: { key: "PetitTaxi", label: "Petit Taxi (Red)", color: "#DC2626" },
  G: { key: "GrandTaxi", label: "Grand Taxi (White)", color: "#64748B" },
  B: { key: "Bus", label: "Bus / BW1–BW2", color: "#F58518" },
  C: { key: "CyclingRentalBike", label: "Shared Bike", color: "#54A24B" },
  T: { key: "Tram", label: "Tram (T1–T4)", color: "#0D9488" },
  R: { key: "Train", label: "ONCF Rail (TNR)", color: "#17BECF" },
};

export const LINE_COLORS = {
  T1: "#E45756",
  T2: "#C0392B",
  T3: "#0D9488",
  T4: "#3B82F6",
  TNR: "#17BECF",
  BW1: "#FF9F1C",
  BW2: "#E9C46A",
  GT1: "#64748B",
  GT2: "#475569",
  GT3: "#94A3B8",
  GT4: "#334155",
  GT5: "#CBD5E1",
  L300: "#F58518",
  L7: "#E07A5F",
  L9E: "#F2A65A",
};

const EARTH_RADIUS_M = 6371000;

export function haversineMeters(lon1, lat1, lon2, lat2) {
  const toRad = Math.PI / 180;
  const dLat = (lat2 - lat1) * toRad;
  const dLon = (lon2 - lon1) * toRad;
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(lat1 * toRad) * Math.cos(lat2 * toRad) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_RADIUS_M * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function lonToMercX(lon) {
  return (lon + 180) / 360;
}

function latToMercY(lat) {
  const rad = (lat * Math.PI) / 180;
  return (1 - Math.log(Math.tan(rad) + 1 / Math.cos(rad)) / Math.PI) / 2;
}

export class MobilityMap {
  constructor(canvas, tooltipEl, scaleLineEl, scaleLabelEl, osmAttrEl) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.tooltipEl = tooltipEl;
    this.scaleLineEl = scaleLineEl;
    this.scaleLabelEl = scaleLabelEl;
    this.osmAttrEl = osmAttrEl;

    this.width = 800;
    this.height = 560;
    this.dpr = Math.min(window.devicePixelRatio || 1, 2);

    this.bounds = { minLon: -7.685, maxLon: -7.580, minLat: 33.495, maxLat: 33.595 };
    this.centerX = 0.4787;
    this.centerY = 0.4023;
    this.worldScale = 1;

    this.staticLayers = null;
    this.citizens = [];
    this.transit = [];

    this.state = {
      timeSec: 4200,
      modes: { W: true, D: true, P: true, G: true, B: true, C: true, T: true, R: true },
      lines: { T1: true, T2: true, T3: true, T4: true, BW1: true, BW2: true, GT1: true, GT2: true, GT3: true, GT4: true, GT5: true, L300: true, L7: true, L9E: true, TNR: true },
      layers: {
        aoi: true,
        landuse: true,
        buildings: true,
        roads: true,
        busRoute: true,
        grandTaxiRoute: true,
        tramTrack: true,
        oncfRail: true,
        stations: true,
        taxiStands: true,
        parking: false,
        heatmap: false,
        trails: true,
        osmTiles: false,
      },
      trailSec: 180,
      theme: "light",
    };

    this.selected = null;
    this.hovered = null;
    this.onSelectCb = null;
    this.onCountsCb = null;
    this.onCameraCb = null;

    this._tileCache = new Map();
    this._heatCanvas = null;
    this._heatDirty = true;
    this._heatGrid = null;
    this._staticCanvas = null;
    this._staticCacheKey = "";
    this._hasSized = false;
    this._hasInitialFit = false;
    this._dragging = false;
    this._dragMoved = false;
    this._lastPtr = { x: 0, y: 0 };
    this._activeTransitScreen = [];

    this._bindEvents();
    this._setupResize();
  }

  onSelect(cb) {
    this.onSelectCb = cb;
  }

  onCounts(cb) {
    this.onCountsCb = cb;
  }

  onCameraChange(cb) {
    this.onCameraCb = cb;
  }

  getCamera() {
    return { centerX: this.centerX, centerY: this.centerY, worldScale: this.worldScale };
  }

  setCamera(cam, emit = false) {
    if (!cam) return;
    this._hasInitialFit = true;
    this.centerX = cam.centerX;
    this.centerY = cam.centerY;
    this.worldScale = cam.worldScale;
    this.render();
    if (emit && this.onCameraCb) this.onCameraCb(this.getCamera());
  }

  _emitCamera() {
    if (this.onCameraCb) this.onCameraCb(this.getCamera());
  }

  setStaticLayers(staticLayers, bounds) {
    this.staticLayers = staticLayers;
    if (bounds) this.bounds = bounds;
    this._heatDirty = true;
    this._staticCacheKey = "";
    if (this._hasSized) {
      this._hasInitialFit = true;
      this.resetView();
    } else {
      this._hasInitialFit = false;
    }
  }

  setScenarioData(bundle) {
    const scale = bundle.scale || 100000;
    this.citizens = (bundle.citizens || []).map((c) => {
      const pts = decodeCitizenTrack(c.p, scale);
      return {
        m: c.m || "W",
        mm: c.mm || c.m || "W",
        c: c.c || "",
        l: c.l || 0,
        pts,
        tMin: pts.length ? pts[0].t : Infinity,
        tMax: pts.length ? pts[pts.length - 1].t : -Infinity,
      };
    });

    this.transit = (bundle.transit || []).map((tr) => {
      const pts = decodeTransitTrack(tr.p, scale);
      return {
        m: tr.m || "B",
        id: tr.id,
        line: tr.line || "",
        cap: tr.cap || 100,
        pts,
        tMin: pts.length ? pts[0].t : Infinity,
        tMax: pts.length ? pts[pts.length - 1].t : -Infinity,
      };
    });

    this._heatDirty = true;
    this._staticCacheKey = "";
    if (this.selected && this.selected.kind === "vehicle") {
      this.selected = null;
      if (this.onSelectCb) this.onSelectCb(null);
    }
    this.render();
  }

  setState(patch) {
    const modesChanged = Boolean(patch.modes);
    this.state = {
      ...this.state,
      ...patch,
      modes: patch.modes ? { ...this.state.modes, ...patch.modes } : this.state.modes,
      lines: patch.lines ? { ...this.state.lines, ...patch.lines } : this.state.lines,
      layers: patch.layers ? { ...this.state.layers, ...patch.layers } : this.state.layers,
    };
    if (modesChanged) this._heatDirty = true;
    if (this.osmAttrEl) {
      this.osmAttrEl.hidden = !this.state.layers.osmTiles;
    }
    this.render();
  }

  resetView(emit = true) {
    const x1 = lonToMercX(this.bounds.minLon);
    const x2 = lonToMercX(this.bounds.maxLon);
    const y1 = latToMercY(this.bounds.maxLat);
    const y2 = latToMercY(this.bounds.minLat);

    this.centerX = (x1 + x2) / 2;
    this.centerY = (y1 + y2) / 2;
    const spanX = Math.max(x2 - x1, 1e-6);
    const spanY = Math.max(y2 - y1, 1e-6);
    const pad = 0.88;
    this.worldScale = Math.min((this.width * pad) / spanX, (this.height * pad) / spanY);
    this.render();
    if (emit) this._emitCamera();
  }

  zoomBy(factor, pivotX = this.width / 2, pivotY = this.height / 2, emit = true) {
    const worldBeforeX = this.centerX + (pivotX - this.width / 2) / this.worldScale;
    const worldBeforeY = this.centerY + (pivotY - this.height / 2) / this.worldScale;
    const nextScale = Math.max(18000, Math.min(this.worldScale * factor, 35_000_000));
    this.worldScale = nextScale;
    this.centerX = worldBeforeX - (pivotX - this.width / 2) / this.worldScale;
    this.centerY = worldBeforeY - (pivotY - this.height / 2) / this.worldScale;
    this.render();
    if (emit) this._emitCamera();
  }

  project(lon, lat) {
    const x = (lonToMercX(lon) - this.centerX) * this.worldScale + this.width / 2;
    const y = (latToMercY(lat) - this.centerY) * this.worldScale + this.height / 2;
    return [x, y];
  }

  _isLineEnabled(lineStr) {
    if (!lineStr) return true;
    const tokens = String(lineStr)
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    if (!tokens.length) return true;
    return tokens.some((tok) => this.state.lines[tok] !== false);
  }

  getNearbySummary(lon, lat, timeSec = this.state.timeSec) {
    const nearbyVehicles = [];
    for (const tr of this.transit) {
      if (timeSec < tr.tMin || timeSec > tr.tMax) continue;
      const pos = sampleTrackAtTime(tr.pts, timeSec);
      if (!pos) continue;
      const dist = haversineMeters(lon, lat, pos.lon, pos.lat);
      if (dist <= 80) {
        nearbyVehicles.push({
          id: tr.id,
          line: tr.line,
          mode: tr.m === "T" ? "Tram" : tr.m === "R" ? "ONCF Rail" : tr.m === "G" ? "Grand Taxi (White)" : "Bus",
          pax: pos.pax,
          cap: tr.cap,
          distM: Math.round(dist),
        });
      }
    }

    let nearbyCitizens = 0;
    for (const c of this.citizens) {
      if (!this.state.modes[c.m] || timeSec < c.tMin || timeSec > c.tMax) continue;
      const pos = sampleTrackAtTime(c.pts, timeSec);
      if (!pos) continue;
      if (haversineMeters(lon, lat, pos.lon, pos.lat) <= 120) {
        nearbyCitizens++;
      }
    }

    return { nearbyVehicles, nearbyCitizens };
  }

  getLiveVehicleState(kindId, modeCode, timeSec = this.state.timeSec) {
    const tr = this.transit.find((v) => v.id === kindId && v.m === modeCode);
    if (!tr) return null;
    const pos = sampleTrackAtTime(tr.pts, timeSec);
    return pos ? { ...tr, ...pos } : { ...tr, inactive: true };
  }

  _rebuildHeatmap() {
    this._heatDirty = false;
    const pts = [];
    for (const c of this.citizens) {
      if (!this.state.modes[c.m]) continue;
      for (let i = 0; i < c.pts.length; i += 2) {
        pts.push(c.pts[i]);
      }
    }
    const grid = computeHeatmapGrid(pts, this.bounds, 56, 56);
    this._heatGrid = grid;
    if (!this._heatCanvas) {
      this._heatCanvas = document.createElement("canvas");
    }
    this._heatCanvas.width = grid.cols;
    this._heatCanvas.height = grid.rows;
    const hctx = this._heatCanvas.getContext("2d");
    const img = hctx.createImageData(grid.cols, grid.rows);
    const maxVal = Math.max(grid.max, 1);
    for (let i = 0; i < grid.cells.length; i++) {
      const v = grid.cells[i];
      if (v <= 0) continue;
      const norm = Math.pow(v / maxVal, 0.55);
      // Warm amber -> crimson ramp
      const r = Math.round(245 - norm * 17);
      const g = Math.round(180 - norm * 130);
      const b = Math.round(50 + norm * 36);
      const a = Math.round(Math.min(210, norm * 215));
      const p = i * 4;
      img.data[p] = r;
      img.data[p + 1] = g;
      img.data[p + 2] = b;
      img.data[p + 3] = a;
    }
    hctx.putImageData(img, 0, 0);
  }

  _drawHeatmap(ctx) {
    if (this._heatDirty) this._rebuildHeatmap();
    if (!this._heatCanvas || !this._heatGrid || this._heatGrid.max <= 0) return;
    const [x1, y1] = this.project(this.bounds.minLon, this.bounds.maxLat);
    const [x2, y2] = this.project(this.bounds.maxLon, this.bounds.minLat);
    ctx.save();
    ctx.imageSmoothingEnabled = true;
    ctx.globalAlpha = this.state.theme === "dark" ? 0.65 : 0.55;
    ctx.drawImage(this._heatCanvas, x1, y1, x2 - x1, y2 - y1);
    ctx.restore();
  }

  _setupResize() {
    const updateSize = () => {
      const rect = this.canvas.parentElement.getBoundingClientRect();
      if (rect.width < 10 || rect.height < 10) return;
      this._hasSized = true;
      this.width = Math.round(rect.width);
      this.height = Math.round(rect.height);
      this.dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.canvas.width = Math.round(this.width * this.dpr);
      this.canvas.height = Math.round(this.height * this.dpr);
      if (this.staticLayers && !this._hasInitialFit) {
        this._hasInitialFit = true;
        this.resetView(false);
      } else {
        this.render();
      }
    };

    const ro = new ResizeObserver(updateSize);
    ro.observe(this.canvas.parentElement);
    updateSize();
  }

  _bindEvents() {
    this.canvas.addEventListener(
      "wheel",
      (ev) => {
        ev.preventDefault();
        const rect = this.canvas.getBoundingClientRect();
        const factor = ev.deltaY < 0 ? 1.18 : 1 / 1.18;
        this.zoomBy(factor, ev.clientX - rect.left, ev.clientY - rect.top, true);
      },
      { passive: false }
    );

    this.canvas.addEventListener("pointerdown", (ev) => {
      this._dragging = true;
      this._dragMoved = false;
      this._lastPtr = { x: ev.clientX, y: ev.clientY };
      this.canvas.setPointerCapture(ev.pointerId);
    });

    this.canvas.addEventListener("pointermove", (ev) => {
      const rect = this.canvas.getBoundingClientRect();
      const px = ev.clientX - rect.left;
      const py = ev.clientY - rect.top;

      if (this._dragging) {
        const dx = ev.clientX - this._lastPtr.x;
        const dy = ev.clientY - this._lastPtr.y;
        if (Math.abs(dx) > 2 || Math.abs(dy) > 2) this._dragMoved = true;
        this._lastPtr = { x: ev.clientX, y: ev.clientY };
        this.centerX -= dx / this.worldScale;
        this.centerY -= dy / this.worldScale;
        this.render();
        this._emitCamera();
        return;
      }

      const hit = this._hitTest(px, py);
      this.hovered = hit;
      this._updateTooltip(hit, px, py);
      this.canvas.style.cursor = hit ? "pointer" : "grab";
    });

    this.canvas.addEventListener("pointerup", (ev) => {
      if (this._dragging && !this._dragMoved) {
        const rect = this.canvas.getBoundingClientRect();
        const hit = this._hitTest(ev.clientX - rect.left, ev.clientY - rect.top);
        this.selected = hit;
        if (this.onSelectCb) this.onSelectCb(hit);
        this.render();
      }
      this._dragging = false;
      if (this.canvas.hasPointerCapture(ev.pointerId)) {
        this.canvas.releasePointerCapture(ev.pointerId);
      }
    });

    this.canvas.addEventListener("pointerleave", () => {
      this.hovered = null;
      if (this.tooltipEl) this.tooltipEl.hidden = true;
    });

    this.canvas.addEventListener("dblclick", (ev) => {
      const rect = this.canvas.getBoundingClientRect();
      this.zoomBy(1.5, ev.clientX - rect.left, ev.clientY - rect.top, true);
    });
  }

  _hitTest(px, py) {
    for (const v of this._activeTransitScreen) {
      if (Math.hypot(v.x - px, v.y - py) <= 14) {
        return { kind: "vehicle", data: v };
      }
    }
    if (!this.staticLayers) return null;

    if (this.state.layers.taxiStands) {
      for (const st of this.staticLayers.petitTaxiStands || []) {
        const [sx, sy] = this.project(st.lon, st.lat);
        if (Math.hypot(sx - px, sy - py) <= 10) return { kind: "taxiStand", data: st };
      }
    }

    if (!this.state.layers.stations) return null;

    if (this._isLineEnabled("TNR")) {
      for (const st of this.staticLayers.oncfStations || []) {
        const [sx, sy] = this.project(st.lon, st.lat);
        if (Math.hypot(sx - px, sy - py) <= 12) return { kind: "oncfStation", data: st };
      }
    }
    for (const st of this.staticLayers.tramStations || []) {
      if (!this._isLineEnabled(st.line)) continue;
      const [sx, sy] = this.project(st.lon, st.lat);
      if (Math.hypot(sx - px, sy - py) <= 11) return { kind: "tramStation", data: st };
    }
    for (const st of this.staticLayers.bikeStations || []) {
      const [sx, sy] = this.project(st.lon, st.lat);
      if (Math.hypot(sx - px, sy - py) <= 10) return { kind: "bikeStation", data: st };
    }
    for (const st of this.staticLayers.busStations || []) {
      if (!this._isLineEnabled(st.line)) continue;
      const [sx, sy] = this.project(st.lon, st.lat);
      if (Math.hypot(sx - px, sy - py) <= 8) return { kind: "busStation", data: st };
    }
    return null;
  }

  _updateTooltip(hit, px, py) {
    if (!this.tooltipEl) return;
    if (!hit) {
      this.tooltipEl.hidden = true;
      return;
    }

    let html = "";
    if (hit.kind === "vehicle") {
      const v = hit.data;
      const modeName =
        v.m === "T" ? "Tramway" : v.m === "R" ? "ONCF Rail" : v.m === "G" ? "Grand Taxi (White)" : "Bus";
      html = `<strong>${modeName} ${escapeHtml(v.line)} · #${escapeHtml(v.id)}</strong>On board: ${escapeHtml(v.pax)} / ${escapeHtml(v.cap)} pax`;
    } else if (hit.kind === "oncfStation") {
      html = `<strong>ONCF TNR · ${escapeHtml(hit.data.name)}</strong>Commuter Rail Station`;
    } else if (hit.kind === "tramStation") {
      const badge = hit.data.interchange
        ? ` (${escapeHtml(hit.data.line)} Interchange)`
        : ` (${escapeHtml(hit.data.line)})`;
      html = `<strong>Tram · ${escapeHtml(hit.data.name)}${badge}</strong>Click for live proximity telemetry`;
    } else if (hit.kind === "taxiStand") {
      html = `<strong>Petit Taxi (Red) · ${escapeHtml(hit.data.name)}</strong>Initial fleet: ${escapeHtml(hit.data.count)} red cabs`;
    } else if (hit.kind === "busStation") {
      const isGt = String(hit.data.line || "").includes("GT");
      html = `<strong>${isGt ? "Grand Taxi / Bus" : "Bus"} (${escapeHtml(hit.data.line)}) · ${escapeHtml(hit.data.name)}</strong>Click for live proximity telemetry`;
    } else if (hit.kind === "bikeStation") {
      html = `<strong>Bike Hub · ${escapeHtml(hit.data.name)}</strong>Capacity: ${escapeHtml(hit.data.capacity)} bikes`;
    }

    this.tooltipEl.innerHTML = html;
    this.tooltipEl.hidden = false;
    const left = Math.min(px + 14, this.width - 230);
    const top = Math.max(8, py - 48);
    this.tooltipEl.style.left = `${Math.max(8, left)}px`;
    this.tooltipEl.style.top = `${top}px`;
  }

  _drawOsmTiles(ctx) {
    const z = Math.max(10, Math.min(17, Math.round(Math.log2(this.worldScale / 256))));
    const n = 2 ** z;
    const tilePx = this.worldScale / n;

    const minMercX = this.centerX - this.width / (2 * this.worldScale);
    const maxMercX = this.centerX + this.width / (2 * this.worldScale);
    const minMercY = this.centerY - this.height / (2 * this.worldScale);
    const maxMercY = this.centerY + this.height / (2 * this.worldScale);

    const tx0 = Math.max(0, Math.floor(minMercX * n));
    const tx1 = Math.min(n - 1, Math.floor(maxMercX * n));
    const ty0 = Math.max(0, Math.floor(minMercY * n));
    const ty1 = Math.min(n - 1, Math.floor(maxMercY * n));

    if ((tx1 - tx0 + 1) * (ty1 - ty0 + 1) > 96) return;

    ctx.save();
    ctx.globalAlpha = this.state.theme === "dark" ? 0.28 : 0.48;
    for (let tx = tx0; tx <= tx1; tx++) {
      for (let ty = ty0; ty <= ty1; ty++) {
        const key = `${z}/${tx}/${ty}`;
        let entry = this._tileCache.get(key);
        if (entry) {
          this._tileCache.delete(key);
          this._tileCache.set(key, entry);
        } else {
          const img = new Image();
          img.crossOrigin = "anonymous";
          entry = { img, loaded: false, failed: false };
          img.onload = () => {
            entry.loaded = true;
            if (this.state.layers.osmTiles) this.render();
          };
          img.onerror = () => {
            entry.failed = true;
          };
          img.src = `https://tile.openstreetmap.org/${z}/${tx}/${ty}.png`;
          if (this._tileCache.size >= 128) {
            this._tileCache.delete(this._tileCache.keys().next().value);
          }
          this._tileCache.set(key, entry);
        }
        if (entry.loaded && !entry.failed) {
          const dx = (tx / n - this.centerX) * this.worldScale + this.width / 2;
          const dy = (ty / n - this.centerY) * this.worldScale + this.height / 2;
          ctx.drawImage(entry.img, dx, dy, tilePx + 0.5, tilePx + 0.5);
        }
      }
    }
    ctx.restore();
  }

  _updateScaleBar() {
    if (!this.scaleLineEl || !this.scaleLabelEl) return;
    const latMid = (this.bounds.minLat + this.bounds.maxLat) / 2;
    const metersPerWorldUnit = 40075016.686 * Math.cos((latMid * Math.PI) / 180);
    const metersPerPx = metersPerWorldUnit / this.worldScale;
    const niceSteps = [50, 100, 200, 500, 1000, 2000, 5000];
    let chosen = 1000;
    for (const s of niceSteps) {
      const px = s / metersPerPx;
      if (px >= 42 && px <= 130) {
        chosen = s;
        break;
      }
    }
    const barPx = Math.max(32, Math.min(130, Math.round(chosen / metersPerPx)));
    this.scaleLineEl.style.width = `${barPx}px`;
    this.scaleLabelEl.textContent = chosen >= 1000 ? `${chosen / 1000} km` : `${chosen} m`;
  }

  _getStaticCacheKey() {
    const l = this.state.layers;
    const ln = this.state.lines;
    return [
      this.width,
      this.height,
      this.dpr,
      this.centerX.toFixed(7),
      this.centerY.toFixed(7),
      Math.round(this.worldScale),
      this.state.theme,
      l.aoi ? 1 : 0,
      l.landuse ? 1 : 0,
      l.buildings ? 1 : 0,
      l.roads ? 1 : 0,
      l.heatmap ? 1 : 0,
      l.busRoute ? 1 : 0,
      l.grandTaxiRoute ? 1 : 0,
      l.tramTrack ? 1 : 0,
      l.oncfRail ? 1 : 0,
      l.taxiStands ? 1 : 0,
      l.parking ? 1 : 0,
      Object.entries(ln)
        .filter(([, v]) => v !== false)
        .map(([k]) => k)
        .join(","),
    ].join("|");
  }

  _drawStaticBasemap(ctx, dark) {
    const sl = this.staticLayers;
    if (!sl) return;
    if (this.state.layers.landuse && sl.landuse) {
      ctx.fillStyle = dark ? "rgba(74, 92, 114, 0.16)" : "rgba(180, 198, 214, 0.28)";
      for (const lu of sl.landuse) {
        for (const ring of lu.rings) {
          if (ring.length < 3) continue;
          ctx.beginPath();
          ring.forEach(([lon, lat], i) => {
            const [x, y] = this.project(lon, lat);
            if (i === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
          });
          ctx.closePath();
          ctx.fill();
        }
      }
    }

    if (this.state.layers.buildings && sl.buildings) {
      ctx.fillStyle = dark ? "rgba(255, 255, 255, 0.055)" : "rgba(18, 19, 23, 0.06)";
      for (const ring of sl.buildings) {
        if (ring.length < 3) continue;
        ctx.beginPath();
        ring.forEach(([lon, lat], i) => {
          const [x, y] = this.project(lon, lat);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.closePath();
        ctx.fill();
      }
    }

    if (this.state.layers.aoi && sl.aoi) {
      ctx.save();
      ctx.strokeStyle = dark ? "rgba(248, 249, 252, 0.34)" : "rgba(18, 19, 23, 0.28)";
      ctx.lineWidth = 1.4;
      ctx.setLineDash([6, 5]);
      for (const ring of sl.aoi) {
        ctx.beginPath();
        ring.forEach(([lon, lat], i) => {
          const [x, y] = this.project(lon, lat);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.closePath();
        ctx.stroke();
      }
      ctx.restore();
    }

    if (this.state.layers.roads && sl.roads) {
      ctx.strokeStyle = dark ? "rgba(255, 255, 255, 0.13)" : "rgba(18, 19, 23, 0.13)";
      ctx.lineWidth = 0.9;
      ctx.beginPath();
      for (const line of sl.roads) {
        line.forEach(([lon, lat], i) => {
          const [x, y] = this.project(lon, lat);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
      }
      ctx.stroke();
    }

    if (this.state.layers.heatmap) {
      this._drawHeatmap(ctx);
    }

    if (this.state.layers.busRoute || this.state.layers.grandTaxiRoute) {
      const routes = sl.busRoutes?.length
        ? sl.busRoutes
        : (sl.busRoute || []).map((coords) => ({ line: "L300", coords }));
      for (const seg of routes) {
        const isGt = String(seg.line || "").startsWith("GT");
        if (isGt && !this.state.layers.grandTaxiRoute) continue;
        if (!isGt && !this.state.layers.busRoute) continue;
        if (!this._isLineEnabled(seg.line)) continue;
        ctx.save();
        const isBw = seg.line === "BW1" || seg.line === "BW2";
        if (isGt) {
          ctx.strokeStyle = dark ? "rgba(241, 245, 249, 0.55)" : "rgba(51, 65, 85, 0.50)";
          ctx.setLineDash([5, 4]);
          ctx.lineWidth = 2.1;
        } else {
          ctx.strokeStyle =
            seg.line === "BW2"
              ? "rgba(233, 196, 106, 0.82)"
              : seg.line === "BW1"
                ? "rgba(255, 159, 28, 0.78)"
                : "rgba(245, 133, 24, 0.34)";
          ctx.lineWidth = isBw ? 2.8 : 1.9;
        }
        ctx.beginPath();
        seg.coords.forEach(([lon, lat], i) => {
          const [x, y] = this.project(lon, lat);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.stroke();
        ctx.restore();
      }
    }

    if (this.state.layers.oncfRail && sl.oncfRail?.length && this._isLineEnabled("TNR")) {
      ctx.save();
      ctx.strokeStyle = "rgba(23, 190, 207, 0.85)";
      ctx.lineWidth = 3.2;
      ctx.setLineDash([8, 4]);
      ctx.beginPath();
      for (const line of sl.oncfRail) {
        line.forEach(([lon, lat], i) => {
          const [x, y] = this.project(lon, lat);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
      }
      ctx.stroke();
      ctx.restore();
    }

    if (this.state.layers.tramTrack) {
      const net = sl.tramNetwork?.length
        ? sl.tramNetwork
        : (sl.tramTrack || []).map((coords) => ({ line: "T1", coords }));
      for (const seg of net) {
        if (!this._isLineEnabled(seg.line)) continue;
        ctx.save();
        ctx.strokeStyle = LINE_COLORS[seg.line] || "#E45756";
        ctx.globalAlpha = 0.86;
        ctx.lineWidth = 3.0;
        ctx.beginPath();
        seg.coords.forEach(([lon, lat], i) => {
          const [x, y] = this.project(lon, lat);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.stroke();
        ctx.restore();
      }
    }

    if (this.state.layers.parking && sl.carParking) {
      ctx.fillStyle = "rgba(148, 103, 189, 0.65)";
      for (const pk of sl.carParking) {
        const [px, py] = this.project(pk.lon, pk.lat);
        ctx.fillRect(px - 2.5, py - 2.5, 5, 5);
      }
    }
  }

  render() {
    const ctx = this.ctx;
    const dark = this.state.theme === "dark";
    ctx.save();
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);

    ctx.fillStyle = dark ? "#0f1116" : "#f4f6fa";
    ctx.fillRect(0, 0, this.width, this.height);

    if (this.state.layers.osmTiles) {
      this._drawOsmTiles(ctx);
    }

    const sl = this.staticLayers;
    if (sl) {
      const cacheKey = this._getStaticCacheKey();
      if (!this._staticCanvas) this._staticCanvas = document.createElement("canvas");
      if (this._staticCacheKey !== cacheKey || (this.state.layers.heatmap && this._heatDirty)) {
        this._staticCanvas.width = Math.max(1, Math.round(this.width * this.dpr));
        this._staticCanvas.height = Math.max(1, Math.round(this.height * this.dpr));
        const sctx = this._staticCanvas.getContext("2d");
        sctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
        sctx.clearRect(0, 0, this.width, this.height);
        this._drawStaticBasemap(sctx, dark);
        this._staticCacheKey = cacheKey;
      }
      ctx.drawImage(this._staticCanvas, 0, 0, this.width, this.height);
    }

    // Active Citizens + Trails
    const t = this.state.timeSec;
    const modeCountsActive = { W: 0, D: 0, P: 0, G: 0, B: 0, C: 0, T: 0, R: 0 };
    const drawTrails = this.state.layers.trails && this.state.trailSec > 0;

    for (const c of this.citizens) {
      if (!this.state.modes[c.m] || t < c.tMin || t > c.tMax) continue;
      const pos = sampleTrackAtTime(c.pts, t);
      if (!pos) continue;
      modeCountsActive[c.m] = (modeCountsActive[c.m] || 0) + 1;

      const color = MODE_META[c.m]?.color || "#4C78A8";
      if (drawTrails) {
        const trail = sampleTrailWindow(c.pts, t, this.state.trailSec);
        if (trail.length >= 2) {
          ctx.strokeStyle = color;
          ctx.globalAlpha = dark ? 0.5 : 0.44;
          ctx.lineWidth = c.m === "W" ? 1.3 : 1.9;
          ctx.beginPath();
          trail.forEach((pt, idx) => {
            const [tx, ty] = this.project(pt.lon, pt.lat);
            if (idx === 0) ctx.moveTo(tx, ty);
            else ctx.lineTo(tx, ty);
          });
          ctx.stroke();
          ctx.globalAlpha = 1;
        }
      }

      const [cx, cy] = this.project(pos.lon, pos.lat);
      if (c.m === "P") {
        // Iconic Casablanca Red Petit Taxi marker
        ctx.fillStyle = "#DC2626";
        ctx.strokeStyle = dark ? "#ffffff" : "#18191d";
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.arc(cx, cy, 4.1, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      } else {
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(cx, cy, c.m === "W" ? 2.5 : 3.3, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Petit Taxi (Red) Stands
    if (sl && this.state.layers.taxiStands) {
      for (const st of sl.petitTaxiStands || []) {
        const [sx, sy] = this.project(st.lon, st.lat);
        const isSel = this.selected?.kind === "taxiStand" && this.selected.data.id === st.id;
        ctx.fillStyle = "#DC2626";
        ctx.strokeStyle = dark ? "#ffffff" : "#121317";
        ctx.lineWidth = isSel ? 2.4 : 1.3;
        ctx.beginPath();
        ctx.moveTo(sx, sy - (isSel ? 6 : 4.5));
        ctx.lineTo(sx + (isSel ? 5.5 : 4.2), sy + (isSel ? 4.5 : 3.5));
        ctx.lineTo(sx - (isSel ? 5.5 : 4.2), sy + (isSel ? 4.5 : 3.5));
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      }
    }

    // Stations & Hubs
    if (sl && this.state.layers.stations) {
      for (const st of sl.busStations || []) {
        if (!this._isLineEnabled(st.line)) continue;
        const [sx, sy] = this.project(st.lon, st.lat);
        const isSel = this.selected?.kind === "busStation" && this.selected.data.id === st.id;
        ctx.fillStyle = dark ? "#18191d" : "#ffffff";
        ctx.strokeStyle = "#F58518";
        ctx.lineWidth = isSel ? 2.8 : 1.5;
        ctx.beginPath();
        ctx.arc(sx, sy, isSel ? 5 : 3.2, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }

      for (const st of sl.bikeStations || []) {
        const [sx, sy] = this.project(st.lon, st.lat);
        const isSel = this.selected?.kind === "bikeStation" && this.selected.data.id === st.id;
        const r = isSel ? 6.5 : 4.8;
        ctx.fillStyle = "#54A24B";
        ctx.strokeStyle = dark ? "#18191d" : "#ffffff";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(sx, sy - r);
        ctx.lineTo(sx + r, sy);
        ctx.lineTo(sx, sy + r);
        ctx.lineTo(sx - r, sy);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      }

      ctx.font = '600 10.5px "Segoe UI", system-ui, sans-serif';
      for (const st of sl.tramStations || []) {
        if (!this._isLineEnabled(st.line)) continue;
        const [sx, sy] = this.project(st.lon, st.lat);
        const isSel = this.selected?.kind === "tramStation" && this.selected.data.id === st.id;
        ctx.fillStyle = st.interchange ? "#ffffff" : "#E45756";
        ctx.strokeStyle = st.interchange ? "#E45756" : dark ? "#18191d" : "#ffffff";
        ctx.lineWidth = st.interchange ? 3 : isSel ? 2.8 : 1.8;
        ctx.beginPath();
        ctx.arc(sx, sy, st.interchange ? 6.5 : isSel ? 6 : 4.2, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();

        if (st.interchange || isSel || this.worldScale > 220000) {
          ctx.strokeStyle = dark ? "rgba(15, 17, 22, 0.85)" : "rgba(255, 255, 255, 0.9)";
          ctx.lineWidth = 3;
          ctx.lineJoin = "round";
          ctx.strokeText(st.name, sx + 8, sy + 4);
          ctx.fillStyle = dark ? "rgba(248, 249, 252, 0.94)" : "rgba(18, 19, 23, 0.92)";
          ctx.fillText(st.name, sx + 8, sy + 4);
        }
      }

      if (this._isLineEnabled("TNR")) {
        ctx.font = '700 10.5px "Segoe UI", system-ui, sans-serif';
        for (const st of sl.oncfStations || []) {
          const [sx, sy] = this.project(st.lon, st.lat);
          const isSel = this.selected?.kind === "oncfStation" && this.selected.data.id === st.id;
          ctx.fillStyle = "#17BECF";
          ctx.strokeStyle = dark ? "#18191d" : "#ffffff";
          ctx.lineWidth = isSel ? 2.8 : 2;
          ctx.fillRect(sx - 5, sy - 5, 10, 10);
          ctx.strokeRect(sx - 5, sy - 5, 10, 10);

          ctx.strokeStyle = dark ? "rgba(15, 17, 22, 0.85)" : "rgba(255, 255, 255, 0.92)";
          ctx.lineWidth = 3;
          ctx.strokeText(st.name, sx + 9, sy + 4);
          ctx.fillStyle = dark ? "#7CE8F4" : "#0A5D68";
          ctx.fillText(st.name, sx + 9, sy + 4);
        }
      }
    }

    // Active Transit Vehicles
    this._activeTransitScreen = [];
    let activeTransitCount = 0;

    for (const tr of this.transit) {
      if (!this.state.modes[tr.m] || !this._isLineEnabled(tr.line) || t < tr.tMin || t > tr.tMax) {
        continue;
      }
      const pos = sampleTrackAtTime(tr.pts, t);
      if (!pos) continue;
      activeTransitCount++;

      const color = LINE_COLORS[tr.line] || MODE_META[tr.m]?.color || "#F58518";
      if (drawTrails) {
        const trail = sampleTrailWindow(tr.pts, t, this.state.trailSec);
        if (trail.length >= 2) {
          ctx.strokeStyle = color;
          ctx.globalAlpha = 0.7;
          ctx.lineWidth = tr.m === "T" || tr.m === "R" ? 3.2 : 2.5;
          ctx.beginPath();
          trail.forEach((pt, idx) => {
            const [tx, ty] = this.project(pt.lon, pt.lat);
            if (idx === 0) ctx.moveTo(tx, ty);
            else ctx.lineTo(tx, ty);
          });
          ctx.stroke();
          ctx.globalAlpha = 1;
        }
      }

      const [vx, vy] = this.project(pos.lon, pos.lat);
      const isSel =
        this.selected?.kind === "vehicle" &&
        this.selected.data.id === tr.id &&
        this.selected.data.m === tr.m;

      const radius = tr.m === "R" ? 9.5 : tr.m === "T" ? 8.5 : tr.m === "G" ? 6.8 : 7.5;
      if (isSel) {
        ctx.strokeStyle = dark ? "#ffffff" : "#121317";
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.arc(vx, vy, radius + 4, 0, Math.PI * 2);
        ctx.stroke();
      }

      // Iconic Casablanca White Grand Taxi pill vs color-coded Transit vehicle
      ctx.fillStyle = tr.m === "G" ? "#FFFFFF" : color;
      ctx.strokeStyle = tr.m === "G" ? "#1E293B" : dark ? "#121317" : "#ffffff";
      ctx.lineWidth = tr.m === "G" ? 2.2 : 2;
      ctx.beginPath();
      ctx.arc(vx, vy, radius, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = tr.m === "B" || tr.m === "R" || tr.m === "G" ? "#121317" : "#ffffff";
      ctx.font = '700 9.5px ui-monospace, Consolas, monospace';
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      const badgeLabel = pos.pax > 0 ? String(pos.pax) : tr.m;
      ctx.fillText(badgeLabel, vx, vy + 0.5);
      ctx.textAlign = "start";
      ctx.textBaseline = "alphabetic";

      this._activeTransitScreen.push({
        x: vx,
        y: vy,
        id: tr.id,
        m: tr.m,
        line: tr.line,
        cap: tr.cap,
        pax: pos.pax,
        lon: pos.lon,
        lat: pos.lat,
      });
    }

    ctx.restore();
    this._updateScaleBar();

    if (this.onCountsCb) {
      const totalCitizens = Object.values(modeCountsActive).reduce((a, b) => a + b, 0);
      this.onCountsCb({
        activeCitizens: totalCitizens,
        activeTransit: activeTransitCount,
        byMode: modeCountsActive,
      });
    }
  }
}
