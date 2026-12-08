/**
 * East Coast Interactive Earth, 38 Stations & Rivers Explorer
 * Instant zero-key Satellite HD (Leaflet + Esri World Imagery) with optional
 * Google Maps Platform Satellite (2D) & Photorealistic 3D (<gmp-map-3d>) modes.
 */
(function (globalScope) {
  "use strict";

  const GMAPS_KEY_STORAGE = "ocean_atlas_gmaps_key";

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

  let activeBasemap = "satellite"; // "satellite" | "osm" | "dark" | "google2d" | "google3d"
  let activeSubView = "stations"; // "stations" | "rivers"
  let selectedStationId = 1;
  let selectedRiverId = null;

  const layersVisible = {
    stations: true,
    rivers: true,
    mouths: true,
    labels: true,
  };

  // Google Maps Platform runtime references
  let gmapsScriptLoadedKey = null;
  let gMap2D = null;
  let gMap2DOverlays = [];
  let gMap2DInfoWin = null;
  let gMap3DEl = null;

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

  function setStatusMessage(msg) {
    const el = document.getElementById("earthStatusBadge");
    if (!el) return;
    if (!msg) {
      el.style.display = "none";
      el.textContent = "";
    } else {
      el.style.display = "inline-flex";
      el.textContent = msg;
    }
  }

  // ---------------------------------------------------------------------------
  // Leaflet Satellite HD & Carto Explorer (Zero-Key Instant Default)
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
      osm: L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "© OpenStreetMap contributors",
      }),
      dark: L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
        maxZoom: 16,
        attribution: "Basemap © Esri, HERE, Garmin, OpenStreetMap",
      }),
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

    // 1. Draw East Coast river channels (casing + river cyan stroke)
    rivers.forEach((rv) => {
      const isSelected = rv.id === selectedRiverId;
      const group = L.layerGroup();
      rv.segments.forEach((seg) => {
        // Dark contrast casing so rivers stay readable on bright aerial beaches/deltas
        L.polyline(seg, {
          color: "#09111f",
          weight: isSelected ? 6 : 4,
          opacity: 0.72,
          lineCap: "round",
          lineJoin: "round",
        }).addTo(group);

        const mainLine = L.polyline(seg, {
          color: isSelected ? "#facc15" : "#38bdf8",
          weight: isSelected ? 3.5 : 2.2,
          opacity: isSelected ? 0.98 : 0.85,
          lineCap: "round",
          lineJoin: "round",
        }).addTo(group);

        mainLine.on("click", () => selectRiver(rv.id, true));
        mainLine.bindTooltip(`<strong>${rv.name}</strong><br/><span style="opacity:.8">${rv.estuary}</span>`, {
          sticky: true,
          className: "earth-leaflet-tip",
        });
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
      const mMarker = L.marker(rv.mouth, { icon: mouthIcon, zIndexOffset: isSelected ? 600 : 250 });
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

  // ---------------------------------------------------------------------------
  // Google Maps Platform (Maps JS API v=weekly & Photorealistic 3D Maps)
  // Zero keys hardcoded; optional user-supplied key stored in localStorage only.
  // ---------------------------------------------------------------------------
  function getStoredGoogleKey() {
    try {
      return (localStorage.getItem(GMAPS_KEY_STORAGE) || "").trim();
    } catch (_) {
      return "";
    }
  }

  function setStoredGoogleKey(key) {
    try {
      if (key) localStorage.setItem(GMAPS_KEY_STORAGE, key.trim());
      else localStorage.removeItem(GMAPS_KEY_STORAGE);
    } catch (_) {}
  }

  // Source: Google Maps Platform Code Assist
  function loadGoogleMapsBootstrap(apiKey) {
    if (gmapsScriptLoadedKey === apiKey && globalScope.google && globalScope.google.maps && globalScope.google.maps.importLibrary) {
      return Promise.resolve();
    }
    return new Promise((resolve, reject) => {
      // Remove stale bootstrap if key changed
      if (gmapsScriptLoadedKey && gmapsScriptLoadedKey !== apiKey) {
        gMap2D = null;
        gMap3DEl = null;
      }
      if (!globalScope.google || !globalScope.google.maps || !globalScope.google.maps.importLibrary) {
        ((g) => {
          var h, a, k, p = "The Google Maps JavaScript API", c = "google", l = "importLibrary", q = "__ib__", m = document, b = window;
          b = b[c] || (b[c] = {});
          var d = b.maps || (b.maps = {}), r = new Set(), e = new URLSearchParams();
          var u = () => h || (h = new Promise(async (f, n) => {
            await (a = m.createElement("script"));
            e.set("libraries", [...r] + "");
            for (k in g) e.set(k.replace(/[A-Z]/g, (t) => "_" + t[0].toLowerCase()), g[k]);
            e.set("callback", c + ".maps." + q);
            a.src = `https://maps.${c}apis.com/maps/api/js?` + e;
            d[q] = f;
            a.onerror = () => (h = n(Error(p + " could not load.")));
            m.head.append(a);
          }));
          d[l] ? console.warn(p + " only loads once.") : (d[l] = (f, ...n) => r.add(f) && u().then(() => d[l](f, ...n)));
        })({ key: apiKey, v: "weekly" });
      }
      gmapsScriptLoadedKey = apiKey;
      resolve();
    });
  }

  async function activateGoogle2D(apiKey) {
    const gDiv = document.getElementById("stationGoogleMap");
    if (!gDiv) return;
    setStatusMessage("Loading Google Maps Satellite (2D)...");
    try {
      await loadGoogleMapsBootstrap(apiKey);
      const { Map, Polyline, InfoWindow } = await globalScope.google.maps.importLibrary("maps");
      const { AdvancedMarkerElement, PinElement } = await globalScope.google.maps.importLibrary("marker");

      const centerTarget = getActiveTargetCoords();
      if (!gMap2D) {
        gMap2D = new Map(gDiv, {
          center: { lat: centerTarget.lat, lng: centerTarget.lng },
          zoom: centerTarget.zoom || 6,
          mapId: "DEMO_MAP_ID",
          mapTypeId: "hybrid",
          gestureHandling: "greedy",
          internalUsageAttributionIds: ["gmp_git_agentskills_v1"],
        });
        gMap2DInfoWin = new InfoWindow();
      } else {
        gMap2D.setCenter({ lat: centerTarget.lat, lng: centerTarget.lng });
      }

      renderGoogle2DOverlays(Polyline, AdvancedMarkerElement, PinElement);
      setStatusMessage("");
    } catch (err) {
      setStatusMessage("Google Maps failed to load — verify key or referrer restrictions. Reverted to Satellite HD.");
      switchBasemap("satellite");
    }
  }

  function renderGoogle2DOverlays(Polyline, AdvancedMarkerElement, PinElement) {
    if (!gMap2D) return;
    gMap2DOverlays.forEach((ov) => {
      if (typeof ov.setMap === "function") ov.setMap(null);
      else if ("map" in ov) ov.map = null;
    });
    gMap2DOverlays = [];

    const rivers = getRiversData();
    const D = getOceanData();

    if (layersVisible.rivers) {
      rivers.forEach((rv) => {
        const isSel = rv.id === selectedRiverId;
        rv.segments.forEach((seg) => {
          const line = new Polyline({
            path: seg.map(([lt, ln]) => ({ lat: lt, lng: ln })),
            geodesic: true,
            strokeColor: isSel ? "#facc15" : "#38bdf8",
            strokeOpacity: isSel ? 0.98 : 0.88,
            strokeWeight: isSel ? 4 : 2.5,
          });
          line.setMap(gMap2D);
          line.addListener("click", () => selectRiver(rv.id, true));
          gMap2DOverlays.push(line);
        });
      });
    }

    if (layersVisible.mouths && AdvancedMarkerElement && PinElement) {
      rivers.forEach((rv) => {
        const isSel = rv.id === selectedRiverId;
        const pin = new PinElement({
          background: isSel ? "#facc15" : "#0ea5e9",
          borderColor: "#09111f",
          glyphColor: "#ffffff",
          scale: isSel ? 1.05 : 0.8,
        });
        const marker = new AdvancedMarkerElement({
          map: gMap2D,
          position: { lat: rv.mouth[0], lng: rv.mouth[1] },
          title: `${rv.name} Mouth`,
          content: pin,
        });
        marker.addListener("click", () => {
          selectRiver(rv.id, true);
          if (gMap2DInfoWin) {
            gMap2DInfoWin.setContent(`<div style="color:#0f172a"><strong>${rv.name}</strong><br/>${rv.estuary}</div>`);
            gMap2DInfoWin.open({ anchor: marker, map: gMap2D });
          }
        });
        gMap2DOverlays.push(marker);
      });
    }

    if (layersVisible.stations && AdvancedMarkerElement && PinElement) {
      D.stations.forEach((st) => {
        const isSel = st.id === selectedStationId;
        const pin = new PinElement({
          background: phColor(st.mean_ph),
          borderColor: isSel ? "#ffffff" : "#0b1322",
          glyphColor: "#0b1322",
          glyphText: isSel ? String(st.id) : "",
          scale: isSel ? 1.15 : 0.78,
        });
        const marker = new AdvancedMarkerElement({
          map: gMap2D,
          position: { lat: st.lat, lng: st.lon },
          title: `${st.name} (pH ${st.mean_ph.toFixed(4)})`,
          content: pin,
        });
        marker.addListener("click", () => {
          selectStation(st.id, true);
          if (gMap2DInfoWin) {
            gMap2DInfoWin.setContent(
              `<div style="color:#0f172a"><strong>#${st.id} ${st.name}</strong><br/>Mean pH: ${st.mean_ph.toFixed(4)}</div>`
            );
            gMap2DInfoWin.open({ anchor: marker, map: gMap2D });
          }
        });
        gMap2DOverlays.push(marker);
      });
    }
  }

  async function activateGoogle3D(apiKey) {
    const host = document.getElementById("stationGoogle3DHost");
    if (!host) return;
    // CF3 guard: Photorealistic 3D requires WebGL2
    const testCanvas = document.createElement("canvas");
    const hasWebGL2 = Boolean(testCanvas.getContext("webgl2"));
    if (!hasWebGL2) {
      setStatusMessage("WebGL2 is unavailable in this browser; using Satellite HD.");
      switchBasemap("satellite");
      return;
    }

    setStatusMessage("Loading Photorealistic 3D Earth (<gmp-map-3d>)...");
    try {
      await loadGoogleMapsBootstrap(apiKey);
      const maps3d = await globalScope.google.maps.importLibrary("maps3d");
      const target = getActiveTargetCoords();

      if (!gMap3DEl) {
        host.innerHTML = "";
        const { Map3DElement, MapMode } = maps3d;
        gMap3DEl = new Map3DElement({
          center: { lat: target.lat, lng: target.lng, altitude: 0 },
          range: 18000,
          tilt: 60,
          heading: 0,
        });
        gMap3DEl.mode = (MapMode && MapMode.HYBRID) || "HYBRID";
        gMap3DEl.setAttribute("internal-usage-attribution-ids", "gmp_git_agentskills_v1");
        gMap3DEl.style.width = "100%";
        gMap3DEl.style.height = "100%";
        gMap3DEl.style.display = "block";
        host.appendChild(gMap3DEl);
      } else {
        gMap3DEl.center = { lat: target.lat, lng: target.lng, altitude: 0 };
        gMap3DEl.range = 12000;
      }
      setStatusMessage("");
    } catch (err) {
      setStatusMessage("Google 3D Maps failed to load — reverted to Satellite HD.");
      switchBasemap("satellite");
    }
  }

  function getActiveTargetCoords() {
    if (activeSubView === "rivers" && selectedRiverId) {
      const rv = getRiversData().find((r) => r.id === selectedRiverId);
      if (rv) return { lat: rv.mouth[0], lng: rv.mouth[1], zoom: 12 };
    }
    const D = getOceanData();
    const st = D.stations.find((s) => s.id === selectedStationId) || D.stations[0];
    if (st) return { lat: st.lat, lng: st.lon, zoom: 12 };
    return { lat: 14.8, lng: 82.6, zoom: 6 };
  }

  // ---------------------------------------------------------------------------
  // Basemap Switcher (Esri Satellite / OSM / Dark Carto / Google 2D / Google 3D)
  // ---------------------------------------------------------------------------
  function switchBasemap(mode) {
    if (mode === "google2d" || mode === "google3d") {
      const key = getStoredGoogleKey();
      if (!key) {
        openGoogleKeyModal(mode);
        return;
      }
    }

    activeBasemap = mode;
    document.querySelectorAll("[data-earth-basemap]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-earth-basemap") === mode);
    });

    const leafletEl = document.getElementById("stationLeafletMap");
    const g2El = document.getElementById("stationGoogleMap");
    const g3El = document.getElementById("stationGoogle3DHost");

    if (mode === "google2d") {
      if (leafletEl) leafletEl.style.display = "none";
      if (g3El) g3El.style.display = "none";
      if (g2El) g2El.style.display = "block";
      activateGoogle2D(getStoredGoogleKey());
      return;
    }

    if (mode === "google3d") {
      if (leafletEl) leafletEl.style.display = "none";
      if (g2El) g2El.style.display = "none";
      if (g3El) g3El.style.display = "block";
      activateGoogle3D(getStoredGoogleKey());
      return;
    }

    // Leaflet modes
    setStatusMessage("");
    if (g2El) g2El.style.display = "none";
    if (g3El) g3El.style.display = "none";
    if (leafletEl) leafletEl.style.display = "block";
    if (!leafletInitialized) initLeafletMap();
    if (lMap) {
      Object.values(baseLayers).forEach((ly) => {
        if (lMap.hasLayer(ly)) lMap.removeLayer(ly);
      });
      if (baseLayers[mode]) baseLayers[mode].addTo(lMap);
      syncLayerVisibility();
      setTimeout(() => lMap.invalidateSize(), 60);
    }
  }

  // ---------------------------------------------------------------------------
  // Google Maps Key Modal
  // ---------------------------------------------------------------------------
  let pendingGoogleMode = "google2d";

  function openGoogleKeyModal(requestedMode) {
    pendingGoogleMode = requestedMode || "google2d";
    const modal = document.getElementById("gmapsKeyModal");
    const input = document.getElementById("gmapsKeyInput");
    if (input) input.value = getStoredGoogleKey();
    if (modal) modal.style.display = "flex";
  }

  function closeGoogleKeyModal() {
    const modal = document.getElementById("gmapsKeyModal");
    if (modal) modal.style.display = "none";
  }

  // ---------------------------------------------------------------------------
  // Station & River Selection + Fly-To Camera
  // ---------------------------------------------------------------------------
  function flyMapTo(lat, lng, zoom) {
    updateGoogleEarthLink(lat, lng, zoom >= 14 ? 4000 : 18000);
    updateCursorReadout(lat, lng, zoom);
    if (activeBasemap === "google2d" && gMap2D) {
      gMap2D.panTo({ lat, lng });
      gMap2D.setZoom(zoom);
    } else if (activeBasemap === "google3d" && gMap3DEl) {
      gMap3DEl.center = { lat, lng, altitude: 0 };
      gMap3DEl.range = zoom >= 14 ? 4500 : 16000;
    } else if (lMap) {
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

    // Update active row highlighting
    document.querySelectorAll("#stationTableBody tr[data-station-id]").forEach((tr) => {
      tr.classList.toggle("is-selected", Number(tr.getAttribute("data-station-id")) === st.id);
    });

    // Update nearest river badge for station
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

    // South -> North left-to-right (8°N Tamil Nadu -> 22°N Bengal)
    const xOfLat = (lat) => pad.l + ((lat - minLat) / (maxLat - minLat)) * cw;
    const yOfPh = (ph) => pad.t + ch - ((ph - minPh) / (maxPh - minPh)) * ch;

    ctx.clearRect(0, 0, cssW, cssH);
    ctx.font = "10px Fira Code, monospace";

    // Horizontal grid lines (pH)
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

    // Latitude labels
    [8, 12, 16, 20].forEach((lt) => {
      const x = xOfLat(lt);
      ctx.fillStyle = cMuted;
      ctx.textAlign = "center";
      ctx.fillText(`${lt}°N`, x, cssH - 6);
    });

    // River mouth vertical ticks along bottom axis
    rivers.forEach((rv) => {
      if (rv.mouth[0] < minLat || rv.mouth[0] > maxLat) return;
      const x = xOfLat(rv.mouth[0]);
      ctx.strokeStyle = rv.id === selectedRiverId ? "#facc15" : "rgba(56, 189, 248, 0.45)";
      ctx.lineWidth = rv.id === selectedRiverId ? 1.8 : 1;
      ctx.beginPath();
      ctx.moveTo(x, pad.t + ch - 5);
      ctx.lineTo(x, pad.t + ch + 2);
      ctx.stroke();
    });

    // Connect stations sorted by latitude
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

    // Draw station dots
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

    // Subtle area fill + line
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
        if (r.id === selectedRiverId) tr.classList.add("is-selected");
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

    if (!selectedRiverId && rivers.length) {
      selectedRiverId = "mahanadi";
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
      const initRv = rivers.find((r) => r.id === selectedRiverId) || rivers[0];
      renderRiverDetailCard(initRv);
    }
    selectStation(1, false);

    // Unified search across Stations & Rivers
    const searchEl = document.getElementById("stationSearch");
    if (searchEl) {
      searchEl.addEventListener("input", (e) => {
        const val = e.target.value;
        renderStationsTable(val);
        renderRiversTable(val);
      });
    }

    // Sub-view switcher (Stations vs East Rivers)
    document.querySelectorAll("[data-earth-view]").forEach((btn) => {
      btn.addEventListener("click", () => switchSubView(btn.getAttribute("data-earth-view")));
    });

    // Basemap buttons
    document.querySelectorAll("[data-earth-basemap]").forEach((btn) => {
      btn.addEventListener("click", () => switchBasemap(btn.getAttribute("data-earth-basemap")));
    });

    // Layer checkboxes
    const bindLayerToggle = (id, key) => {
      const cb = document.getElementById(id);
      if (!cb) return;
      cb.checked = layersVisible[key];
      cb.addEventListener("change", () => {
        layersVisible[key] = Boolean(cb.checked);
        syncLayerVisibility();
        if (activeBasemap === "google2d" && gMap2D && globalScope.google?.maps) {
          activateGoogle2D(getStoredGoogleKey());
        }
      });
    };
    bindLayerToggle("earthLayerStations", "stations");
    bindLayerToggle("earthLayerRivers", "rivers");
    bindLayerToggle("earthLayerMouths", "mouths");
    bindLayerToggle("earthLayerLabels", "labels");

    // Quick zoom buttons
    const fitBtn = document.getElementById("earthFitCoastBtn");
    if (fitBtn) {
      fitBtn.addEventListener("click", () => {
        if (activeBasemap === "google2d" && gMap2D) {
          gMap2D.setCenter({ lat: 14.8, lng: 82.6 });
          gMap2D.setZoom(6);
        } else if (activeBasemap === "google3d" && gMap3DEl) {
          gMap3DEl.center = { lat: 14.8, lng: 82.6, altitude: 0 };
          gMap3DEl.range = 1600000;
        } else if (lMap) {
          lMap.flyTo([14.8, 82.6], 6, { duration: 0.75 });
        }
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

    // Drawer collapse toggle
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

    // Google Maps API Key modal bindings
    const keyBtn = document.getElementById("earthGoogleKeyBtn");
    if (keyBtn) keyBtn.addEventListener("click", () => openGoogleKeyModal(activeBasemap === "google3d" ? "google3d" : "google2d"));

    const closeModalBtn = document.getElementById("gmapsKeyCancelBtn");
    if (closeModalBtn) closeModalBtn.addEventListener("click", closeGoogleKeyModal);

    const clearKeyBtn = document.getElementById("gmapsKeyClearBtn");
    if (clearKeyBtn) {
      clearKeyBtn.addEventListener("click", () => {
        setStoredGoogleKey("");
        const inp = document.getElementById("gmapsKeyInput");
        if (inp) inp.value = "";
        closeGoogleKeyModal();
        switchBasemap("satellite");
      });
    }

    const saveKeyBtn = document.getElementById("gmapsKeySaveBtn");
    if (saveKeyBtn) {
      saveKeyBtn.addEventListener("click", () => {
        const inp = document.getElementById("gmapsKeyInput");
        const val = inp ? inp.value.trim() : "";
        if (!val) return;
        setStoredGoogleKey(val);
        closeGoogleKeyModal();
        switchBasemap(pendingGoogleMode || "google2d");
      });
    }

    // Listen to tabchange, themechange, resize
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

    // Expose safe global hooks so legacy calls to drawStationMap()/drawStationLine() work seamlessly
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
