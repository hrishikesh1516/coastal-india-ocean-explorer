/**
 * East Coast Interactive Earth, 38 Stations & Rivers Explorer
 * 100% free, zero-API-key Satellite HD (Esri World Imagery), Topo Relief,
 * OSM Street, and Dark Basemap explorer with 38 East Coast stations & 16 major rivers.
 */
(function (globalScope) {
  "use strict";

  let lMap = null;
  let baseLayers = {};
  let labelsLayer = null;
  let stationsLayerGroup = null;
  let riversLayerGroup = null;
  let mouthsLayerGroup = null;
  let leafletInitialized = false;

  const stationMarkersById = new Map();
  const riverLayersById = new Map();
  const mouthMarkersById = new Map();

  let activeBasemap = "satellite"; // "satellite" | "topo" | "osm" | "dark"
  let activeSubView = "stations"; // "stations" | "rivers"
  let selectedStationId = 1;
  let selectedRiverId = null; // null by default so all 16 rivers render uniformly until user clicks one

  const layersVisible = {
    stations: true,
    rivers: true,
    mouths: true,
    labels: true,
  };

  function getOceanData() {
    return globalScope.OCEAN_DATA || { stations: [], station_years: [] };
  }

  function getRiversData() {
    const raw = globalScope.EAST_COAST_RIVERS;
    return raw && Array.isArray(raw.rivers) ? raw.rivers : [];
  }

  function haversineKm(lat1, lon1, lat2, lon2) {
    const R = 6371.0;
    const p1 = (lat1 * Math.PI) / 180;
    const p2 = (lat2 * Math.PI) / 180;
    const dp = ((lat2 - lat1) * Math.PI) / 180;
    const dl = ((lon2 - lon1) * Math.PI) / 180;
    const a = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function phColor(meanPh) {
    const t = Math.max(0, Math.min(1, (meanPh - 8.015) / (8.125 - 8.015)));
    const r = Math.round(249 * (1 - t) + 20 * t);
    const g = Math.round(115 * (1 - t) + 184 * t);
    const b = Math.round(22 * (1 - t) + 166 * t);
    return `rgb(${r},${g},${b})`;
  }

  function getNearestRiverForStation(station) {
    const rivers = getRiversData();
    if (!station || !rivers.length) return null;
    let best = null;
    let bestD = Infinity;
    for (const rv of rivers) {
      const d = haversineKm(station.lat, station.lon, rv.mouth[0], rv.mouth[1]);
      if (d < bestD) {
        bestD = d;
        best = rv;
      }
    }
    return best ? { river: best, dist_km: bestD } : null;
  }

  function updateGoogleEarthLink(lat, lng, rangeMeters) {
    const el = document.getElementById("openGoogleEarthBtn");
    if (!el) return;
    const dist = Math.round(rangeMeters || 45000);
    el.href = `https://earth.google.com/web/@${lat.toFixed(5)},${lng.toFixed(5)},15a,${dist}d,35y,0h,45t,0r`;
  }

  function updateCursorReadout(lat, lng, zoom) {
    const el = document.getElementById("earthCursorReadout");
    if (!el) return;
    const tier =
      zoom >= 15
        ? "Beach / Surf Detail"
        : zoom >= 12
        ? "Estuary / Delta"
        : zoom >= 9
        ? "Shelf Sector"
        : "Regional Coast";
    el.textContent = `${lat.toFixed(4)}° N, ${lng.toFixed(4)}° E · Z${zoom} (${tier})`;
  }

  // ---------------------------------------------------------------------------
  // Leaflet Free Satellite HD, Topo, OSM & Dark Explorer (Zero API Key)
  // ---------------------------------------------------------------------------
  function initLeafletMap() {
    if (leafletInitialized || typeof globalScope.L === "undefined") return;
    const container = document.getElementById("stationLeafletMap");
    if (!container) return;

    const L = globalScope.L;
    lMap = L.map(container, {
      center: [14.8, 82.6],
      zoom: 6,
      minZoom: 4,
      maxZoom: 19,
      zoomControl: false,
      preferCanvas: false,
    });

    L.control.zoom({ position: "bottomright" }).addTo(lMap);

    baseLayers = {
      satellite: L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        {
          maxZoom: 19,
          attribution: "Imagery © Esri, Maxar, Earthstar Geographics",
        }
      ),
      topo: L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
        {
          maxZoom: 19,
          attribution: "Topo © Esri, USGS, NOAA",
        }
      ),
      osm: L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "© OpenStreetMap contributors",
      }),
      dark: L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        {
          maxZoom: 16,
          attribution: "Basemap © Esri, HERE, Garmin, OpenStreetMap",
        }
      ),
    };

    labelsLayer = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
      {
        maxZoom: 19,
        pane: "overlayPane",
      }
    );

    baseLayers.satellite.addTo(lMap);
    if (layersVisible.labels) {
      labelsLayer.addTo(lMap);
    }

    riversLayerGroup = L.layerGroup().addTo(lMap);
    mouthsLayerGroup = L.layerGroup().addTo(lMap);
    stationsLayerGroup = L.layerGroup().addTo(lMap);

    renderLeafletVectors();

    lMap.on("mousemove", (ev) => {
      updateCursorReadout(ev.latlng.lat, ev.latlng.lng, lMap.getZoom());
    });
    lMap.on("moveend zoomend", () => {
      const c = lMap.getCenter();
      const z = lMap.getZoom();
      const approxRange = Math.max(1200, Math.round((40000000 / Math.pow(2, z)) * 0.45));
      updateCursorReadout(c.lat, c.lng, z);
      updateGoogleEarthLink(c.lat, c.lng, approxRange);
    });

    leafletInitialized = true;
    const c = lMap.getCenter();
    updateCursorReadout(c.lat, c.lng, lMap.getZoom());
    updateGoogleEarthLink(c.lat, c.lng, 1800000);
  }

  function renderLeafletVectors() {
    if (!lMap || typeof globalScope.L === "undefined") return;
    const L = globalScope.L;
    const D = getOceanData();
    const rivers = getRiversData();

    riversLayerGroup.clearLayers();
    mouthsLayerGroup.clearLayers();
    stationsLayerGroup.clearLayers();
    riverLayersById.clear();
    mouthMarkersById.clear();
    stationMarkersById.clear();

    // 1. Draw East Coast river channels (all rivers cyan; active selected river highlighted)
    rivers.forEach((rv) => {
      const isSelected = Boolean(selectedRiverId && rv.id === selectedRiverId);
      const group = L.layerGroup();
      rv.segments.forEach((seg) => {
        L.polyline(seg, {
          color: "#09111f",
          weight: isSelected ? 6 : 4,
          opacity: 0.72,
          lineCap: "round",
          lineJoin: "round",
        }).addTo(group);

        const mainLine = L.polyline(seg, {
          color: isSelected ? "#facc15" : "#38bdf8",
          weight: isSelected ? 3.5 : 2.3,
          opacity: isSelected ? 0.98 : 0.88,
          lineCap: "round",
          lineJoin: "round",
        }).addTo(group);

        mainLine.on("click", () => selectRiver(rv.id, true));
        mainLine.bindTooltip(
          `<strong>${rv.name}</strong><br/><span style="opacity:.8">${rv.estuary}</span>`,
          { sticky: true, className: "earth-leaflet-tip" }
        );
      });
      group.addTo(riversLayerGroup);
      riverLayersById.set(rv.id, group);

      // River mouth / delta diamond SVG pin
      const mouthIcon = L.divIcon({
        className: "river-mouth-pin",
        iconSize: [20, 20],
        iconAnchor: [10, 10],
        html: `<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true">
          <polygon points="12,2 22,12 12,22 2,12" fill="${isSelected ? "#facc15" : "#0ea5e9"}" stroke="#09111f" stroke-width="2.2"/>
          <circle cx="12" cy="12" r="3" fill="#ffffff"/>
        </svg>`,
      });
      const mMarker = L.marker(rv.mouth, {
        icon: mouthIcon,
        zIndexOffset: isSelected ? 600 : 250,
      });
      mMarker.bindTooltip(
        `<strong>${rv.name} Mouth</strong><br/>${rv.estuary}<br/>Nearest: ${rv.nearest_stations[0].name} (${rv.nearest_stations[0].dist_km} km)`,
        { direction: "top", offset: [0, -8], className: "earth-leaflet-tip" }
      );
      mMarker.on("click", () => selectRiver(rv.id, true));
      mMarker.addTo(mouthsLayerGroup);
      mouthMarkersById.set(rv.id, mMarker);
    });

    // 2. Draw 38 pH Stations
    D.stations.forEach((st) => {
      const isSelected = st.id === selectedStationId;
      const color = phColor(st.mean_ph);
      const sz = isSelected ? 18 : 12;
      const stIcon = L.divIcon({
        className: "station-map-pin",
        iconSize: [sz, sz],
        iconAnchor: [sz / 2, sz / 2],
        html: `<div style="width:${sz}px;height:${sz}px;border-radius:50%;background:${color};border:${isSelected ? "2.5px solid #ffffff" : "1.5px solid #0b1322"};box-shadow:0 1px 4px rgba(0,0,0,0.6);display:flex;align-items:center;justify-content:center;"><span style="width:4px;height:4px;border-radius:50%;background:${isSelected ? "#0b1322" : "rgba(255,255,255,0.85)"};"></span></div>`,
      });
      const marker = L.marker([st.lat, st.lon], {
        icon: stIcon,
        zIndexOffset: isSelected ? 800 : 400,
      });
      marker.bindTooltip(
        `<strong>#${st.id} ${st.name}</strong><br/>Mean pH: <b>${st.mean_ph.toFixed(4)}</b> (${st.min_ph.toFixed(3)}–${st.max_ph.toFixed(3)})<br/><span style="opacity:.8">${st.lat.toFixed(3)}°N, ${st.lon.toFixed(3)}°E</span>`,
        { direction: "top", offset: [0, -6], className: "earth-leaflet-tip" }
      );
      marker.on("click", () => selectStation(st.id, true));
      marker.addTo(stationsLayerGroup);
      stationMarkersById.set(st.id, marker);
    });

    syncLayerVisibility();
  }

  function syncLayerVisibility() {
    if (!lMap) return;
    if (layersVisible.stations) {
      if (!lMap.hasLayer(stationsLayerGroup)) lMap.addLayer(stationsLayerGroup);
    } else if (lMap.hasLayer(stationsLayerGroup)) {
      lMap.removeLayer(stationsLayerGroup);
    }

    if (layersVisible.rivers) {
      if (!lMap.hasLayer(riversLayerGroup)) lMap.addLayer(riversLayerGroup);
    } else if (lMap.hasLayer(riversLayerGroup)) {
      lMap.removeLayer(riversLayerGroup);
    }

    if (layersVisible.mouths) {
      if (!lMap.hasLayer(mouthsLayerGroup)) lMap.addLayer(mouthsLayerGroup);
    } else if (lMap.hasLayer(mouthsLayerGroup)) {
      lMap.removeLayer(mouthsLayerGroup);
    }

    if (layersVisible.labels && (activeBasemap === "satellite" || activeBasemap === "dark")) {
      if (!lMap.hasLayer(labelsLayer)) lMap.addLayer(labelsLayer);
    } else if (labelsLayer && lMap.hasLayer(labelsLayer)) {
      lMap.removeLayer(labelsLayer);
    }
  }

  function switchBasemap(mode) {
    activeBasemap = baseLayers[mode] ? mode : "satellite";
    document.querySelectorAll("[data-earth-basemap]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-earth-basemap") === activeBasemap);
    });

    if (!leafletInitialized) initLeafletMap();
    if (lMap) {
      Object.values(baseLayers).forEach((ly) => {
        if (lMap.hasLayer(ly)) lMap.removeLayer(ly);
      });
      if (baseLayers[activeBasemap]) baseLayers[activeBasemap].addTo(lMap);
      syncLayerVisibility();
      setTimeout(() => lMap.invalidateSize(), 60);
    }
  }

  // ---------------------------------------------------------------------------
  // Station & River Selection + Fly-To Camera
  // ---------------------------------------------------------------------------
  function flyMapTo(lat, lng, zoom) {
    updateGoogleEarthLink(lat, lng, zoom >= 14 ? 4000 : 18000);
    updateCursorReadout(lat, lng, zoom);
    if (lMap) {
      lMap.flyTo([lat, lng], zoom, { duration: 0.75 });
    }
  }

  function selectStation(id, shouldFly) {
    const D = getOceanData();
    const st = D.stations.find((x) => x.id === Number(id)) || D.stations[0];
    if (!st) return;
    selectedStationId = st.id;

    const sel = document.getElementById("stationSelect");
    if (sel && Number(sel.value) !== st.id) sel.value = String(st.id);

    document.querySelectorAll("#stationTableBody tr[data-station-id]").forEach((tr) => {
      tr.classList.toggle("is-selected", Number(tr.getAttribute("data-station-id")) === st.id);
    });

    const nearEl = document.getElementById("stationNearbyRiver");
    const nearInfo = getNearestRiverForStation(st);
    if (nearEl && nearInfo) {
      nearEl.innerHTML = `Nearest Major River Outfall: <strong>${nearInfo.river.name}</strong> (${nearInfo.dist_km.toFixed(1)} km from ${nearInfo.river.estuary})`;
    }

    drawStationProfileCanvas();
    drawStationLine();
    renderLeafletVectors();
    if (shouldFly) {
      flyMapTo(st.lat, st.lon, 13);
    } else {
      updateGoogleEarthLink(st.lat, st.lon, 25000);
    }
  }

  function selectRiver(riverId, shouldFly) {
    const rivers = getRiversData();
    const rv = rivers.find((r) => r.id === riverId) || rivers[0];
    if (!rv) return;
    selectedRiverId = rv.id;

    const rSel = document.getElementById("riverSelect");
    if (rSel && rSel.value !== rv.id) rSel.value = rv.id;

    document.querySelectorAll("#riverTableBody tr[data-river-id]").forEach((tr) => {
      tr.classList.toggle("is-selected", tr.getAttribute("data-river-id") === rv.id);
    });

    renderRiverDetailCard(rv);
    drawStationProfileCanvas();
    renderLeafletVectors();

    if (shouldFly) {
      switchSubView("rivers");
      flyMapTo(rv.mouth[0], rv.mouth[1], 12);
    }
  }

  function renderRiverDetailCard(rv) {
    const card = document.getElementById("riverDetailCard");
    if (!card || !rv) return;
    const chipsHtml = rv.nearest_stations
      .map(
        (ns) =>
          `<button type="button" class="lookup-chip" data-jump-station="${ns.id}" title="Inspect ${ns.name} beach & pH">${ns.name} (${ns.dist_km} km · pH ${ns.mean_ph.toFixed(3)})</button>`
      )
      .join("");

    card.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px; margin-bottom:6px;">
        <div>
          <div style="font-size:0.92rem; font-weight:700; color:var(--text);">${rv.name}</div>
          <div style="font-size:0.72rem; color:var(--text-muted);">${rv.states} · ${rv.estuary}</div>
        </div>
        <span class="mono-num" style="font-size:0.72rem; color:var(--west); white-space:nowrap;">${rv.mouth[0].toFixed(3)}°N, ${rv.mouth[1].toFixed(3)}°E</span>
      </div>
      <p style="font-size:0.75rem; color:var(--text-muted); margin:0 0 8px; line-height:1.45;">${rv.desc}</p>
      <div style="font-size:0.68rem; font-weight:600; color:var(--text-dim); margin-bottom:4px;">NEAREST pH STATIONS (CLICK TO ZOOM BEACH):</div>
      <div class="lookup-presets" style="margin-bottom:8px;">${chipsHtml}</div>
      <div style="display:flex; gap:6px; flex-wrap:wrap;">
        <button type="button" class="btn btn-primary btn-sm" id="zoomRiverMouthBtn">Zoom to River Mouth (Z13)</button>
        <a href="https://earth.google.com/web/@${rv.mouth[0].toFixed(5)},${rv.mouth[1].toFixed(5)},15a,14000d,35y,0h,45t,0r" target="_blank" rel="noopener noreferrer" class="btn btn-sm">Google Earth ↗</a>
      </div>
      <div style="font-size:0.66rem; color:var(--text-dim); margin-top:6px;">Geometry Source: ${rv.source}</div>
    `;

    card.querySelectorAll("[data-jump-station]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sid = Number(btn.getAttribute("data-jump-station"));
        switchSubView("stations");
        selectStation(sid, true);
      });
    });

    const zoomBtn = document.getElementById("zoomRiverMouthBtn");
    if (zoomBtn) {
      zoomBtn.addEventListener("click", () => flyMapTo(rv.mouth[0], rv.mouth[1], 13));
    }
  }

  function switchSubView(view) {
    activeSubView = view === "rivers" ? "rivers" : "stations";
    document.querySelectorAll("[data-earth-view]").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-earth-view") === activeSubView);
    });
    const stPane = document.getElementById("earthStationsView");
    const rvPane = document.getElementById("earthRiversView");
    if (stPane) stPane.style.display = activeSubView === "stations" ? "block" : "none";
    if (rvPane) rvPane.style.display = activeSubView === "rivers" ? "block" : "none";

    if (activeSubView === "rivers" && !selectedRiverId) {
      const rvSel = document.getElementById("riverSelect");
      const firstId = rvSel ? rvSel.value : getRiversData()[0]?.id;
      if (firstId) selectRiver(firstId, false);
    }

    if (activeSubView === "stations") {
      drawStationProfileCanvas();
      drawStationLine();
    }
  }

  // ---------------------------------------------------------------------------
  // Charts inside Inspector (#stationMapCanvas & #stationLineCanvas)
  // ---------------------------------------------------------------------------
  function drawStationProfileCanvas() {
    const canvas = document.getElementById("stationMapCanvas");
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const cssW = rect.width || 380;
    const cssH = 108;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(cssW * dpr);
    canvas.height = Math.round(cssH * dpr);
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const cs = getComputedStyle(document.documentElement);
    const cBorder = cs.getPropertyValue("--border").trim() || "#233552";
    const cMuted = cs.getPropertyValue("--text-muted").trim() || "#94a3b8";
    const cText = cs.getPropertyValue("--text").trim() || "#f1f5f9";

    const D = getOceanData();
    const rivers = getRiversData();
    const pad = { l: 38, r: 14, t: 16, b: 22 };
    const cw = cssW - pad.l - pad.r;
    const ch = cssH - pad.t - pad.b;

    const minLat = 8.0;
    const maxLat = 22.0;
    const minPh = 8.01;
    const maxPh = 8.135;

    const xOfLat = (lat) => pad.l + ((lat - minLat) / (maxLat - minLat)) * cw;
    const yOfPh = (ph) => pad.t + ch - ((ph - minPh) / (maxPh - minPh)) * ch;

    ctx.clearRect(0, 0, cssW, cssH);
    ctx.font = "10px Fira Code, monospace";

    [8.02, 8.07, 8.12].forEach((ph) => {
      const y = yOfPh(ph);
      ctx.strokeStyle = cBorder;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(pad.l, y);
      ctx.lineTo(cssW - pad.r, y);
      ctx.stroke();
      ctx.fillStyle = cMuted;
      ctx.textAlign = "right";
      ctx.fillText(ph.toFixed(2), pad.l - 5, y + 3);
    });

    [8, 12, 16, 20].forEach((lt) => {
      const x = xOfLat(lt);
      ctx.fillStyle = cMuted;
      ctx.textAlign = "center";
      ctx.fillText(`${lt}°N`, x, cssH - 6);
    });

    rivers.forEach((rv) => {
      if (rv.mouth[0] < minLat || rv.mouth[0] > maxLat) return;
      const x = xOfLat(rv.mouth[0]);
      const isSel = Boolean(selectedRiverId && rv.id === selectedRiverId);
      ctx.strokeStyle = isSel ? "#facc15" : "rgba(56, 189, 248, 0.45)";
      ctx.lineWidth = isSel ? 1.8 : 1;
      ctx.beginPath();
      ctx.moveTo(x, pad.t + ch - 5);
      ctx.lineTo(x, pad.t + ch + 2);
      ctx.stroke();
    });

    const sorted = [...D.stations].sort((a, b) => a.lat - b.lat);
    ctx.strokeStyle = "rgba(20, 184, 166, 0.55)";
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    sorted.forEach((s, idx) => {
      const x = xOfLat(s.lat);
      const y = yOfPh(s.mean_ph);
      if (idx === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();

    D.stations.forEach((s) => {
      const x = xOfLat(s.lat);
      const y = yOfPh(s.mean_ph);
      const isSel = s.id === selectedStationId;
      ctx.fillStyle = phColor(s.mean_ph);
      ctx.beginPath();
      ctx.arc(x, y, isSel ? 4.5 : 2.6, 0, Math.PI * 2);
      ctx.fill();
      if (isSel) {
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 1.6;
        ctx.stroke();
        ctx.fillStyle = cText;
        ctx.font = "600 10px Inter, sans-serif";
        ctx.textAlign = x > cssW * 0.65 ? "right" : "left";
        ctx.fillText(s.name, x + (x > cssW * 0.65 ? -7 : 7), Math.max(11, y - 3));
      }
    });
  }

  function drawStationLine() {
    const canvas = document.getElementById("stationLineCanvas");
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const cssW = rect.width || 380;
    const cssH = 165;
    const D = getOceanData();
    const s = D.stations.find((x) => x.id === Number(selectedStationId)) || D.stations[0];
    if (!s) return;

    const statsEl = document.getElementById("stationStats");
    if (statsEl) {
      statsEl.textContent = `${s.name} (${s.lat.toFixed(2)}°N, ${s.lon.toFixed(2)}°E) · Mean: ${s.mean_ph.toFixed(4)} | Min: ${s.min_ph.toFixed(4)} | Max: ${s.max_ph.toFixed(4)}`;
    }

    const yrs = D.station_years;
    const arr = s.series;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(cssW * dpr);
    canvas.height = Math.round(cssH * dpr);
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const cs = getComputedStyle(document.documentElement);
    const cBorder = cs.getPropertyValue("--border").trim() || "#233552";
    const cMuted = cs.getPropertyValue("--text-muted").trim() || "#94a3b8";
    const cTeal = cs.getPropertyValue("--teal").trim() || "#14b8a6";

    const pad = { l: 48, r: 12, t: 12, b: 22 };
    const cw = cssW - pad.l - pad.r;
    const ch = cssH - pad.t - pad.b;
    const yMin = Math.min(...arr) - 0.008;
    const yMax = Math.max(...arr) + 0.008;
    const xPos = (i) => pad.l + (i / (yrs.length - 1)) * cw;
    const yPos = (v) => pad.t + ch - ((v - yMin) / (yMax - yMin)) * ch;

    ctx.clearRect(0, 0, cssW, cssH);
    ctx.font = "10px Fira Code, monospace";
    for (let g = 0; g <= 3; g++) {
      const val = yMin + (g / 3) * (yMax - yMin);
      const y = yPos(val);
      ctx.strokeStyle = cBorder;
      ctx.beginPath();
      ctx.moveTo(pad.l, y);
      ctx.lineTo(cssW - pad.r, y);
      ctx.stroke();
      ctx.fillStyle = cMuted;
      ctx.textAlign = "right";
      ctx.fillText(val.toFixed(3), pad.l - 5, y + 3);
    }

    ctx.textAlign = "center";
    for (let i = 0; i < yrs.length; i += 8) {
      ctx.fillStyle = cMuted;
      ctx.fillText(String(yrs[i]), xPos(i), cssH - 6);
    }

    const grad = ctx.createLinearGradient(0, pad.t, 0, pad.t + ch);
    grad.addColorStop(0, "rgba(20, 184, 166, 0.28)");
    grad.addColorStop(1, "rgba(20, 184, 166, 0.01)");
    ctx.beginPath();
    arr.forEach((v, i) => (i === 0 ? ctx.moveTo(xPos(i), yPos(v)) : ctx.lineTo(xPos(i), yPos(v))));
    ctx.lineTo(xPos(arr.length - 1), pad.t + ch);
    ctx.lineTo(xPos(0), pad.t + ch);
    ctx.closePath();
    ctx.fillStyle = grad;
    ctx.fill();

    ctx.strokeStyle = cTeal;
    ctx.lineWidth = 2;
    ctx.beginPath();
    arr.forEach((v, i) => (i === 0 ? ctx.moveTo(xPos(i), yPos(v)) : ctx.lineTo(xPos(i), yPos(v))));
    ctx.stroke();
  }

  // ---------------------------------------------------------------------------
  // Populate Inspector Tables & Event Binding
  // ---------------------------------------------------------------------------
  function renderStationsTable(filter) {
    const tbody = document.getElementById("stationTableBody");
    if (!tbody) return;
    const D = getOceanData();
    const q = (filter || "").toLowerCase().trim();
    tbody.innerHTML = "";
    D.stations
      .filter((s) => !q || s.name.toLowerCase().includes(q))
      .forEach((s) => {
        const tr = document.createElement("tr");
        tr.setAttribute("data-station-id", String(s.id));
        tr.style.cursor = "pointer";
        if (s.id === selectedStationId) tr.classList.add("is-selected");
        tr.innerHTML = `<td>${s.id}</td><td><strong>${s.name}</strong></td><td class="mono-num">${s.lat.toFixed(3)}</td><td class="mono-num">${s.lon.toFixed(3)}</td><td class="mono-num" style="color:${phColor(s.mean_ph)};font-weight:600">${s.mean_ph.toFixed(4)}</td><td class="mono-num">${s.min_ph.toFixed(4)}</td><td class="mono-num">${s.max_ph.toFixed(4)}</td>`;
        tr.addEventListener("click", () => selectStation(s.id, true));
        tbody.appendChild(tr);
      });
  }

  function renderRiversTable(filter) {
    const tbody = document.getElementById("riverTableBody");
    if (!tbody) return;
    const rivers = getRiversData();
    const q = (filter || "").toLowerCase().trim();
    tbody.innerHTML = "";
    rivers
      .filter((r) => !q || r.name.toLowerCase().includes(q) || r.estuary.toLowerCase().includes(q) || r.states.toLowerCase().includes(q))
      .forEach((r) => {
        const tr = document.createElement("tr");
        tr.setAttribute("data-river-id", r.id);
        tr.style.cursor = "pointer";
        if (selectedRiverId && r.id === selectedRiverId) tr.classList.add("is-selected");
        tr.innerHTML = `<td><strong>${r.name}</strong><div class="lookup-subline">${r.estuary}</div></td><td class="mono-num">${r.mouth[0].toFixed(2)}°N, ${r.mouth[1].toFixed(2)}°E</td><td>${r.nearest_stations[0].name} <span class="mono-num">(${r.nearest_stations[0].dist_km} km)</span></td>`;
        tr.addEventListener("click", () => selectRiver(r.id, true));
        tbody.appendChild(tr);
      });
  }

  function populateDropdowns() {
    const D = getOceanData();
    const rivers = getRiversData();

    const stSel = document.getElementById("stationSelect");
    if (stSel && stSel.options.length === 0) {
      D.stations.forEach((s) => {
        const o = document.createElement("option");
        o.value = String(s.id);
        o.textContent = `${s.id}. ${s.name} (pH ${s.mean_ph.toFixed(4)})`;
        stSel.appendChild(o);
      });
      stSel.addEventListener("change", () => selectStation(Number(stSel.value), true));
    }

    const rvSel = document.getElementById("riverSelect");
    if (rvSel && rvSel.options.length === 0) {
      rivers.forEach((r) => {
        const o = document.createElement("option");
        o.value = r.id;
        o.textContent = `${r.name} — ${r.estuary}`;
        rvSel.appendChild(o);
      });
      rvSel.addEventListener("change", () => selectRiver(rvSel.value, true));
    }
  }

  function activateStationsTab() {
    initLeafletMap();
    if (lMap) {
      setTimeout(() => {
        lMap.invalidateSize();
      }, 60);
    }
    drawStationProfileCanvas();
    drawStationLine();
  }

  function init() {
    populateDropdowns();
    renderStationsTable("");
    renderRiversTable("");
    const rivers = getRiversData();
    if (rivers.length) {
      renderRiverDetailCard(rivers[0]);
    }
    selectStation(1, false);

    const searchEl = document.getElementById("stationSearch");
    if (searchEl) {
      searchEl.addEventListener("input", (e) => {
        const val = e.target.value;
        renderStationsTable(val);
        renderRiversTable(val);
      });
    }

    document.querySelectorAll("[data-earth-view]").forEach((btn) => {
      btn.addEventListener("click", () => switchSubView(btn.getAttribute("data-earth-view")));
    });

    document.querySelectorAll("[data-earth-basemap]").forEach((btn) => {
      btn.addEventListener("click", () => switchBasemap(btn.getAttribute("data-earth-basemap")));
    });

    const bindLayerToggle = (id, key) => {
      const cb = document.getElementById(id);
      if (!cb) return;
      cb.checked = layersVisible[key];
      cb.addEventListener("change", () => {
        layersVisible[key] = Boolean(cb.checked);
        syncLayerVisibility();
      });
    };
    bindLayerToggle("earthLayerStations", "stations");
    bindLayerToggle("earthLayerRivers", "rivers");
    bindLayerToggle("earthLayerMouths", "mouths");
    bindLayerToggle("earthLayerLabels", "labels");

    const fitBtn = document.getElementById("earthFitCoastBtn");
    if (fitBtn) {
      fitBtn.addEventListener("click", () => {
        selectedRiverId = null;
        renderLeafletVectors();
        if (lMap) lMap.flyTo([14.8, 82.6], 6, { duration: 0.75 });
      });
    }

    const zoomStBtn = document.getElementById("zoomStationBeachBtn");
    if (zoomStBtn) {
      zoomStBtn.addEventListener("click", () => {
        const D = getOceanData();
        const st = D.stations.find((x) => x.id === selectedStationId);
        if (st) flyMapTo(st.lat, st.lon, 15);
      });
    }

    const drawerBtn = document.getElementById("stationDrawerToggleBtn");
    const drawerEl = document.getElementById("stationsInspectorDrawer");
    if (drawerBtn && drawerEl) {
      drawerBtn.addEventListener("click", () => {
        const collapsed = drawerEl.classList.toggle("collapsed");
        drawerBtn.title = collapsed ? "Expand Explorer" : "Collapse Explorer";
        drawerBtn.innerHTML = collapsed
          ? '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="15 18 9 12 15 6"/></svg>'
          : '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="9 18 15 12 9 6"/></svg>';
        setTimeout(() => {
          if (lMap) lMap.invalidateSize();
          drawStationProfileCanvas();
          drawStationLine();
        }, 230);
      });
    }

    window.addEventListener("tabchange", (e) => {
      if (e && e.detail && e.detail.tab === "stations") {
        activateStationsTab();
      }
    });
    window.addEventListener("themechange", () => {
      drawStationProfileCanvas();
      drawStationLine();
    });
    window.addEventListener("resize", () => {
      if (document.getElementById("tab-stations")?.classList.contains("active")) {
        if (lMap) lMap.invalidateSize();
        drawStationProfileCanvas();
        drawStationLine();
      }
    });

    globalScope.drawStationMap = drawStationProfileCanvas;
    globalScope.drawStationLine = drawStationLine;
    globalScope.StationsEarthExplorer = {
      selectStation,
      selectRiver,
      switchBasemap,
      switchSubView,
      flyMapTo,
      activateStationsTab,
    };

    if (document.getElementById("tab-stations")?.classList.contains("active")) {
      activateStationsTab();
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})(typeof window !== "undefined" ? window : globalThis);
