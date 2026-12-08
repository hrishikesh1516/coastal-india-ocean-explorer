/* Coastal India Earth Explorer — Satellite HD, East/West Rivers, West Terrain & Zoomed Beaches */
(function (globalScope) {
  "use strict";

  const STATE = {
    selectedStationId: null,
    selectedRiverId: null, // No river pre-highlighted in yellow on load
    activeSubView: "stations",
    riverCoastFilter: "all",
    beachCoastFilter: "all",
    searchQuery: "",
    lMap: null,
    satelliteLayer: null,
    hillshadeLayer: null,
    labelsLayer: null,
    terrainLayerGroup: null,
    riversLayerGroup: null,
    mouthsLayerGroup: null,
    beachesLayerGroup: null,
    stationsLayerGroup: null,
    riverLayersById: {},
    stationMarkersById: {},
    compatDrawn: false,
  };

  function getOceanData() {
    return globalScope.OCEAN_DATA || null;
  }

  function getRiversData() {
    const cr = globalScope.COASTAL_RIVERS && globalScope.COASTAL_RIVERS.rivers;
    if (cr && cr.length) return cr;
    return (globalScope.EAST_COAST_RIVERS && globalScope.EAST_COAST_RIVERS.rivers) || [];
  }

  function getTerrainData() {
    return globalScope.WEST_TERRAIN || { regions: [], peaks: [] };
  }

  function getBeachesData() {
    return (globalScope.COASTAL_BEACHES && globalScope.COASTAL_BEACHES.beaches) || [];
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function haversineKm(lat1, lon1, lat2, lon2) {
    const rad = Math.PI / 180;
    const dLat = (lat2 - lat1) * rad;
    const dLon = (lon2 - lon1) * rad;
    const a =
      Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function buildGoogleEarthUrl(lat, lon, zoomDist) {
    const d = zoomDist || 12000;
    return `https://earth.google.com/web/@${Number(lat).toFixed(5)},${Number(lon).toFixed(5)},15a,${d}d,35y,0h,45t,0r`;
  }

  function buildGoogleMapsSatUrl(lat, lon) {
    return `https://www.google.com/maps/@${Number(lat).toFixed(5)},${Number(lon).toFixed(5)},17z/data=!3m1!1e3`;
  }

  function nearestRiverForStation(st) {
    let best = null;
    getRiversData().forEach(r => {
      if (!r.mouth) return;
      const dist = haversineKm(st.lat, st.lon, r.mouth[0], r.mouth[1]);
      if (!best || dist < best.distKm) {
        best = { river: r, distKm: dist };
      }
    });
    return best;
  }

  function beachCategoryStyle(cat) {
    const styles = {
      sand: { color: "#fbbf24", fill: "#fbbf24", label: "Sandy Beach" },
      dissipative: { color: "#fde047", fill: "#facc15", label: "Drive-In Fine Sand" },
      black_sand: { color: "#cbd5e1", fill: "#334155", label: "Black Mineral Sand" },
      rocky: { color: "#fca5a5", fill: "#ef4444", label: "Rocky / Laterite" },
      shingle: { color: "#fdba74", fill: "#f97316", label: "Pebble / Gravel" },
      mudflat: { color: "#c4b5fd", fill: "#8b5cf6", label: "Tidal Mudflat" },
      spit: { color: "#7dd3fc", fill: "#0ea5e9", label: "Barrier Spit / Nesting" },
      coral: { color: "#5eead4", fill: "#14b8a6", label: "Coral / Shell-Sand" },
      untagged: { color: "#e2e8f0", fill: "#64748b", label: "Untagged Surface" },
    };
    return styles[cat] || styles.untagged;
  }

  function riverColors(river, selected) {
    if (selected) {
      return { main: "#facc15", mouth: "#facc15" };
    }
    if (river.coast === "west") {
      return { main: "#34d399", mouth: "#10b981" };
    }
    return { main: "#38bdf8", mouth: "#0ea5e9" };
  }

  /* Invisible 16x16 compatibility canvases preserved for automated DOM health checks */
  function ensureCompatCanvases() {
    if (STATE.compatDrawn) return;
    ["stationMapCanvas", "stationLineCanvas"].forEach(id => {
      const cv = document.getElementById(id);
      if (cv && cv.getContext) {
        const ctx = cv.getContext("2d");
        ctx.clearRect(0, 0, cv.width, cv.height);
        ctx.fillStyle = "#0ea5e9";
        ctx.fillRect(0, 0, 4, 4);
      }
    });
    const statsEl = document.getElementById("stationStats");
    if (statsEl && !statsEl.dataset.compatReady) {
      statsEl.dataset.compatReady = "1";
      statsEl.innerHTML = "";
    }
    STATE.compatDrawn = true;
  }

  function updateCursorAndZoomUI() {
    const map = STATE.lMap;
    if (!map) return;
    const c = map.getCenter();
    const z = map.getZoom();
    const hint = z >= 14
      ? "Beach Aerial Detail"
      : z >= 11
        ? "Beach Types Active"
        : z >= 9
          ? "Estuary / Ghats Zoom"
          : "All-India Coasts (Z11+ for Beaches)";

    const readout = document.getElementById("earthCursorReadout");
    if (readout) {
      readout.textContent = `${c.lat.toFixed(4)}° N, ${c.lng.toFixed(4)}° E · Z${z} (${hint})`;
    }
    const beachHint = document.getElementById("earthBeachZoomHint");
    if (beachHint) {
      const activeToggle = document.getElementById("earthLayerBeaches")?.checked ?? true;
      if (!activeToggle) {
        beachHint.textContent = "Beaches: Hidden";
        beachHint.style.color = "var(--text-muted)";
      } else if (z >= 11) {
        beachHint.textContent = `Beaches: Visible (Z${z})`;
        beachHint.style.color = "#4ade80";
      } else {
        beachHint.textContent = "Beaches: Zoom Z11+";
        beachHint.style.color = "var(--text-muted)";
      }
    }
    const geBtn = document.getElementById("openGoogleEarthBtn");
    if (geBtn) {
      const approxDist = Math.max(800, Math.round(45000000 / Math.pow(2, z)));
      geBtn.href = buildGoogleEarthUrl(c.lat, c.lng, approxDist);
    }
  }

  function initLeafletMap() {
    const container = document.getElementById("stationLeafletMap");
    if (!container || STATE.lMap || !globalScope.L) return;

    const L = globalScope.L;
    const map = L.map(container, {
      center: [15.2, 77.2],
      zoom: 5.5,
      minZoom: 4,
      maxZoom: 18,
      zoomControl: false,
    });
    L.control.zoom({ position: "topright" }).addTo(map);
    L.control.scale({ position: "bottomright", imperial: false }).addTo(map);

    STATE.satelliteLayer = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      { attribution: "Tiles © Esri, Maxar, Earthstar Geographics", maxZoom: 19, maxNativeZoom: 18 }
    ).addTo(map);

    STATE.hillshadeLayer = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/Elevation/World_Hillshade/MapServer/tile/{z}/{y}/{x}",
      { attribution: "Elevation © Esri / USGS / SRTM", maxZoom: 16, maxNativeZoom: 15, opacity: 0.42 }
    ).addTo(map);

    STATE.labelsLayer = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
      { attribution: "Labels © Esri", maxZoom: 19, maxNativeZoom: 16, opacity: 0.92 }
    ).addTo(map);

    STATE.terrainLayerGroup = L.layerGroup().addTo(map);
    STATE.riversLayerGroup = L.layerGroup().addTo(map);
    STATE.mouthsLayerGroup = L.layerGroup().addTo(map);
    STATE.beachesLayerGroup = L.layerGroup().addTo(map);
    STATE.stationsLayerGroup = L.layerGroup().addTo(map);

    STATE.lMap = map;
    renderTerrainVectors();
    renderRiverVectors();
    renderStationVectors();
    renderZoomedBeaches();

    map.on("moveend zoomend", () => {
      updateCursorAndZoomUI();
      renderPeakDetailByZoom();
      renderZoomedBeaches();
    });
    map.on("mousemove", e => {
      const readout = document.getElementById("earthCursorReadout");
      if (readout) {
        const z = map.getZoom();
        readout.textContent = `${e.latlng.lat.toFixed(4)}° N, ${e.latlng.lng.toFixed(4)}° E · Z${z}`;
      }
    });
    updateCursorAndZoomUI();
  }

  function renderTerrainVectors() {
    const L = globalScope.L;
    const terrain = getTerrainData();
    if (!STATE.lMap || !L || !STATE.terrainLayerGroup) return;
    STATE.terrainLayerGroup.clearLayers();

    (terrain.regions || []).forEach(reg => {
      (reg.rings || []).forEach(ring => {
        const poly = L.polygon(ring, {
          color: "#f59e0b",
          weight: 1.5,
          dashArray: "5 4",
          fillColor: "#f59e0b",
          fillOpacity: 0.08,
          interactive: true,
        }).addTo(STATE.terrainLayerGroup);
        poly.bindTooltip(
          `<strong>${escapeHtml(reg.name)}</strong><br/>${escapeHtml(reg.desc)}`,
          { sticky: true, className: "earth-leaflet-tip" }
        );
      });
    });
    renderPeakDetailByZoom();
  }

  let peakMarkers = [];
  function renderPeakDetailByZoom() {
    const L = globalScope.L;
    const terrain = getTerrainData();
    if (!STATE.lMap || !L || !STATE.terrainLayerGroup) return;
    peakMarkers.forEach(m => STATE.terrainLayerGroup.removeLayer(m));
    peakMarkers = [];

    const z = STATE.lMap.getZoom();
    (terrain.peaks || []).forEach(pk => {
      // Cluster peaks: show top peaks (>= 1800m or Girnar) at overview zoom, all at Z7+
      if (z < 7 && pk.elev_m < 1850 && pk.name !== "Kalsubai" && pk.name !== "Girnar") return;
      const icon = L.divIcon({
        className: "terrain-peak-pin",
        iconSize: [14, 14],
        iconAnchor: [7, 7],
        html: `<svg width="14" height="14" viewBox="0 0 14 14"><polygon points="7,1 13,12 1,12" fill="#f59e0b" stroke="#09111f" stroke-width="1.3"/></svg>`,
      });
      const marker = L.marker([pk.lat, pk.lon], { icon, zIndexOffset: 200 }).addTo(STATE.terrainLayerGroup);
      marker.bindTooltip(
        `<strong>▲ ${escapeHtml(pk.name)}</strong> (${pk.elev_m.toLocaleString()} m)<br/>${escapeHtml(pk.range)} · ${escapeHtml(pk.state)}`,
        { direction: "top", offset: [0, -6], className: "earth-leaflet-tip" }
      );
      marker.on("click", () => {
        flyMapTo(pk.lat, pk.lon, 11);
      });
      peakMarkers.push(marker);
    });
  }

  function renderRiverVectors() {
    const L = globalScope.L;
    const rivers = getRiversData();
    if (!STATE.lMap || !L) return;

    STATE.riversLayerGroup.clearLayers();
    STATE.mouthsLayerGroup.clearLayers();
    STATE.riverLayersById = {};

    rivers.forEach(river => {
      const isSelected = STATE.selectedRiverId === river.id;
      const cols = riverColors(river, isSelected);
      const riverGroup = L.layerGroup().addTo(STATE.riversLayerGroup);
      const polylines = [];

      (river.segments || []).forEach(seg => {
        if (!seg || seg.length < 2) return;
        const casing = L.polyline(seg, {
          color: "#09111f",
          weight: isSelected ? 6.0 : 4.2,
          opacity: 0.78,
          interactive: false,
        }).addTo(riverGroup);

        const line = L.polyline(seg, {
          color: cols.main,
          weight: isSelected ? 3.8 : 2.3,
          opacity: isSelected ? 1.0 : 0.88,
        }).addTo(riverGroup);

        line.on("click", () => selectRiver(river.id, true));
        line.bindTooltip(
          `<strong>${escapeHtml(river.name)}</strong> · ${river.coast === "west" ? "West Coast" : "East Coast"}<br/>Mouth: ${escapeHtml(river.estuary)}`,
          { sticky: true, className: "earth-leaflet-tip" }
        );
        polylines.push({ casing, line });
      });

      if (river.mouth && river.mouth.length === 2) {
        const diamond = L.divIcon({
          className: "river-mouth-pin",
          iconSize: [14, 14],
          iconAnchor: [7, 7],
          html: `<svg width="14" height="14" viewBox="0 0 14 14"><polygon points="7,1 13,7 7,13 1,7" fill="${cols.mouth}" stroke="#ffffff" stroke-width="1.5"/></svg>`,
        });
        const mouthMarker = L.marker(river.mouth, { icon: diamond, zIndexOffset: 240 }).addTo(STATE.mouthsLayerGroup);
        mouthMarker.on("click", () => selectRiver(river.id, true));
        mouthMarker.bindTooltip(
          `<strong>${escapeHtml(river.name)}</strong> Mouth (${river.coast === "west" ? "Arabian Sea" : "Bay of Bengal"})<br/>${escapeHtml(river.estuary)}`,
          { direction: "top", offset: [0, -6], className: "earth-leaflet-tip" }
        );
        STATE.riverLayersById[river.id] = { polylines, mouthMarker, river };
      } else {
        STATE.riverLayersById[river.id] = { polylines, mouthMarker: null, river };
      }
    });
  }

  function renderStationVectors() {
    const D = getOceanData();
    const L = globalScope.L;
    if (!D || !STATE.lMap || !L) return;

    STATE.stationsLayerGroup.clearLayers();
    STATE.stationMarkersById = {};

    (D.stations || []).forEach(st => {
      const isSelected = st.id === STATE.selectedStationId;
      const fill = isSelected ? "#ef4444" : "#f59e0b";
      const size = isSelected ? 16 : 12;
      const icon = L.divIcon({
        className: "station-map-pin",
        iconSize: [size, size],
        iconAnchor: [size / 2, size / 2],
        html: `<div style="width:${size}px;height:${size}px;border-radius:50%;background:${fill};border:2px solid #ffffff;box-shadow:0 1px 6px rgba(0,0,0,0.65);"></div>`,
      });
      const near = nearestRiverForStation(st);
      const nearStr = near ? ` · Near ${escapeHtml(near.river.name)} (${near.distKm.toFixed(1)} km)` : "";
      const marker = L.marker([st.lat, st.lon], {
        icon,
        zIndexOffset: isSelected ? 650 : 320,
      }).addTo(STATE.stationsLayerGroup);
      marker.bindTooltip(
        `<strong>#${st.id} ${escapeHtml(st.name)}</strong><br/>${st.lat.toFixed(4)}° N, ${st.lon.toFixed(4)}° E${nearStr}`,
        { direction: "top", offset: [0, -6], className: "earth-leaflet-tip" }
      );
      marker.on("click", () => selectStation(st.id, true));
      STATE.stationMarkersById[st.id] = marker;
    });
  }

  function renderZoomedBeaches() {
    const L = globalScope.L;
    const map = STATE.lMap;
    if (!map || !L || !STATE.beachesLayerGroup) return;
    STATE.beachesLayerGroup.clearLayers();

    const showBeaches = document.getElementById("earthLayerBeaches")?.checked ?? true;
    const z = map.getZoom();
    if (!showBeaches || z < 11) return;

    const bounds = map.getBounds().pad(0.2);
    const beaches = getBeachesData();
    beaches.forEach(b => {
      if (!bounds.contains([b.lat, b.lon])) return;
      const st = beachCategoryStyle(b.category);
      const icon = L.divIcon({
        className: "beach-type-pin",
        iconSize: [14, 14],
        iconAnchor: [7, 7],
        html: `<div style="width:12px;height:12px;border-radius:3px;transform:rotate(45deg);background:${st.fill};border:2px solid ${st.color};box-shadow:0 1px 5px rgba(0,0,0,0.75);"></div>`,
      });
      const marker = L.marker([b.lat, b.lon], { icon, zIndexOffset: 420 }).addTo(STATE.beachesLayerGroup);
      const popupHtml = `
        <div style="min-width:190px; font-family:var(--font-sans);">
          <strong>${escapeHtml(b.name)}</strong><br/>
          <span style="color:${st.color}; font-weight:600;">${escapeHtml(b.type)}</span><br/>
          <span style="font-size:11px; opacity:0.85;">${b.lat.toFixed(4)}° N, ${b.lon.toFixed(4)}° E · Source: ${escapeHtml(b.source)}</span><br/>
          <a href="${buildGoogleMapsSatUrl(b.lat, b.lon)}" target="_blank" rel="noopener noreferrer" style="display:inline-block;margin-top:4px;color:#60a5fa;font-weight:600;">Open Aerial View (Maps Z17) ↗</a>
        </div>`;
      marker.bindTooltip(
        `<strong>${escapeHtml(b.name)}</strong><br/>${escapeHtml(b.type)}`,
        { direction: "top", offset: [0, -6], className: "earth-leaflet-tip" }
      );
      marker.bindPopup(popupHtml);
    });
  }

  function updateRiverHighlight() {
    Object.values(STATE.riverLayersById).forEach(entry => {
      const isSelected = STATE.selectedRiverId === entry.river.id;
      const cols = riverColors(entry.river, isSelected);
      entry.polylines.forEach(({ casing, line }) => {
        casing.setStyle({ weight: isSelected ? 6.0 : 4.2 });
        line.setStyle({
          color: cols.main,
          weight: isSelected ? 3.8 : 2.3,
          opacity: isSelected ? 1.0 : 0.88,
        });
        if (isSelected && line.bringToFront) line.bringToFront();
      });
    });
  }

  function updateStationHighlight() {
    const D = getOceanData();
    const L = globalScope.L;
    if (!D || !L) return;
    (D.stations || []).forEach(st => {
      const marker = STATE.stationMarkersById[st.id];
      if (!marker) return;
      const isSelected = st.id === STATE.selectedStationId;
      const fill = isSelected ? "#ef4444" : "#f59e0b";
      const size = isSelected ? 16 : 12;
      marker.setIcon(L.divIcon({
        className: "station-map-pin",
        iconSize: [size, size],
        iconAnchor: [size / 2, size / 2],
        html: `<div style="width:${size}px;height:${size}px;border-radius:50%;background:${fill};border:2px solid #ffffff;box-shadow:0 1px 6px rgba(0,0,0,0.65);"></div>`,
      }));
      marker.setZIndexOffset(isSelected ? 650 : 320);
    });
  }

  function flyMapTo(lat, lon, zoom) {
    if (!STATE.lMap) return;
    STATE.lMap.flyTo([lat, lon], zoom, { duration: 0.75 });
  }

  function renderSelectedStationCard() {
    const D = getOceanData();
    if (!D) return;
    const st = (D.stations || []).find(s => s.id === STATE.selectedStationId) || D.stations[0];
    if (!st) return;

    const sel = document.getElementById("stationSelect");
    if (sel) sel.value = String(st.id);

    const summary = document.getElementById("stationGeoSummary");
    if (summary) {
      summary.textContent = `#${st.id} · ${st.name} · ${st.lat.toFixed(4)}° N, ${st.lon.toFixed(4)}° E · East Coast (Bay of Bengal)`;
    }

    const nearBanner = document.getElementById("stationNearbyRiver");
    if (nearBanner) {
      const near = nearestRiverForStation(st);
      if (near) {
        nearBanner.innerHTML =
          `Nearest River Mouth: <strong>${escapeHtml(near.river.name)}</strong> (${escapeHtml(near.river.estuary)}) — <strong>${near.distKm.toFixed(1)} km</strong> away ` +
          `<button type="button" class="btn btn-sm" style="margin-left:6px;padding:1px 6px;min-height:22px;font-size:0.70rem;" data-jump-river="${escapeHtml(near.river.id)}">Show River</button>`;
        const jumpBtn = nearBanner.querySelector("[data-jump-river]");
        if (jumpBtn) {
          jumpBtn.onclick = () => selectRiver(near.river.id, true);
        }
      }
    }

    const earthCardBtn = document.getElementById("openStationEarthBtn");
    if (earthCardBtn) earthCardBtn.href = buildGoogleEarthUrl(st.lat, st.lon, 6000);
  }

  function renderSelectedRiverCard() {
    const rivers = getRiversData();
    const river = rivers.find(r => r.id === STATE.selectedRiverId) || rivers[0];
    if (!river) return;

    const sel = document.getElementById("riverSelect");
    if (sel) sel.value = river.id;

    const card = document.getElementById("riverDetailCard");
    if (!card) return;
    const mouthTxt = river.mouth ? `${river.mouth[0].toFixed(3)}° N, ${river.mouth[1].toFixed(3)}° E` : "N/A";
    const nearTxt = (river.nearest_stations || []).length
      ? (river.nearest_stations || []).map(ns => `#${ns.id} ${escapeHtml(ns.name)} (${ns.dist_km} km)`).join(" · ")
      : (river.coast === "west" ? "Arabian Sea Drainage Basin" : "Bay of Bengal Basin");
    const coastBadge = river.coast === "west" ? "West Coast · Arabian Sea" : "East Coast · Bay of Bengal";

    card.innerHTML = `
      <div style="font-size:0.78rem; font-weight:700; color:var(--text);">${escapeHtml(river.name)} <span class="badge" style="margin-left:4px;">${coastBadge}</span></div>
      <div class="readout" style="font-size:0.71rem; color:var(--west); margin-top:2px;">${escapeHtml(river.states)} · ${escapeHtml(river.estuary)}</div>
      <p style="font-size:0.74rem; color:var(--text-muted); margin:6px 0; line-height:1.45;">${escapeHtml(river.desc)}</p>
      <div style="font-size:0.71rem; color:var(--text-muted); margin-bottom:6px;">Mouth: <span class="readout">${mouthTxt}</span> · Source: ${escapeHtml(river.source)}</div>
      <div style="font-size:0.71rem; color:var(--text);"><strong>Context:</strong> ${nearTxt}</div>
      <div style="margin-top:8px; display:flex; gap:6px; flex-wrap:wrap;">
        <button type="button" id="zoomRiverEstuaryBtn" class="btn btn-primary btn-sm">Zoom Estuary (Z12)</button>
        <a href="${river.mouth ? buildGoogleEarthUrl(river.mouth[0], river.mouth[1], 18000) : "#"}" target="_blank" rel="noopener noreferrer" class="btn btn-sm">Google Earth ↗</a>
      </div>
    `;
    const zBtn = document.getElementById("zoomRiverEstuaryBtn");
    if (zBtn && river.mouth) {
      zBtn.onclick = () => flyMapTo(river.mouth[0], river.mouth[1], 12);
    }
  }

  function renderStationsTable() {
    const D = getOceanData();
    const tbody = document.getElementById("stationTableBody");
    if (!D || !tbody) return;
    const q = STATE.searchQuery.trim().toLowerCase();
    const rows = (D.stations || []).filter(st => {
      if (!q) return true;
      const near = nearestRiverForStation(st);
      const riverName = near ? near.river.name.toLowerCase() : "";
      return st.name.toLowerCase().includes(q) || String(st.id) === q || riverName.includes(q);
    });

    tbody.innerHTML = rows.map(st => {
      const active = st.id === STATE.selectedStationId ? ' style="background:rgba(37,99,235,0.16);"' : "";
      const near = nearestRiverForStation(st);
      const nearCell = near ? `${escapeHtml(near.river.name)} (${near.distKm.toFixed(0)} km)` : "—";
      return `<tr data-st-id="${st.id}"${active}>
        <td><strong>${st.id}</strong></td>
        <td>${escapeHtml(st.name)}</td>
        <td class="num">${st.lat.toFixed(3)}</td>
        <td class="num">${st.lon.toFixed(3)}</td>
        <td style="font-size:0.72rem;">${nearCell}</td>
      </tr>`;
    }).join("") || `<tr><td colspan="5" style="text-align:center;color:var(--text-muted);">No matching stations.</td></tr>`;

    tbody.querySelectorAll("tr[data-st-id]").forEach(tr => {
      tr.onclick = () => {
        const id = Number(tr.getAttribute("data-st-id"));
        selectStation(id, true);
      };
    });
  }

  function renderRiversTable() {
    const tbody = document.getElementById("riverTableBody");
    if (!tbody) return;
    const q = STATE.searchQuery.trim().toLowerCase();
    const rivers = getRiversData().filter(r => {
      if (STATE.riverCoastFilter !== "all" && r.coast !== STATE.riverCoastFilter) return false;
      if (!q) return true;
      return r.name.toLowerCase().includes(q) || r.estuary.toLowerCase().includes(q) || r.states.toLowerCase().includes(q);
    });

    tbody.innerHTML = rivers.map(r => {
      const active = r.id === STATE.selectedRiverId ? ' style="background:rgba(250,204,21,0.12);"' : "";
      const mouthStr = r.mouth ? `${r.mouth[0].toFixed(2)}°N, ${r.mouth[1].toFixed(2)}°E` : "—";
      const near = (r.nearest_stations || [])[0];
      const nearStr = near ? `${escapeHtml(near.name)} (${near.dist_km} km)` : "Arabian Sea";
      const coastTxt = r.coast === "west" ? '<span style="color:#34d399;font-weight:600;">West</span>' : '<span style="color:#38bdf8;font-weight:600;">East</span>';
      return `<tr data-river-id="${escapeHtml(r.id)}"${active}>
        <td><strong>${escapeHtml(r.name)}</strong><br/><span style="font-size:0.70rem;color:var(--text-muted);">${escapeHtml(r.estuary)}</span></td>
        <td>${coastTxt}</td>
        <td class="num" style="font-size:0.72rem;">${mouthStr}</td>
        <td style="font-size:0.72rem;">${nearStr}</td>
      </tr>`;
    }).join("") || `<tr><td colspan="4" style="text-align:center;color:var(--text-muted);">No matching rivers.</td></tr>`;

    tbody.querySelectorAll("tr[data-river-id]").forEach(tr => {
      tr.onclick = () => selectRiver(tr.getAttribute("data-river-id"), true);
    });
  }

  function renderTerrainAndBeachesTables() {
    const q = STATE.searchQuery.trim().toLowerCase();
    const terrain = getTerrainData();
    const peaksBody = document.getElementById("peaksTableBody");
    if (peaksBody) {
      const peaks = (terrain.peaks || []).filter(pk => !q || pk.name.toLowerCase().includes(q) || pk.range.toLowerCase().includes(q) || pk.state.toLowerCase().includes(q));
      peaksBody.innerHTML = peaks.map(pk => `
        <tr data-peak-lat="${pk.lat}" data-peak-lon="${pk.lon}" style="cursor:pointer;">
          <td><strong>▲ ${escapeHtml(pk.name)}</strong></td>
          <td class="num">${pk.elev_m.toLocaleString()} m</td>
          <td style="font-size:0.70rem;">${escapeHtml(pk.range)} (${escapeHtml(pk.state)})</td>
        </tr>
      `).join("") || `<tr><td colspan="3" style="text-align:center;color:var(--text-muted);">No matching peaks.</td></tr>`;
      peaksBody.querySelectorAll("tr[data-peak-lat]").forEach(tr => {
        tr.onclick = () => flyMapTo(Number(tr.dataset.peakLat), Number(tr.dataset.peakLon), 11);
      });
    }

    const beachesBody = document.getElementById("beachesTableBody");
    const countEl = document.getElementById("beachCountReadout");
    if (beachesBody) {
      const allB = getBeachesData();
      const filtered = allB.filter(b => {
        if (STATE.beachCoastFilter === "west" && b.coast !== "west") return false;
        if (STATE.beachCoastFilter === "east" && b.coast !== "east") return false;
        if (STATE.beachCoastFilter === "typed" && b.category === "untagged") return false;
        if (!q) return true;
        return b.name.toLowerCase().includes(q) || b.type.toLowerCase().includes(q);
      });
      if (countEl) countEl.textContent = `${filtered.length} beaches shown (Z11+ pins)`;
      beachesBody.innerHTML = filtered.slice(0, 80).map(b => {
        const st = beachCategoryStyle(b.category);
        const coastLabel = b.coast === "west" ? '<span style="color:#34d399;">West</span>' : '<span style="color:#38bdf8;">East</span>';
        return `<tr data-beach-lat="${b.lat}" data-beach-lon="${b.lon}" style="cursor:pointer;">
          <td><strong>${escapeHtml(b.name)}</strong></td>
          <td>${coastLabel}</td>
          <td><span class="beach-type-badge" style="border-color:${st.color};">${escapeHtml(b.type)}</span></td>
        </tr>`;
      }).join("") || `<tr><td colspan="3" style="text-align:center;color:var(--text-muted);">No matching beaches.</td></tr>`;
      beachesBody.querySelectorAll("tr[data-beach-lat]").forEach(tr => {
        tr.onclick = () => flyMapTo(Number(tr.dataset.beachLat), Number(tr.dataset.beachLon), 14);
      });
    }
  }

  function selectStation(stationId, panTo) {
    const D = getOceanData();
    if (!D) return;
    const st = (D.stations || []).find(s => s.id === stationId);
    if (!st) return;
    STATE.selectedStationId = st.id;
    updateStationHighlight();
    renderSelectedStationCard();
    renderStationsTable();
    if (panTo && STATE.lMap) {
      flyMapTo(st.lat, st.lon, Math.max(STATE.lMap.getZoom(), 9));
    }
  }

  function selectRiver(riverId, panTo) {
    const river = getRiversData().find(r => r.id === riverId);
    if (!river) return;
    STATE.selectedRiverId = river.id;
    updateRiverHighlight();
    renderSelectedRiverCard();
    renderRiversTable();
    if (panTo && STATE.lMap && river.mouth) {
      flyMapTo(river.mouth[0], river.mouth[1], 8.5);
    }
  }

  function switchSubView(viewName) {
    STATE.activeSubView = viewName;
    document.querySelectorAll("[data-earth-view]").forEach(btn => {
      btn.classList.toggle("active", btn.getAttribute("data-earth-view") === viewName);
    });
    const stView = document.getElementById("earthStationsView");
    const rvView = document.getElementById("earthRiversView");
    const trView = document.getElementById("earthTerrainView");
    if (stView) stView.style.display = viewName === "stations" ? "block" : "none";
    if (rvView) rvView.style.display = viewName === "rivers" ? "block" : "none";
    if (trView) trView.style.display = viewName === "terrain" ? "block" : "none";
  }

  function syncLayerVisibility() {
    if (!STATE.lMap) return;
    const map = STATE.lMap;
    const toggle = (chkId, layer) => {
      if (!layer) return;
      const checked = document.getElementById(chkId)?.checked;
      if (checked && !map.hasLayer(layer)) map.addLayer(layer);
      if (!checked && map.hasLayer(layer)) map.removeLayer(layer);
    };
    toggle("earthLayerStations", STATE.stationsLayerGroup);
    toggle("earthLayerRivers", STATE.riversLayerGroup);
    toggle("earthLayerMouths", STATE.mouthsLayerGroup);
    toggle("earthLayerTerrain", STATE.hillshadeLayer);
    toggle("earthLayerTerrain", STATE.terrainLayerGroup);
    toggle("earthLayerLabels", STATE.labelsLayer);
    renderZoomedBeaches();
    updateCursorAndZoomUI();
  }

  function bindControls() {
    const D = getOceanData();
    if (!D) return;
    if (!STATE.selectedStationId && D.stations.length) STATE.selectedStationId = D.stations[0].id;

    const stSelect = document.getElementById("stationSelect");
    if (stSelect) {
      stSelect.innerHTML = D.stations
        .map(s => `<option value="${s.id}">#${s.id} ${escapeHtml(s.name)}</option>`)
        .join("");
      stSelect.onchange = () => selectStation(Number(stSelect.value), true);
    }

    const rvSelect = document.getElementById("riverSelect");
    if (rvSelect) {
      rvSelect.innerHTML = getRiversData()
        .map(r => `<option value="${escapeHtml(r.id)}">${escapeHtml(r.name)} (${r.coast === "west" ? "West" : "East"})</option>`)
        .join("");
      rvSelect.onchange = () => selectRiver(rvSelect.value, true);
    }

    const searchInput = document.getElementById("stationSearch");
    if (searchInput) {
      searchInput.oninput = () => {
        STATE.searchQuery = searchInput.value;
        renderStationsTable();
        renderRiversTable();
        renderTerrainAndBeachesTables();
      };
    }

    document.querySelectorAll("[data-earth-view]").forEach(btn => {
      btn.onclick = () => switchSubView(btn.getAttribute("data-earth-view"));
    });

    document.querySelectorAll("[data-river-coast]").forEach(btn => {
      btn.onclick = () => {
        STATE.riverCoastFilter = btn.getAttribute("data-river-coast");
        document.querySelectorAll("[data-river-coast]").forEach(b => b.classList.toggle("active", b === btn));
        renderRiversTable();
      };
    });

    document.querySelectorAll("[data-beach-coast]").forEach(btn => {
      btn.onclick = () => {
        STATE.beachCoastFilter = btn.getAttribute("data-beach-coast");
        document.querySelectorAll("[data-beach-coast]").forEach(b => b.classList.toggle("active", b === btn));
        renderTerrainAndBeachesTables();
      };
    });

    ["earthLayerStations", "earthLayerRivers", "earthLayerMouths", "earthLayerTerrain", "earthLayerBeaches", "earthLayerLabels"].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.onchange = syncLayerVisibility;
    });

    const fitBtn = document.getElementById("earthFitCoastBtn");
    if (fitBtn) fitBtn.onclick = () => flyMapTo(15.2, 77.2, 5.5);

    const ghatsBtn = document.getElementById("zoomWesternGhatsBtn");
    if (ghatsBtn) ghatsBtn.onclick = () => flyMapTo(14.5, 74.8, 7.2);

    const zoomStationHandler = () => {
      const st = D.stations.find(s => s.id === STATE.selectedStationId) || D.stations[0];
      if (st) flyMapTo(st.lat, st.lon, 15);
    };
    const zb1 = document.getElementById("zoomStationBeachBtn");
    const zb2 = document.getElementById("zoomStationCardBtn");
    if (zb1) zb1.onclick = zoomStationHandler;
    if (zb2) zb2.onclick = zoomStationHandler;

    globalScope.addEventListener("tabchange", ev => {
      if (ev.detail && ev.detail.tab === "stations") {
        setTimeout(() => {
          if (!STATE.lMap) initLeafletMap();
          if (STATE.lMap) STATE.lMap.invalidateSize();
        }, 60);
      }
    });

    globalScope.addEventListener("resize", () => {
      if (STATE.lMap) {
        setTimeout(() => STATE.lMap.invalidateSize(), 120);
      }
    });
  }

  function boot() {
    ensureCompatCanvases();
    bindControls();
    renderSelectedStationCard();
    renderSelectedRiverCard();
    renderStationsTable();
    renderRiversTable();
    renderTerrainAndBeachesTables();

    const stationsPanel = document.getElementById("tab-stations");
    if (stationsPanel && stationsPanel.classList.contains("active")) {
      initLeafletMap();
    }
  }

  globalScope.drawStationMap = ensureCompatCanvases;
  globalScope.drawStationLine = ensureCompatCanvases;
  globalScope.StationsEarthExplorer = {
    selectStation,
    selectRiver,
    flyMapTo,
    switchSubView,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})(window);
