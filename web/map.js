import {
  decodeCitizenTrack,
  decodeTransitTrack,
  escapeHtml,
  sampleTrackAtTime,
  sampleTrailWindow,
} from "./decoder.js";

export const MODE_META = {
  W: { key: "Walking", label: "Walking", color: "#4C78A8" },
  B: { key: "Bus", label: "Bus (L300)", color: "#F58518" },
  C: { key: "CyclingRentalBike", label: "Shared Bike", color: "#54A24B" },
  T: { key: "Train", label: "Tram (T1)", color: "#E45756" },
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

    this.bounds = { minLon: -7.69, maxLon: -7.61, minLat: 33.48, maxLat: 33.55 };
    this.centerX = 0.4787;
    this.centerY = 0.4023;
    this.worldScale = 1; // pixels per normalized Mercator unit

    this.staticLayers = null;
    this.citizens = [];
    this.transit = [];

    this.state = {
      timeSec: 4200,
      modes: { W: true, B: true, C: true, T: true },
      layers: {
        aoi: true,
        landuse: true,
        buildings: true,
        roads: true,
        busRoute: true,
        tramTrack: true,
        stations: true,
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

    this._tileCache = new Map();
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

  setStaticLayers(staticLayers, bounds) {
    this.staticLayers = staticLayers;
    if (bounds) this.bounds = bounds;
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

    if (this.selected && this.selected.kind === "vehicle") {
      this.selected = null;
      if (this.onSelectCb) this.onSelectCb(null);
    }
    this.render();
  }

  setState(patch) {
    this.state = {
      ...this.state,
      ...patch,
      modes: patch.modes ? { ...this.state.modes, ...patch.modes } : this.state.modes,
      layers: patch.layers ? { ...this.state.layers, ...patch.layers } : this.state.layers,
    };
    if (this.osmAttrEl) {
      this.osmAttrEl.hidden = !this.state.layers.osmTiles;
    }
    this.render();
  }

  resetView() {
    const x1 = lonToMercX(this.bounds.minLon);
    const x2 = lonToMercX(this.bounds.maxLon);
    const y1 = latToMercY(this.bounds.maxLat);
    const y2 = latToMercY(this.bounds.minLat);

    this.centerX = (x1 + x2) / 2;
    this.centerY = (y1 + y2) / 2;
    const spanX = Math.max(x2 - x1, 1e-6);
    const spanY = Math.max(y2 - y1, 1e-6);
    const pad = 0.86;
    this.worldScale = Math.min((this.width * pad) / spanX, (this.height * pad) / spanY);
    this.render();
  }

  zoomBy(factor, pivotX = this.width / 2, pivotY = this.height / 2) {
    const worldBeforeX = this.centerX + (pivotX - this.width / 2) / this.worldScale;
    const worldBeforeY = this.centerY + (pivotY - this.height / 2) / this.worldScale;
    const nextScale = Math.max(20000, Math.min(this.worldScale * factor, 35_000_000));
    this.worldScale = nextScale;
    this.centerX = worldBeforeX - (pivotX - this.width / 2) / this.worldScale;
    this.centerY = worldBeforeY - (pivotY - this.height / 2) / this.worldScale;
    this.render();
  }

  project(lon, lat) {
    const x = (lonToMercX(lon) - this.centerX) * this.worldScale + this.width / 2;
    const y = (latToMercY(lat) - this.centerY) * this.worldScale + this.height / 2;
    return [x, y];
  }

  getNearbySummary(lon, lat, timeSec = this.state.timeSec) {
    const nearbyVehicles = [];
    for (const tr of this.transit) {
      if (timeSec < tr.tMin || timeSec > tr.tMax) continue;
      const pos = sampleTrackAtTime(tr.pts, timeSec);
      if (!pos) continue;
      const dist = haversineMeters(lon, lat, pos.lon, pos.lat);
      if (dist <= 60) {
        nearbyVehicles.push({
          id: tr.id,
          line: tr.line,
          mode: tr.m === "T" ? "Tram (T1)" : "Bus (L300)",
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
      if (haversineMeters(lon, lat, pos.lon, pos.lat) <= 100) {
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
        this.resetView();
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
        this.zoomBy(factor, ev.clientX - rect.left, ev.clientY - rect.top);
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
      this.zoomBy(1.5, ev.clientX - rect.left, ev.clientY - rect.top);
    });
  }

  _hitTest(px, py) {
    // Priority 1: Live transit vehicles
    for (const v of this._activeTransitScreen) {
      const d = Math.hypot(v.x - px, v.y - py);
      if (d <= 14) {
        return { kind: "vehicle", data: v };
      }
    }
    if (!this.staticLayers || !this.state.layers.stations) return null;

    // Priority 2: Tram T1 stations
    for (const st of this.staticLayers.tramStations || []) {
      const [sx, sy] = this.project(st.lon, st.lat);
      if (Math.hypot(sx - px, sy - py) <= 11) {
        return { kind: "tramStation", data: st };
      }
    }
    // Priority 3: Bike hubs
    for (const st of this.staticLayers.bikeStations || []) {
      const [sx, sy] = this.project(st.lon, st.lat);
      if (Math.hypot(sx - px, sy - py) <= 10) {
        return { kind: "bikeStation", data: st };
      }
    }
    // Priority 4: Bus stops
    for (const st of this.staticLayers.busStations || []) {
      const [sx, sy] = this.project(st.lon, st.lat);
      if (Math.hypot(sx - px, sy - py) <= 9) {
        return { kind: "busStation", data: st };
      }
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
      const modeName = v.m === "T" ? "Tramway" : "Bus";
      html = `<strong>${modeName} ${escapeHtml(v.line)} · #${escapeHtml(v.id)}</strong>On board: ${escapeHtml(v.pax)} / ${escapeHtml(v.cap)} pax`;
    } else if (hit.kind === "tramStation") {
      html = `<strong>Tram T1 · ${escapeHtml(hit.data.name)}</strong>Click for live proximity telemetry`;
    } else if (hit.kind === "busStation") {
      html = `<strong>Bus L300 · ${escapeHtml(hit.data.name)}</strong>Click for live proximity telemetry`;
    } else if (hit.kind === "bikeStation") {
      html = `<strong>Bike Hub · ${escapeHtml(hit.data.name)}</strong>Capacity: ${escapeHtml(hit.data.capacity)} bikes`;
    }

    this.tooltipEl.innerHTML = html;
    this.tooltipEl.hidden = false;
    const left = Math.min(px + 14, this.width - 220);
    const top = Math.max(8, py - 46);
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

    // Prevent cache thrashing / refetch storms if zoomed far out
    if ((tx1 - tx0 + 1) * (ty1 - ty0 + 1) > 96) return;

    ctx.save();
    ctx.globalAlpha = this.state.theme === "dark" ? 0.28 : 0.48;
    for (let tx = tx0; tx <= tx1; tx++) {
      for (let ty = ty0; ty <= ty1; ty++) {
        const key = `${z}/${tx}/${ty}`;
        let entry = this._tileCache.get(key);
        if (entry) {
          // LRU refresh: move hit to most-recently-used position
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
    let chosen = 500;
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

  render() {
    const ctx = this.ctx;
    const dark = this.state.theme === "dark";
    ctx.save();
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);

    // Background
    ctx.fillStyle = dark ? "#0f1116" : "#f4f6fa";
    ctx.fillRect(0, 0, this.width, this.height);

    if (this.state.layers.osmTiles) {
      this._drawOsmTiles(ctx);
    }

    const sl = this.staticLayers;
    if (sl) {
      // Landuse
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

      // Buildings
      if (this.state.layers.buildings && sl.buildings) {
        ctx.fillStyle = dark ? "rgba(255, 255, 255, 0.06)" : "rgba(18, 19, 23, 0.065)";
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

      // AOI Boundary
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

      // Roads
      if (this.state.layers.roads && sl.roads) {
        ctx.strokeStyle = dark ? "rgba(255, 255, 255, 0.14)" : "rgba(18, 19, 23, 0.14)";
        ctx.lineWidth = 1;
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

      // Bus L300 Route
      if (this.state.layers.busRoute && sl.busRoute) {
        ctx.save();
        ctx.strokeStyle = "rgba(245, 133, 24, 0.42)";
        ctx.lineWidth = 2.4;
        ctx.beginPath();
        for (const line of sl.busRoute) {
          line.forEach(([lon, lat], i) => {
            const [x, y] = this.project(lon, lat);
            if (i === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
          });
        }
        ctx.stroke();
        ctx.restore();
      }

      // Tram T1 Track
      if (this.state.layers.tramTrack && sl.tramTrack) {
        ctx.save();
        ctx.strokeStyle = "rgba(228, 87, 86, 0.78)";
        ctx.lineWidth = 3;
        ctx.beginPath();
        for (const line of sl.tramTrack) {
          line.forEach(([lon, lat], i) => {
            const [x, y] = this.project(lon, lat);
            if (i === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
          });
        }
        ctx.stroke();
        ctx.restore();
      }
    }

    // Active Citizens + Trails
    const t = this.state.timeSec;
    const modeCountsActive = { W: 0, B: 0, C: 0, T: 0 };
    const drawTrails = this.state.layers.trails && this.state.trailSec > 0;

    for (const c of this.citizens) {
      if (!this.state.modes[c.m] || t < c.tMin || t > c.tMax) continue;
      const pos = sampleTrackAtTime(c.pts, t);
      if (!pos) continue;
      modeCountsActive[c.m]++;

      const color = MODE_META[c.m]?.color || "#4C78A8";
      if (drawTrails) {
        const trail = sampleTrailWindow(c.pts, t, this.state.trailSec);
        if (trail.length >= 2) {
          ctx.strokeStyle = color;
          ctx.globalAlpha = dark ? 0.55 : 0.48;
          ctx.lineWidth = c.m === "W" ? 1.5 : 2.1;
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
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(cx, cy, c.m === "W" ? 2.8 : 3.6, 0, Math.PI * 2);
      ctx.fill();
    }

    // Stations & Bike Hubs
    if (sl && this.state.layers.stations) {
      // Bus stops
      for (const st of sl.busStations || []) {
        const [sx, sy] = this.project(st.lon, st.lat);
        const isSel = this.selected?.kind === "busStation" && this.selected.data.id === st.id;
        ctx.fillStyle = dark ? "#18191d" : "#ffffff";
        ctx.strokeStyle = "#F58518";
        ctx.lineWidth = isSel ? 3 : 1.8;
        ctx.beginPath();
        ctx.arc(sx, sy, isSel ? 5.5 : 3.8, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }

      // Bike rental hubs (diamond)
      for (const st of sl.bikeStations || []) {
        const [sx, sy] = this.project(st.lon, st.lat);
        const isSel = this.selected?.kind === "bikeStation" && this.selected.data.id === st.id;
        const r = isSel ? 7 : 5.2;
        ctx.fillStyle = "#54A24B";
        ctx.strokeStyle = dark ? "#18191d" : "#ffffff";
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(sx, sy - r);
        ctx.lineTo(sx + r, sy);
        ctx.lineTo(sx, sy + r);
        ctx.lineTo(sx - r, sy);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      }

      // Tram T1 stations + labels
      ctx.font = '600 11px "Segoe UI", system-ui, sans-serif';
      for (const st of sl.tramStations || []) {
        const [sx, sy] = this.project(st.lon, st.lat);
        const isSel = this.selected?.kind === "tramStation" && this.selected.data.id === st.id;
        ctx.fillStyle = "#E45756";
        ctx.strokeStyle = dark ? "#18191d" : "#ffffff";
        ctx.lineWidth = isSel ? 2.8 : 2;
        ctx.beginPath();
        ctx.arc(sx, sy, isSel ? 6.5 : 5, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();

        // Crisp readable label with subtle halo for contrast over roads/trails/tiles
        ctx.strokeStyle = dark ? "rgba(15, 17, 22, 0.85)" : "rgba(255, 255, 255, 0.9)";
        ctx.lineWidth = 3;
        ctx.lineJoin = "round";
        ctx.strokeText(st.name, sx + 8, sy + 4);
        ctx.fillStyle = dark ? "rgba(248, 249, 252, 0.94)" : "rgba(18, 19, 23, 0.92)";
        ctx.fillText(st.name, sx + 8, sy + 4);
      }
    }

    // Active Transit Vehicles (Bus L300 & Tram T1)
    this._activeTransitScreen = [];
    let activeTransitCount = 0;

    for (const tr of this.transit) {
      if (!this.state.modes[tr.m] || t < tr.tMin || t > tr.tMax) continue;
      const pos = sampleTrackAtTime(tr.pts, t);
      if (!pos) continue;
      activeTransitCount++;

      const color = MODE_META[tr.m].color;
      if (drawTrails) {
        const trail = sampleTrailWindow(tr.pts, t, this.state.trailSec);
        if (trail.length >= 2) {
          ctx.strokeStyle = color;
          ctx.globalAlpha = 0.72;
          ctx.lineWidth = tr.m === "T" ? 3.5 : 2.8;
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

      const radius = tr.m === "T" ? 9 : 8;
      if (isSel) {
        ctx.strokeStyle = dark ? "#ffffff" : "#121317";
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.arc(vx, vy, radius + 4, 0, Math.PI * 2);
        ctx.stroke();
      }

      ctx.fillStyle = color;
      ctx.strokeStyle = dark ? "#121317" : "#ffffff";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(vx, vy, radius, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      // High-contrast label inside badge (dark ink on Bus orange #F58518, white on deeper Tram red)
      ctx.fillStyle = tr.m === "B" ? "#121317" : "#ffffff";
      ctx.font = '700 10.5px ui-monospace, Consolas, monospace';
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      const badgeLabel = pos.pax > 0 ? String(pos.pax) : tr.m;
      if (tr.m === "T") {
        ctx.strokeStyle = "rgba(18, 19, 23, 0.55)";
        ctx.lineWidth = 2;
        ctx.strokeText(badgeLabel, vx, vy + 0.5);
      }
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
      const totalCitizens =
        modeCountsActive.W + modeCountsActive.B + modeCountsActive.C + modeCountsActive.T;
      this.onCountsCb({
        activeCitizens: totalCitizens,
        activeTransit: activeTransitCount,
        byMode: modeCountsActive,
      });
    }
  }
}
