/**
 * East Coast Interactive Earth, 38 Stations & Rivers Explorer
 * Satellite HD (Esri World Imagery, free up to Zoom 19) with 38 coastal stations
 * and 16 major East Coast rivers draining into the Bay of Bengal.
 */
(function (globalScope) {
  "use strict";

  let lMap = null;
  let satelliteLayer = null;
  let labelsLayer = null;
  let stationsLayerGroup = null;
  let riversLayerGroup = null;
  let mouthsLayerGroup = null;
  let leafletInitialized = false;

  let activeSubView = "stations"; // "stations" | "rivers"
  let selectedStationId = 1;
  let selectedRiverId = null;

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
  // Satellite HD Leaflet Map (Zero Key, Zoom 4-19)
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

    satelliteLayer = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      {
        maxZoom: 19,
        attribution: "Imagery © Esri, Maxar, Earthstar Geographics",
      }
    ).addTo(lMap);

    labelsLayer = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
      {
        maxZoom: 19,
        pane: "overlayPane",
      }
    );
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

    // 1. East Coast rivers (uniform river cyan; active clicked river highlighted)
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
    });

    // 2. 38 Coastal Stations (geographic markers, zero pH info)
    D.stations.forEach((st) => {
      const isSelected = st.id === selectedStationId;
      const near = getNearestRiverForStation(st);
      const sz = isSelected ? 18 : 12;
      const stIcon = L.divIcon({
        className: "station-map-pin",
        iconSize: [sz, sz],
        iconAnchor: [sz / 2, sz / 2],
        html: `<div style="width:${sz}px;height:${sz}px;border-radius:50%;background:${isSelected ? "#38bdf8" : "#f59e0b"};border:${isSelected ? "2.5px solid #ffffff" : "1.5px solid #0b1322"};box-shadow:0 1px 4px rgba(0,0,0,0.6);display:flex;align-items:center;justify-content:center;"><span style="width:4px;height:4px;border-radius:50%;background:#ffffff;"></span></div>`,
      });
      const marker = L.marker([st.lat, st.lon], {
        icon: stIcon,
        zIndexOffset: isSelected ? 800 : 400,
      });
      marker.bindTooltip(
        `<strong>#${st.id} ${st.name}</strong><br/><span style="opacity:.85">${st.lat.toFixed(3)}°N, ${st.lon.toFixed(3)}°E</span>` +
          (near ? `<br/><span style="opacity:.75">Near ${near.river.name} (${near.dist_km.toFixed(1)} km)</span>` : ""),
        { direction: "top", offset: [0, -6], className: "earth-leaflet-tip" }
      );
      marker.on("click", () => selectStation(st.id, true));
      marker.addTo(stationsLayerGroup);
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

    if (layersVisible.labels) {
      if (!lMap.hasLayer(labelsLayer)) lMap.addLayer(labelsLayer);
    } else if (labelsLayer && lMap.hasLayer(labelsLayer)) {
      lMap.removeLayer(labelsLayer);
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

    const geoEl = document.getElementById("stationGeoSummary");
    if (geoEl) {
      geoEl.textContent = `#${st.id} ${st.name} · ${st.lat.toFixed(4)}° N, ${st.lon.toFixed(4)}° E`;
    }

    const statsEl = document.getElementById("stationStats");
    if (statsEl) {
      statsEl.textContent = `${st.name} (${st.lat.toFixed(2)}°N, ${st.lon.toFixed(2)}°E)`;
    }

    const stEarthBtn = document.getElementById("openStationEarthBtn");
    if (stEarthBtn) {
      stEarthBtn.href = `https://earth.google.com/web/@${st.lat.toFixed(5)},${st.lon.toFixed(5)},15a,5000d,35y,0h,45t,0r`;
    }

    const nearEl = document.getElementById("stationNearbyRiver");
    const nearInfo = getNearestRiverForStation(st);
    if (nearEl && nearInfo) {
      nearEl.innerHTML = `Nearest River Mouth: <strong>${nearInfo.river.name}</strong> (${nearInfo.dist_km.toFixed(1)} km · ${nearInfo.river.estuary})`;
    }

    renderLeafletVectors();
    if (shouldFly) {
      switchSubView("stations");
      flyMapTo(st.lat, st.lon, 14);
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
          `<button type="button" class="lookup-chip" data-jump-station="${ns.id}" title="Zoom to ${ns.name}">${ns.name} (${ns.dist_km} km)</button>`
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
      <div style="font-size:0.68rem; font-weight:600; color:var(--text-dim); margin-bottom:4px;">NEAREST COASTAL STATIONS (CLICK TO ZOOM BEACH):</div>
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
  }

  // Compatibility helpers for preserved regression DOM elements
  function ensureCompatCanvases() {
    ["stationMapCanvas", "stationLineCanvas"].forEach((id) => {
      const c = document.getElementById(id);
      if (c && (c.width === 0 || c.height === 0)) {
        c.width = 16;
        c.height = 16;
      }
    });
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
        const near = getNearestRiverForStation(s);
        const tr = document.createElement("tr");
        tr.setAttribute("data-station-id", String(s.id));
        tr.style.cursor = "pointer";
        if (s.id === selectedStationId) tr.classList.add("is-selected");
        const nearLabel = near ? `${near.river.name.replace(/\s*\([^)]*\)/g, "").replace(" River", "")} (${near.dist_km.toFixed(0)} km)` : "—";
        tr.innerHTML = `<td>${s.id}</td><td><strong>${s.name}</strong></td><td class="mono-num">${s.lat.toFixed(3)}</td><td class="mono-num">${s.lon.toFixed(3)}</td><td>${nearLabel}</td>`;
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
        o.textContent = `${s.id}. ${s.name} (${s.lat.toFixed(2)}°N, ${s.lon.toFixed(2)}°E)`;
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
    ensureCompatCanvases();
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
    ensureCompatCanvases();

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

    const zoomFromHud = () => {
      const D = getOceanData();
      const st = D.stations.find((x) => x.id === selectedStationId);
      if (st) flyMapTo(st.lat, st.lon, 15);
    };
    const zoomStBtn = document.getElementById("zoomStationBeachBtn");
    if (zoomStBtn) zoomStBtn.addEventListener("click", zoomFromHud);
    const zoomCardBtn = document.getElementById("zoomStationCardBtn");
    if (zoomCardBtn) zoomCardBtn.addEventListener("click", zoomFromHud);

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
        }, 230);
      });
    }

    window.addEventListener("tabchange", (e) => {
      if (e && e.detail && e.detail.tab === "stations") {
        activateStationsTab();
      }
    });
    window.addEventListener("resize", () => {
      if (document.getElementById("tab-stations")?.classList.contains("active")) {
        if (lMap) lMap.invalidateSize();
      }
    });

    globalScope.drawStationMap = ensureCompatCanvases;
    globalScope.drawStationLine = ensureCompatCanvases;
    globalScope.StationsEarthExplorer = {
      selectStation,
      selectRiver,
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
