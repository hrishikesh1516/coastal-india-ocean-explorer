/**
 * Coastal India Ocean Explorer — Client-Side Gridded Lat/Lon Lookup Engine
 * Pure vanilla JS, zero external dependencies.
 * Exposes window.CoastalLookup and window.CoastalLookupMapState.
 */
(function (globalScope) {
  "use strict";

  const EARTH_RADIUS_KM = 6371.0;
  const DEG_TO_RAD = Math.PI / 180.0;
  const HALF_DEG_TO_RAD = 0.5 * DEG_TO_RAD;
  const STRICT_NUM_RE = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/;

  // Extracted from CMEMS phy_0083 (1/12 deg) ocean/land mask via marching-squares + 0.03 deg simplification.
  // Verified: 0/12 presets and 0/38 East Coast stations misclassified as land.
  const INDIA_COAST_POLY = [
    [77.333,8.125],[76.708,8.75],[76.708,8.833],[76.542,9.0],[76.458,9.25],[76.375,9.333],[76.375,9.5],[76.292,9.583],
    [76.292,9.917],[76.208,10.0],[76.208,10.167],[76.125,10.25],[76.125,10.417],[75.958,10.667],[75.958,10.833],
    [75.875,10.917],[75.875,11.083],[75.792,11.167],[75.792,11.333],[75.625,11.5],[75.542,11.75],[75.208,12.083],
    [75.208,12.167],[75.042,12.417],[74.958,12.667],[74.875,12.75],[74.875,12.917],[74.792,13.0],[74.792,13.333],
    [74.708,13.417],[74.708,13.667],[74.625,13.75],[74.625,13.917],[74.542,14.0],[74.542,14.167],[74.458,14.25],
    [74.458,14.417],[74.375,14.5],[74.375,14.583],[74.125,14.833],[74.125,14.917],[73.958,15.167],[73.958,15.333],
    [73.792,15.5],[73.792,15.667],[73.708,15.75],[73.708,15.833],[73.583,15.875],[73.458,16.0],[73.458,16.25],
    [73.375,16.333],[73.375,16.667],[73.292,16.75],[73.292,17.25],[73.208,17.333],[73.208,17.583],[73.125,17.667],
    [73.125,17.833],[73.042,17.917],[73.042,18.083],[72.875,18.333],[72.875,18.667],[72.792,18.75],[72.875,18.833],
    [72.875,19.167],[72.792,19.25],[72.792,19.5],[72.708,19.583],[72.708,20.083],[72.792,20.167],[72.792,20.333],
    [72.875,20.417],[72.875,20.917],[72.75,21.125],[72.625,21.167],[72.625,21.5],[72.708,21.583],[72.708,21.667],
    [72.542,21.75],[72.625,21.833],[72.625,21.917],[72.542,22.0],[72.542,22.25],[72.5,22.292],[72.333,22.292],
    [72.292,22.25],[72.292,22.083],[72.208,22.0],[72.208,21.5],[72.125,21.417],[72.125,21.333],[71.917,21.125],
    [71.833,21.125],[71.75,21.042],[71.5,20.958],[71.417,20.875],[71.333,20.875],[71.25,20.792],[71.083,20.792],
    [71.0,20.708],[70.75,20.708],[70.667,20.792],[70.417,20.875],[69.583,21.708],[69.5,21.708],[68.958,22.25],
    [68.958,22.333],[69.083,22.458],[69.167,22.458],[69.25,22.292],[69.333,22.292],[69.417,22.375],[69.667,22.375],
    [69.75,22.458],[69.833,22.458],[69.917,22.625],[70.25,22.625],[70.375,22.75],[70.375,22.917],[70.333,22.958],
    [70.083,22.958],[70.0,22.875],[69.833,22.875],[69.667,22.708],[69.583,22.792],[69.333,22.792],[69.25,22.875],
    [69.0,22.958],[68.542,23.333],[68.542,23.417],[68.458,23.5],[68.542,23.583],[68.5,23.708],[68.417,23.708],
    [68.375,23.583],[68.25,23.542],[68.208,23.667],[68.0,23.792],[67.667,23.792],[67.375,24.083],[67.375,24.167],
    [67.292,24.25],[67.292,24.5],[67.208,24.583],[67.208,24.75],[67.0,24.875],[66.75,24.875],[66.708,25.0],
    [90.0,25.0],[90.0,22.042],[89.875,22.0],[89.875,21.833],[89.833,21.792],[89.75,21.792],[89.667,21.708],
    [89.083,21.708],[89.0,21.625],[88.917,21.708],[88.833,21.708],[88.75,21.625],[88.667,21.792],[88.5,21.792],
    [88.458,21.75],[88.5,21.708],[88.625,21.667],[88.5,21.542],[88.417,21.625],[88.25,21.625],[88.208,21.667],
    [88.208,22.0],[88.083,22.042],[88.042,21.917],[87.833,21.708],[87.5,21.708],[87.417,21.625],[87.167,21.625],
    [87.083,21.542],[87.0,21.542],[86.958,21.417],[86.792,21.25],[86.792,21.083],[86.958,20.833],[86.958,20.667],
    [86.708,20.583],[86.708,20.333],[86.542,20.25],[86.333,19.958],[86.25,19.958],[86.167,19.875],[85.917,19.875],
    [85.833,19.792],[85.667,19.792],[85.417,19.625],[85.333,19.625],[85.0,19.292],[84.833,19.292],[84.542,18.917],
    [84.542,18.833],[84.125,18.417],[84.083,18.292],[83.833,18.208],[83.667,18.042],[83.583,18.042],[83.083,17.542],
    [83.0,17.542],[82.917,17.458],[82.833,17.458],[82.75,17.375],[82.5,17.292],[82.292,17.083],[82.292,16.917],
    [82.375,16.833],[82.375,16.75],[82.167,16.458],[82.0,16.458],[81.75,16.292],[81.667,16.292],[81.583,16.375],
    [81.333,16.375],[81.208,16.25],[81.125,16.0],[80.917,15.792],[80.833,15.792],[80.75,15.875],[80.417,15.875],
    [80.208,15.75],[80.208,15.583],[80.042,15.333],[80.042,14.75],[80.125,14.667],[80.125,13.917],[80.208,13.833],
    [80.208,13.5],[80.292,13.417],[80.292,13.167],[80.208,13.083],[80.208,12.667],[80.042,12.417],[79.958,12.167],
    [79.792,12.0],[79.792,11.75],[79.708,11.667],[79.708,11.5],[79.792,11.417],[79.792,10.417],[79.875,10.333],
    [79.833,10.292],[79.333,10.292],[79.208,10.167],[79.208,10.0],[79.125,9.917],[79.125,9.833],[78.958,9.667],
    [78.875,9.417],[78.917,9.375],[79.25,9.375],[79.292,9.333],[79.25,9.292],[78.75,9.292],[78.667,9.208],
    [78.5,9.208],[78.417,9.125],[78.333,9.125],[78.125,8.917],[78.125,8.5],[78.0,8.375],[77.917,8.375],
    [77.75,8.208],[77.667,8.208],[77.583,8.125]
  ];

  const SRI_LANKA_POLY = [
    [80.417,5.958],[80.25,6.042],[80.125,6.167],[80.125,6.25],[80.042,6.333],[80.042,6.5],[79.958,6.583],
    [79.958,6.75],[79.875,6.833],[79.875,7.583],[79.792,7.667],[79.792,8.0],[79.708,8.083],[79.708,8.25],
    [79.875,8.333],[79.875,8.5],[79.958,8.583],[79.958,9.083],[79.917,9.125],[79.5,9.125],[79.458,9.167],
    [79.5,9.208],[80.083,9.208],[80.125,9.25],[80.125,9.583],[79.958,9.667],[80.0,9.792],[80.167,9.792],
    [80.333,9.625],[80.417,9.625],[80.667,9.375],[80.792,9.333],[80.875,9.083],[81.042,8.917],[81.042,8.833],
    [81.375,8.417],[81.375,8.25],[81.458,8.167],[81.542,7.917],[81.708,7.75],[81.792,7.5],[81.875,7.417],
    [81.875,7.0],[81.792,6.917],[81.792,6.667],[81.417,6.292],[81.333,6.292],[81.083,6.125],[80.833,6.125],[80.667,5.958]
  ];

  // =========================================================================
  // 1. Pure Exported Helper Functions (window.CoastalLookup)
  // =========================================================================

  function parseStrictCoord(raw, label) {
    if (typeof raw === "number") {
      if (!Number.isFinite(raw)) {
        return { ok: false, val: null, error: `${label} must be a finite number.` };
      }
      return { ok: true, val: raw, error: null };
    }
    if (typeof raw === "string") {
      const s = raw.trim();
      if (!s) {
        return { ok: false, val: null, error: `${label} is required.` };
      }
      if (!STRICT_NUM_RE.test(s)) {
        return { ok: false, val: null, error: `${label} ("${s}") must be a plain decimal number.` };
      }
      const n = Number(s);
      if (!Number.isFinite(n)) {
        return { ok: false, val: null, error: `${label} must be finite.` };
      }
      return { ok: true, val: n, error: null };
    }
    return { ok: false, val: null, error: `${label} must be a numeric value or decimal string.` };
  }

  function validateCoords(latInput, lonInput) {
    const pLat = parseStrictCoord(latInput, "Latitude");
    if (!pLat.ok) {
      return { ok: false, lat: null, lon: null, error: pLat.error };
    }
    const pLon = parseStrictCoord(lonInput, "Longitude");
    if (!pLon.ok) {
      return { ok: false, lat: null, lon: null, error: pLon.error };
    }
    const lat = pLat.val;
    const lon = pLon.val;
    if (lat < -90 || lat > 90) {
      return { ok: false, lat: null, lon: null, error: `Latitude (${lat}) must be within [-90, 90].` };
    }
    if (lon < -180 || lon > 180) {
      return { ok: false, lat: null, lon: null, error: `Longitude (${lon}) must be within [-180, 180].` };
    }
    return { ok: true, lat, lon, error: null };
  }

  function haversineKm(lat1, lon1, lat2, lon2) {
    const p1 = lat1 * DEG_TO_RAD;
    const p2 = lat2 * DEG_TO_RAD;
    const dp = (lat2 - lat1) * DEG_TO_RAD;
    const dl = (lon2 - lon1) * DEG_TO_RAD;
    const sp = Math.sin(dp * 0.5);
    const sl = Math.sin(dl * 0.5);
    let a = sp * sp + Math.cos(p1) * Math.cos(p2) * sl * sl;
    if (a > 1) a = 1;
    else if (a < 0) a = 0;
    return 2.0 * EARTH_RADIUS_KM * Math.asin(Math.sqrt(a));
  }

  const gridTypedCache = typeof WeakMap !== "undefined" ? new WeakMap() : null;

  function getPreparedGrid(gridCoords) {
    if (gridTypedCache) {
      const cached = gridTypedCache.get(gridCoords);
      if (cached && cached.n === gridCoords.lats.length) {
        return cached;
      }
    }
    const lats = gridCoords.lats;
    const lons = gridCoords.lons;
    const n = lats.length;
    const latArr = new Float64Array(n);
    const cosLat = new Float64Array(n);
    const lonRad = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      const la = lats[i];
      latArr[i] = la;
      const c = Math.cos(la * DEG_TO_RAD);
      cosLat[i] = c < 0 ? 0 : c;
      lonRad[i] = lons[i] * DEG_TO_RAD;
    }
    const prepared = { n, latArr, cosLat, lonRad };
    if (gridTypedCache) {
      gridTypedCache.set(gridCoords, prepared);
    }
    return prepared;
  }

  function findNearestIndex(lat, lon, gridCoords) {
    if (
      !gridCoords ||
      !Array.isArray(gridCoords.lats) ||
      !Array.isArray(gridCoords.lons) ||
      gridCoords.lats.length === 0 ||
      gridCoords.lats.length !== gridCoords.lons.length
    ) {
      throw new Error("Invalid gridCoords passed to findNearestIndex.");
    }
    const { n, latArr, cosLat, lonRad } = getPreparedGrid(gridCoords);
    const lam1 = lon * DEG_TO_RAD;
    let cosP1 = Math.cos(lat * DEG_TO_RAD);
    if (cosP1 < 0) cosP1 = 0;

    let bestIdx = 0;
    let bestA = Infinity;

    for (let i = 0; i < n; i++) {
      const sp = Math.sin((latArr[i] - lat) * HALF_DEG_TO_RAD);
      const sp2 = sp * sp;
      if (sp2 >= bestA) continue;
      const sl = Math.sin((lonRad[i] - lam1) * 0.5);
      const a = sp2 + cosP1 * cosLat[i] * sl * sl;
      if (a < bestA) {
        bestA = a;
        bestIdx = i;
      }
    }

    const snapLat = gridCoords.lats[bestIdx];
    const snapLon = gridCoords.lons[bestIdx];
    const distanceKm = haversineKm(lat, lon, snapLat, snapLon);
    const tileKey = Array.isArray(gridCoords.tiles) ? String(gridCoords.tiles[bestIdx]) : "";

    return {
      index: bestIdx,
      lat: snapLat,
      lon: snapLon,
      distanceKm,
      tileKey,
    };
  }

  function computeCompleteRangeMean(values, years) {
    if (!Array.isArray(values) || values.length === 0) {
      return {
        mean: null,
        validCount: 0,
        totalYears: 0,
        startYear: null,
        endYear: null,
        min: null,
        max: null,
      };
    }
    const totalYears = values.length;
    let sum = 0;
    let validCount = 0;
    let min = Infinity;
    let max = -Infinity;
    let startYear = null;
    let endYear = null;

    for (let i = 0; i < totalYears; i++) {
      const v = values[i];
      if (v !== null && v !== undefined && typeof v === "number" && Number.isFinite(v)) {
        sum += v;
        validCount += 1;
        if (v < min) min = v;
        if (v > max) max = v;
        const yr = Array.isArray(years) && i < years.length ? years[i] : null;
        if (yr !== null && yr !== undefined) {
          if (startYear === null) startYear = yr;
          endYear = yr;
        }
      }
    }

    if (validCount === 0) {
      return {
        mean: null,
        validCount: 0,
        totalYears,
        startYear: null,
        endYear: null,
        min: null,
        max: null,
      };
    }

    return {
      mean: sum / validCount,
      validCount,
      totalYears,
      startYear,
      endYear,
      min,
      max,
    };
  }

  function getSingleYearValue(values, years, targetYear) {
    const hasYears = Array.isArray(years) && years.length > 0;
    const startYear = hasYears ? years[0] : null;
    const endYear = hasYears ? years[years.length - 1] : null;
    const yr = Number(targetYear);
    const idx = hasYears && Number.isFinite(yr) ? years.indexOf(yr) : -1;
    const raw = idx >= 0 && Array.isArray(values) && idx < values.length ? values[idx] : null;
    const available = raw !== null && raw !== undefined && typeof raw === "number" && Number.isFinite(raw);
    return {
      value: available ? raw : null,
      available,
      startYear,
      endYear,
    };
  }

  function formatCoordPair(lat, lon) {
    const latHem = lat >= 0 ? "N" : "S";
    const lonHem = lon >= 0 ? "E" : "W";
    return `${Math.abs(lat).toFixed(4)}° ${latHem}, ${Math.abs(lon).toFixed(4)}° ${lonHem}`;
  }

  function formatDistanceKm(dist) {
    return `${dist.toFixed(2)} km`;
  }

  function classifyMatch(lat, lon, distanceKm, region) {
    if (distanceKm < 0.01) {
      return "Exact Grid Hit";
    }
    const r = region || { lat_min: 5.0, lat_max: 25.0, lon_min: 65.0, lon_max: 90.0 };
    const outOfBounds = lat < r.lat_min || lat > r.lat_max || lon < r.lon_min || lon > r.lon_max;
    if (outOfBounds || distanceKm > 25.0) {
      return "Snapped (Inland / Out-of-Bounds)";
    }
    return "Snapped (Off-Grid / Coastal)";
  }

  // Export pure API immediately (works in both browser and Node)
  const CoastalLookupAPI = {
    validateCoords,
    haversineKm,
    findNearestIndex,
    computeCompleteRangeMean,
    getSingleYearValue,
    formatCoordPair,
    formatDistanceKm,
    classifyMatch,
  };

  globalScope.CoastalLookup = CoastalLookupAPI;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = CoastalLookupAPI;
  }

  // Stop here when imported inside Node.js without a DOM
  if (typeof document === "undefined" || typeof window === "undefined") {
    return;
  }

  // =========================================================================
  // 2. Browser Data Loader, Cache & Concurrency Controller
  // =========================================================================

  let manifestPromise = null;
  let manifestData = null;
  const coordsPromises = Object.create(null);
  const coordsData = Object.create(null);
  const tilePromises = Object.create(null);
  let heatmapGridPromise = null;
  let heatmapGridData = null;
  const heatmapPromises = Object.create(null);
  const heatmapCache = Object.create(null);
  let offscreenHeatmap = null;

  let querySeq = 0;
  let initialized = false;
  let initialQueryStarted = false;

  const uiState = {
    mode: "mean", // "mean" | "single"
    year: 2025,
    activeSparkParam: "temperature",
    activeHeatmapParam: "temperature",
    activeCategory: "ALL",
    lastResult: null,
    showGrid: false,
    showHeatmap: true,
    showLabels: true,
    showTerrain: true,
    showRivers: true,
    showBeaches: true,
  };

  let lLookupMap = null;
  let lLookupLabelsLayer = null;
  let lLookupHillshadeLayer = null;
  let lLookupTerrainGroup = null;
  let lLookupRiversGroup = null;
  let lLookupBeachesGroup = null;

  function beachStyleForCat(cat) {
    const map = {
      sand: { color: "#fbbf24", fill: "#fbbf24" },
      dissipative: { color: "#fde047", fill: "#facc15" },
      black_sand: { color: "#cbd5e1", fill: "#334155" },
      rocky: { color: "#fca5a5", fill: "#ef4444" },
      shingle: { color: "#fdba74", fill: "#f97316" },
      mudflat: { color: "#c4b5fd", fill: "#8b5cf6" },
      spit: { color: "#7dd3fc", fill: "#0ea5e9" },
      coral: { color: "#5eead4", fill: "#14b8a6" },
      untagged: { color: "#e2e8f0", fill: "#64748b" },
    };
    return map[cat] || map.untagged;
  }

  function renderLookupGeographicOverlays() {
    if (!lLookupMap || typeof globalScope.L === "undefined") return;
    const L = globalScope.L;

    if (lLookupTerrainGroup) {
      lLookupTerrainGroup.clearLayers();
      const terrain = globalScope.WEST_TERRAIN || { regions: [], peaks: [] };
      (terrain.regions || []).forEach((reg) => {
        (reg.rings || []).forEach((ring) => {
          L.polygon(ring, {
            color: "#f59e0b",
            weight: 1.4,
            dashArray: "5 4",
            fillColor: "#f59e0b",
            fillOpacity: 0.08,
            interactive: false,
          }).addTo(lLookupTerrainGroup);
        });
      });
      (terrain.peaks || []).forEach((pk) => {
        const icon = L.divIcon({
          className: "terrain-peak-pin",
          iconSize: [13, 13],
          iconAnchor: [6.5, 6.5],
          html: `<svg width="13" height="13" viewBox="0 0 14 14"><polygon points="7,1 13,12 1,12" fill="#f59e0b" stroke="#09111f" stroke-width="1.3"/></svg>`,
        });
        L.marker([pk.lat, pk.lon], { icon, interactive: false }).addTo(lLookupTerrainGroup);
      });
    }

    if (lLookupRiversGroup) {
      lLookupRiversGroup.clearLayers();
      const rivers = (globalScope.COASTAL_RIVERS && globalScope.COASTAL_RIVERS.rivers)
        || (globalScope.EAST_COAST_RIVERS && globalScope.EAST_COAST_RIVERS.rivers)
        || [];
      rivers.forEach((river) => {
        const isWest = river.coast === "west";
        const mainCol = isWest ? "#34d399" : "#38bdf8";
        const mouthCol = isWest ? "#10b981" : "#0ea5e9";
        (river.segments || []).forEach((seg) => {
          if (!seg || seg.length < 2) return;
          L.polyline(seg, { color: "#09111f", weight: 3.6, opacity: 0.72, interactive: false }).addTo(lLookupRiversGroup);
          L.polyline(seg, { color: mainCol, weight: 2.0, opacity: 0.88, interactive: false }).addTo(lLookupRiversGroup);
        });
        if (river.mouth && river.mouth.length === 2) {
          const diamond = L.divIcon({
            className: "river-mouth-pin",
            iconSize: [11, 11],
            iconAnchor: [5.5, 5.5],
            html: `<svg width="11" height="11" viewBox="0 0 14 14"><polygon points="7,1 13,7 7,13 1,7" fill="${mouthCol}" stroke="#ffffff" stroke-width="1.5"/></svg>`,
          });
          L.marker(river.mouth, { icon: diamond, interactive: false }).addTo(lLookupRiversGroup);
        }
      });
    }
  }

  function syncLookupBeachesForZoom(lZoom) {
    if (!lLookupMap || !lLookupBeachesGroup || typeof globalScope.L === "undefined") return;
    lLookupBeachesGroup.clearLayers();
    if (!uiState.showBeaches || lZoom < 11) return;

    const L = globalScope.L;
    const beaches = (globalScope.COASTAL_BEACHES && globalScope.COASTAL_BEACHES.beaches) || [];
    beaches.forEach((b) => {
      const st = beachStyleForCat(b.category);
      const icon = L.divIcon({
        className: "beach-type-pin",
        iconSize: [14, 14],
        iconAnchor: [7, 7],
        html: `<div style="width:12px;height:12px;border-radius:3px;transform:rotate(45deg);background:${st.fill};border:2px solid ${st.color};box-shadow:0 1px 5px rgba(0,0,0,0.75);"></div>`,
      });
      L.marker([b.lat, b.lon], { icon, interactive: false }).addTo(lLookupBeachesGroup);
    });
  }

  function initLookupSatelliteMap() {
    if (lLookupMap || typeof globalScope.L === "undefined") return;
    const host = document.getElementById("lookupSatelliteMap");
    if (!host) return;
    const L = globalScope.L;
    lLookupMap = L.map(host, {
      center: [DEFAULT_VIEW.centerLat, DEFAULT_VIEW.centerLon],
      zoom: 5.5,
      minZoom: 4,
      maxZoom: 19,
      zoomSnap: 0,
      zoomControl: false,
      attributionControl: false,
      dragging: false,
      scrollWheelZoom: false,
      doubleClickZoom: false,
      boxZoom: false,
      keyboard: false,
      touchZoom: false,
      preferCanvas: true,
    });

    L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      {
        maxZoom: 19,
        maxNativeZoom: 18,
        attribution: "Imagery © Esri, Maxar, Earthstar Geographics",
      }
    ).addTo(lLookupMap);

    lLookupHillshadeLayer = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/Elevation/World_Hillshade/MapServer/tile/{z}/{y}/{x}",
      {
        maxZoom: 16,
        maxNativeZoom: 15,
        opacity: 0.42,
      }
    );

    lLookupLabelsLayer = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
      {
        maxZoom: 19,
        maxNativeZoom: 16,
        pane: "overlayPane",
      }
    );

    lLookupTerrainGroup = L.layerGroup();
    lLookupRiversGroup = L.layerGroup();
    lLookupBeachesGroup = L.layerGroup().addTo(lLookupMap);

    renderLookupGeographicOverlays();
    syncLookupSatelliteLayers();
  }

  function syncLookupSatelliteLayers() {
    if (!lLookupMap) return;
    const sync = (on, layer) => {
      if (!layer) return;
      if (on && !lLookupMap.hasLayer(layer)) lLookupMap.addLayer(layer);
      if (!on && lLookupMap.hasLayer(layer)) lLookupMap.removeLayer(layer);
    };
    sync(uiState.showLabels, lLookupLabelsLayer);
    sync(uiState.showTerrain, lLookupHillshadeLayer);
    sync(uiState.showTerrain, lLookupTerrainGroup);
    sync(uiState.showRivers, lLookupRiversGroup);
    const lZoom = lLookupMap.getZoom();
    syncLookupBeachesForZoom(lZoom);
  }

  // Scientific multi-stop colormaps matching Biotic-Abiotic (plasma, viridis, cividis, magma, turbo, ocean)
  const CMAPS = {
    plasma: [[13,8,135],[126,3,168],[204,71,120],[248,149,64],[240,249,33]],
    viridis: [[68,1,84],[59,82,139],[33,145,140],[94,201,98],[253,231,37]],
    cividis: [[0,32,76],[65,77,107],[124,123,120],[189,175,111],[253,234,69]],
    magma: [[0,0,4],[81,18,124],[183,55,121],[252,137,97],[252,253,191]],
    turbo: [[48,18,59],[40,188,235],[164,252,60],[251,126,33],[122,4,3]],
    ocean: [[3,20,48],[10,82,138],[14,158,167],[97,212,175],[225,249,215]],
  };

  function sampleCmap(cmapName, t) {
    const stops = CMAPS[cmapName] || CMAPS.viridis;
    const cl = Math.max(0, Math.min(1, t));
    const scaled = cl * (stops.length - 1);
    const i0 = Math.floor(scaled);
    const i1 = Math.min(stops.length - 1, i0 + 1);
    const f = scaled - i0;
    const c0 = stops[i0], c1 = stops[i1];
    return [
      Math.round(c0[0] + (c1[0] - c0[0]) * f),
      Math.round(c0[1] + (c1[1] - c0[1]) * f),
      Math.round(c0[2] + (c1[2] - c0[2]) * f),
    ];
  }

  function loadHeatmapGrid() {
    if (!heatmapGridPromise) {
      heatmapGridPromise = fetchJson("lookup_data/heatmaps/grid.json").then((g) => {
        heatmapGridData = g;
        return g;
      }).catch((err) => {
        heatmapGridPromise = null;
        throw err;
      });
    }
    return heatmapGridPromise;
  }

  function loadHeatmapParam(key) {
    if (!heatmapPromises[key]) {
      heatmapPromises[key] = fetchJson(`lookup_data/heatmaps/${key}.json`).then((d) => {
        heatmapCache[key] = d;
        return d;
      }).catch((err) => {
        delete heatmapPromises[key];
        throw err;
      });
    }
    return heatmapPromises[key];
  }

  function ensureActiveHeatmapLoaded() {
    if (!uiState.showHeatmap) return;
    const key = uiState.activeHeatmapParam || "temperature";
    if (heatmapGridData && heatmapCache[key]) return;
    Promise.all([loadHeatmapGrid(), loadHeatmapParam(key)])
      .then(() => {
        drawLookupMap();
      })
      .catch(() => {});
  }

  function getActiveHeatmapSlice() {
    const key = uiState.activeHeatmapParam || "temperature";
    const hm = heatmapCache[key];
    if (!heatmapGridData || !hm) return null;
    let vec = hm.mean;
    let spanText = `${hm.years[0]}–${hm.years[hm.years.length - 1]} Mean`;
    if (uiState.mode === "single") {
      const yStr = String(uiState.year);
      if (hm.by_year && hm.by_year[yStr]) {
        vec = hm.by_year[yStr];
        spanText = `Year ${yStr}`;
      } else {
        spanText = `${hm.years[0]}–${hm.years[hm.years.length - 1]} Mean (${yStr} N/A)`;
      }
    }
    return { grid: heatmapGridData, hm, vec, spanText };
  }

  function updateHeatmapLegendUI(slice) {
    const bar = document.getElementById("lookupHeatmapBar");
    const minEl = document.getElementById("lookupHeatmapMin");
    const maxEl = document.getElementById("lookupHeatmapMax");
    const titleEl = document.getElementById("lookupHeatmapTitle");
    if (!slice) return;
    const { hm, spanText } = slice;
    const stops = CMAPS[hm.cmap] || CMAPS.viridis;
    if (bar) {
      const cssStops = stops.map((c, idx) => `rgb(${c[0]},${c[1]},${c[2]}) ${Math.round((idx / (stops.length - 1)) * 100)}%`).join(", ");
      bar.style.background = `linear-gradient(90deg, ${cssStops})`;
    }
    if (minEl) minEl.textContent = `${hm.vmin.toFixed(Math.min(hm.decimals, 3))} ${hm.unit}`;
    if (maxEl) maxEl.textContent = `${hm.vmax.toFixed(Math.min(hm.decimals, 3))} ${hm.unit}`;
    if (titleEl) titleEl.textContent = `${hm.label} (${spanText})`;
  }

  function getHeatmapValueAt(lat, lon) {
    const slice = getActiveHeatmapSlice();
    if (!slice) return null;
    const { grid, hm, vec } = slice;
    if (lat < 5.0 || lat > 25.0 || lon < 65.0 || lon > 90.0) return null;
    const r = Math.round((lat - 5.0) / 0.25);
    const c = Math.round((lon - 65.0) / 0.25);
    if (r < 0 || r >= grid.n_lat || c < 0 || c >= grid.n_lon) return null;
    const flat = r * grid.n_lon + c;
    const idx = grid.valid_flat.indexOf(flat);
    if (idx < 0 || vec[idx] === null || vec[idx] === undefined) return null;
    return { val: vec[idx], hm };
  }

  let activeFetches = 0;
  const fetchQueue = [];
  const MAX_CONCURRENT_FETCHES = 3;

  function drainFetchQueue() {
    while (activeFetches < MAX_CONCURRENT_FETCHES && fetchQueue.length > 0) {
      const job = fetchQueue.shift();
      activeFetches += 1;
      fetch(job.url)
        .then((res) => {
          if (!res.ok) {
            throw new Error(`HTTP ${res.status} fetching ${job.url}`);
          }
          return res.json();
        })
        .then(
          (val) => {
            activeFetches -= 1;
            drainFetchQueue();
            job.resolve(val);
          },
          (err) => {
            activeFetches -= 1;
            drainFetchQueue();
            job.reject(err);
          }
        );
    }
  }

  function fetchJson(url) {
    return new Promise((resolve, reject) => {
      fetchQueue.push({ url, resolve, reject });
      drainFetchQueue();
    });
  }

  function loadManifest() {
    if (!manifestPromise) {
      manifestPromise = fetchJson("lookup_data/manifest.json").then((data) => {
        manifestData = data;
        return data;
      }).catch((err) => {
        manifestPromise = null;
        throw err;
      });
    }
    return manifestPromise;
  }

  function loadGridCoords(gridId, gridMeta) {
    if (!coordsPromises[gridId]) {
      const path = (gridMeta && gridMeta.coords_file) || `lookup_data/coords_${gridId}.json`;
      coordsPromises[gridId] = fetchJson(path).then((data) => {
        coordsData[gridId] = data;
        return data;
      }).catch((err) => {
        delete coordsPromises[gridId];
        throw err;
      });
    }
    return coordsPromises[gridId];
  }

  function loadTile(gridId, tileDir, tileKey) {
    const cacheKey = `${gridId}/${tileKey}`;
    if (!tilePromises[cacheKey]) {
      const dir = tileDir || `lookup_data/tiles/${gridId}`;
      const path = `${dir}/${tileKey}.json`;
      tilePromises[cacheKey] = fetchJson(path).catch((err) => {
        delete tilePromises[cacheKey];
        throw err;
      });
    }
    return tilePromises[cacheKey];
  }

  // =========================================================================
  // 3. Interactive Canvas 2D Map & Trajectory Sparkline
  // =========================================================================

  const REGION = { latMin: 5.0, latMax: 25.0, lonMin: 65.0, lonMax: 90.0 };
  const COS_REF = Math.cos(15.0 * DEG_TO_RAD);
  const MAP_PAD = { l: 0, r: 0, t: 0, b: 0 };
  const DEFAULT_VIEW = { zoom: 1.0, centerLon: 77.5, centerLat: 15.0 };
  const MIN_ZOOM = 1.0;
  const MAX_ZOOM = 4096.0;

  function mercYDeg(lat) {
    const cl = Math.max(-85.05, Math.min(85.05, lat));
    return Math.log(Math.tan(Math.PI * 0.25 + cl * DEG_TO_RAD * 0.5)) / DEG_TO_RAD;
  }

  function invMercYDeg(yDeg) {
    return (2.0 * Math.atan(Math.exp(yDeg * DEG_TO_RAD)) - Math.PI * 0.5) / DEG_TO_RAD;
  }

  const mapState = {
    zoom: DEFAULT_VIEW.zoom,
    centerLon: DEFAULT_VIEW.centerLon,
    centerLat: DEFAULT_VIEW.centerLat,
    drawCount: 0,
    width: 540,
    height: 440,
    entered: null,
    snapped: null,
    drag: null,
  };

  const sparkState = {
    hoverIndex: -1,
    points: [],
  };

  function clamp(val, lo, hi) {
    return val < lo ? lo : (val > hi ? hi : val);
  }

  function getMapGeometry(canvas) {
    const rect = canvas.getBoundingClientRect();
    const W = Math.max(300, Math.round(rect.width) || (canvas.parentElement ? canvas.parentElement.clientWidth : 0) || 540);
    const H = Math.max(220, Math.round(rect.height) || (canvas.parentElement ? canvas.parentElement.clientHeight : 0) || 440);
    const cw = W - MAP_PAD.l - MAP_PAD.r;
    const ch = H - MAP_PAD.t - MAP_PAD.b;
    const cx = MAP_PAD.l + cw * 0.5;
    const cy = MAP_PAD.t + ch * 0.5;
    const mercSpan = mercYDeg(REGION.latMax) - mercYDeg(REGION.latMin);
    const baseScale = Math.min((cw * 0.88) / 25.0, (ch * 0.86) / mercSpan);
    const scale = baseScale * mapState.zoom;
    return { W, H, cw, ch, cx, cy, baseScale, scale };
  }

  function projectGeo(lon, lat, geom) {
    return {
      x: geom.cx + (lon - mapState.centerLon) * geom.scale,
      y: geom.cy - (mercYDeg(lat) - mercYDeg(mapState.centerLat)) * geom.scale,
    };
  }

  function unprojectGeo(x, y, geom) {
    return {
      lon: mapState.centerLon + (x - geom.cx) / geom.scale,
      lat: invMercYDeg(mercYDeg(mapState.centerLat) - (y - geom.cy) / geom.scale),
    };
  }

  function isPointInPlot(x, y, geom) {
    return x >= MAP_PAD.l && x <= geom.W - MAP_PAD.r && y >= MAP_PAD.t && y <= geom.H - MAP_PAD.b;
  }

  function intersectRayWithBox(sx, sy, ex, ey, minX, maxX, minY, maxY) {
    const dx = ex - sx;
    const dy = ey - sy;
    let tMin = Infinity;

    if (Math.abs(dx) > 1e-9) {
      const tx1 = (minX - sx) / dx;
      const tx2 = (maxX - sx) / dx;
      if (tx1 > 0) tMin = Math.min(tMin, tx1);
      if (tx2 > 0) tMin = Math.min(tMin, tx2);
    }
    if (Math.abs(dy) > 1e-9) {
      const ty1 = (minY - sy) / dy;
      const ty2 = (maxY - sy) / dy;
      if (ty1 > 0) tMin = Math.min(tMin, ty1);
      if (ty2 > 0) tMin = Math.min(tMin, ty2);
    }
    if (!Number.isFinite(tMin) || tMin > 1) tMin = 1;
    return {
      x: clamp(sx + dx * tMin, minX, maxX),
      y: clamp(sy + dy * tMin, minY, maxY),
    };
  }

  function drawPoly(ctx, poly, geom) {
    if (!poly || poly.length === 0) return;
    ctx.beginPath();
    for (let i = 0; i < poly.length; i++) {
      const pt = projectGeo(poly[i][0], poly[i][1], geom);
      if (i === 0) ctx.moveTo(pt.x, pt.y);
      else ctx.lineTo(pt.x, pt.y);
    }
    ctx.closePath();
  }

  function drawPillLabel(ctx, text, x, y, bgColor, fgColor, borderColor, geom, alignLeftBias) {
    ctx.save();
    ctx.font = "600 12px -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";
    const tw = ctx.measureText(text).width;
    const ph = 22;
    const pw = tw + 14;
    let bx = alignLeftBias ? x - pw - 10 : x + 10;
    if (bx + pw > geom.W - MAP_PAD.r - 4) bx = x - pw - 10;
    if (bx < MAP_PAD.l + 4) bx = MAP_PAD.l + 4;
    let by = y - ph * 0.5;
    if (by < MAP_PAD.t + 4) by = MAP_PAD.t + 4;
    if (by + ph > geom.H - MAP_PAD.b - 4) by = geom.H - MAP_PAD.b - ph - 4;

    ctx.fillStyle = bgColor;
    ctx.strokeStyle = borderColor;
    ctx.lineWidth = 1;
    ctx.beginPath();
    if (ctx.roundRect) {
      ctx.roundRect(bx, by, pw, ph, 6);
    } else {
      ctx.rect(bx, by, pw, ph);
    }
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = fgColor;
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(text, bx + 7, by + ph * 0.5 + 0.5);
    ctx.restore();
  }

  function publishMapState(canvas, geom, enteredInfo, snappedInfo, isDark) {
    const stateSnapshot = {
      ready: true,
      drawCount: mapState.drawCount,
      width: geom.W,
      height: geom.H,
      zoom: Number(mapState.zoom.toFixed(4)),
      centerLon: Number(mapState.centerLon.toFixed(4)),
      centerLat: Number(mapState.centerLat.toFixed(4)),
      bounds: { ...REGION },
      entered: enteredInfo,
      snapped: snappedInfo,
      showGrid: uiState.showGrid,
      theme: isDark ? "dark" : "light",
      project: (lon, lat) => projectGeo(lon, lat, getMapGeometry(canvas)),
      unproject: (x, y) => unprojectGeo(x, y, getMapGeometry(canvas)),
    };
    globalScope.CoastalLookupMapState = stateSnapshot;

    canvas.dataset.drawCount = String(mapState.drawCount);
    canvas.dataset.zoom = String(stateSnapshot.zoom);
    canvas.dataset.enteredLat = enteredInfo ? String(enteredInfo.lat) : "";
    canvas.dataset.enteredLon = enteredInfo ? String(enteredInfo.lon) : "";
    canvas.dataset.snappedLat = snappedInfo ? String(snappedInfo.lat) : "";
    canvas.dataset.snappedLon = snappedInfo ? String(snappedInfo.lon) : "";
    canvas.dataset.matchType = snappedInfo ? snappedInfo.matchType : "";
    canvas.dataset.distanceKm = snappedInfo ? snappedInfo.distanceKm.toFixed(2) : "";
  }

  function drawLookupMap() {
    const canvas = document.getElementById("lookupMapCanvas");
    if (!canvas) return;
    const panel = document.getElementById("tab-lookup");
    if (panel && !panel.classList.contains("active")) return;

    const geom = getMapGeometry(canvas);
    mapState.width = geom.W;
    mapState.height = geom.H;

    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(geom.W * dpr);
    canvas.height = Math.round(geom.H * dpr);
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const cs = getComputedStyle(document.documentElement);
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    const cCard = cs.getPropertyValue("--card").trim() || (isDark ? "#111827" : "#ffffff");
    const cBorder = cs.getPropertyValue("--border").trim() || (isDark ? "#273449" : "#e2e8f0");
    const cText = cs.getPropertyValue("--text").trim() || (isDark ? "#f1f5f9" : "#0f172a");
    const cMuted = cs.getPropertyValue("--muted").trim() || (isDark ? "#94a3b8" : "#475569");
    const cEast = cs.getPropertyValue("--east").trim() || (isDark ? "#fb923c" : "#ea580c");
    const cTeal = cs.getPropertyValue("--teal").trim() || (isDark ? "#2dd4bf" : "#0d9488");
    const cOcean = cs.getPropertyValue("--map-ocean").trim() || (isDark ? "#0c192c" : "#e0f2fe");
    const cLand = cs.getPropertyValue("--map-land").trim() || (isDark ? "#1e293b" : "#e2e8f0");
    const cLandStroke = cs.getPropertyValue("--map-land-stroke").trim() || (isDark ? "#475569" : "#64748b");
    const cGrid = cs.getPropertyValue("--map-grid").trim() || (isDark ? "rgba(148,163,184,0.14)" : "rgba(15,23,42,0.10)");
    const cOceanDot = isDark ? "rgba(45, 212, 191, 0.20)" : "rgba(13, 148, 136, 0.22)";
    const cHalo = isDark ? "rgba(45, 212, 191, 0.26)" : "rgba(13, 148, 136, 0.24)";
    const cPillBg = isDark ? "rgba(17, 24, 39, 0.92)" : "rgba(255, 255, 255, 0.94)";

    ctx.clearRect(0, 0, geom.W, geom.H);

    // Synchronize Leaflet Satellite HD viewport underneath
    if (!lLookupMap) initLookupSatelliteMap();
    const hasSatellite = Boolean(lLookupMap);
    if (lLookupMap) {
      const lZoom = Math.log2((geom.scale * 360.0) / 256.0);
      lLookupMap.invalidateSize(false);
      lLookupMap.setView([mapState.centerLat, mapState.centerLon], lZoom, { animate: false });
      syncLookupBeachesForZoom(lZoom);
    }

    // Clipped plot region
    ctx.save();
    ctx.beginPath();
    ctx.rect(MAP_PAD.l, MAP_PAD.t, geom.cw, geom.ch);
    ctx.clip();

    // Fallback flat fill only if Leaflet failed to initialize
    if (!hasSatellite) {
      ctx.fillStyle = cOcean;
      ctx.fillRect(MAP_PAD.l, MAP_PAD.t, geom.cw, geom.ch);
    }

    // Dynamic graticule
    const step = mapState.zoom >= 12 ? 0.5 : (mapState.zoom >= 5 ? 1 : (mapState.zoom >= 2 ? 2 : 5));
    const tl = unprojectGeo(MAP_PAD.l, MAP_PAD.t, geom);
    const br = unprojectGeo(geom.W - MAP_PAD.r, geom.H - MAP_PAD.b, geom);
    const lonStart = Math.floor(Math.max(-180, tl.lon) / step) * step;
    const lonEnd = Math.ceil(Math.min(180, br.lon) / step) * step;
    const latStart = Math.floor(Math.max(-90, br.lat) / step) * step;
    const latEnd = Math.ceil(Math.min(90, tl.lat) / step) * step;

    ctx.strokeStyle = hasSatellite ? "rgba(255, 255, 255, 0.14)" : cGrid;
    ctx.lineWidth = 1;
    for (let lo = lonStart; lo <= lonEnd; lo += step) {
      const p = projectGeo(lo, REGION.latMin, geom);
      ctx.beginPath();
      ctx.moveTo(p.x, MAP_PAD.t);
      ctx.lineTo(p.x, geom.H - MAP_PAD.b);
      ctx.stroke();
    }
    for (let la = latStart; la <= latEnd; la += step) {
      const p = projectGeo(REGION.lonMin, la, geom);
      ctx.beginPath();
      ctx.moveTo(MAP_PAD.l, p.y);
      ctx.lineTo(geom.W - MAP_PAD.r, p.y);
      ctx.stroke();
    }

    // Domain dashed bounding box & Mercator-projected smooth Spatial Heatmap
    const bTL = projectGeo(REGION.lonMin, REGION.latMax, geom);
    const bBR = projectGeo(REGION.lonMax, REGION.latMin, geom);

    if (uiState.showHeatmap) {
      ensureActiveHeatmapLoaded();
      const slice = getActiveHeatmapSlice();
      if (slice) {
        updateHeatmapLegendUI(slice);
        const { grid, hm, vec } = slice;
        if (!offscreenHeatmap) {
          offscreenHeatmap = document.createElement("canvas");
        }
        const mercH = grid.n_lat * 2;
        offscreenHeatmap.width = grid.n_lon;
        offscreenHeatmap.height = mercH;
        const octx = offscreenHeatmap.getContext("2d");
        const img = octx.createImageData(grid.n_lon, mercH);
        const data = img.data;
        const span = (hm.vmax - hm.vmin) || 1e-6;

        // Build fast lookup grid [r][c] for exact Mercator Y resampling (zero slice seams)
        const valGrid = new Float64Array(grid.n_lat * grid.n_lon);
        valGrid.fill(NaN);
        for (let k = 0; k < grid.valid_flat.length; k++) {
          const val = vec[k];
          if (val !== null && val !== undefined && Number.isFinite(val)) {
            valGrid[grid.valid_flat[k]] = val;
          }
        }

        const mTop = mercYDeg(REGION.latMax + 0.125);
        const mBot = mercYDeg(REGION.latMin - 0.125);
        const mSpan = mTop - mBot;

        for (let py = 0; py < mercH; py++) {
          const fracY = (py + 0.5) / mercH;
          const mCur = mTop - fracY * mSpan;
          const latCur = invMercYDeg(mCur);
          const rf = (latCur - REGION.latMin) / 0.25;
          const r0 = Math.max(0, Math.min(grid.n_lat - 1, Math.floor(rf)));
          const r1 = Math.max(0, Math.min(grid.n_lat - 1, r0 + 1));
          const wr = Math.max(0, Math.min(1, rf - r0));

          for (let c = 0; c < grid.n_lon; c++) {
            const v0 = valGrid[r0 * grid.n_lon + c];
            const v1 = valGrid[r1 * grid.n_lon + c];
            let val = NaN;
            if (Number.isFinite(v0) && Number.isFinite(v1)) {
              val = v0 * (1 - wr) + v1 * wr;
            } else if (Number.isFinite(v0) && wr < 0.5) {
              val = v0;
            } else if (Number.isFinite(v1) && wr >= 0.5) {
              val = v1;
            }
            if (!Number.isFinite(val)) continue;
            const pOff = (py * grid.n_lon + c) * 4;
            const t = (val - hm.vmin) / span;
            const rgb = sampleCmap(hm.cmap, t);
            data[pOff] = rgb[0];
            data[pOff + 1] = rgb[1];
            data[pOff + 2] = rgb[2];
            data[pOff + 3] = 240;
          }
        }
        octx.putImageData(img, 0, 0);
        const xL = projectGeo(REGION.lonMin - 0.125, REGION.centerLat || 15.0, geom).x;
        const xR = projectGeo(REGION.lonMax + 0.125, REGION.centerLat || 15.0, geom).x;
        const yTop = projectGeo(77.5, REGION.latMax + 0.125, geom).y;
        const yBot = projectGeo(77.5, REGION.latMin - 0.125, geom).y;
        ctx.save();
        ctx.imageSmoothingEnabled = true;
        ctx.imageSmoothingQuality = "high";
        const lZoomAlpha = hasSatellite ? Math.log2((geom.scale * 360.0) / 256.0) : 5.3;
        ctx.globalAlpha = hasSatellite ? (lZoomAlpha >= 11 ? 0.36 : (lZoomAlpha >= 8 ? 0.54 : 0.72)) : 1.0;
        ctx.drawImage(offscreenHeatmap, xL, yTop, xR - xL, yBot - yTop);
        ctx.restore();
      }
    }

    ctx.save();
    ctx.strokeStyle = hasSatellite ? "rgba(255, 255, 255, 0.45)" : cMuted;
    ctx.globalAlpha = 0.65;
    ctx.setLineDash([4, 4]);
    ctx.lineWidth = 1;
    ctx.strokeRect(bTL.x, bTL.y, bBR.x - bTL.x, bBR.y - bTL.y);
    ctx.restore();

    // Optional ocean grid dots (grid_025)
    const gridPts = coordsData.grid_025 || coordsData.bgc_025;
    if (uiState.showGrid && gridPts) {
      const gLats = gridPts.lats;
      const gLons = gridPts.lons;
      const dotSize = mapState.zoom >= 3 ? 2.5 : 1.75;
      ctx.fillStyle = hasSatellite ? "rgba(255, 255, 255, 0.45)" : cOceanDot;
      for (let i = 0; i < gLats.length; i++) {
        const pt = projectGeo(gLons[i], gLats[i], geom);
        if (pt.x >= MAP_PAD.l && pt.x <= geom.W - MAP_PAD.r && pt.y >= MAP_PAD.t && pt.y <= geom.H - MAP_PAD.b) {
          ctx.fillRect(pt.x - dotSize * 0.5, pt.y - dotSize * 0.5, dotSize, dotSize);
        }
      }
    }

    // Draw vector land polygons ONLY when Satellite HD Leaflet is not present
    if (!hasSatellite) {
      ctx.save();
      ctx.strokeStyle = isDark ? "rgba(45, 212, 191, 0.20)" : "rgba(14, 165, 233, 0.22)";
      ctx.lineWidth = 10;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      drawPoly(ctx, INDIA_COAST_POLY, geom);
      ctx.stroke();
      ctx.restore();

      ctx.fillStyle = cLand;
      ctx.strokeStyle = cLandStroke;
      ctx.lineWidth = 1.5;
      drawPoly(ctx, INDIA_COAST_POLY, geom);
      ctx.fill();
      ctx.stroke();

      drawPoly(ctx, SRI_LANKA_POLY, geom);
      ctx.fill();
      ctx.stroke();
    }

    // Query markers
    let enteredInfo = null;
    let snappedInfo = null;

    if (mapState.snapped) {
      const sp = projectGeo(mapState.snapped.lon, mapState.snapped.lat, geom);
      snappedInfo = {
        lat: mapState.snapped.lat,
        lon: mapState.snapped.lon,
        px: Number(sp.x.toFixed(2)),
        py: Number(sp.y.toFixed(2)),
        distanceKm: mapState.snapped.distanceKm,
        matchType: mapState.snapped.matchType,
        gridId: mapState.snapped.gridId,
      };

      if (mapState.entered) {
        const ep = projectGeo(mapState.entered.lon, mapState.entered.lat, geom);
        const inPlot = isPointInPlot(ep.x, ep.y, geom);
        const clamped = inPlot
          ? { x: ep.x, y: ep.y }
          : intersectRayWithBox(
              sp.x,
              sp.y,
              ep.x,
              ep.y,
              MAP_PAD.l + 14,
              geom.W - MAP_PAD.r - 14,
              MAP_PAD.t + 14,
              geom.H - MAP_PAD.b - 14
            );

        enteredInfo = {
          lat: mapState.entered.lat,
          lon: mapState.entered.lon,
          px: Number(ep.x.toFixed(2)),
          py: Number(ep.y.toFixed(2)),
          inPlot,
          clampedPx: Number(clamped.x.toFixed(2)),
          clampedPy: Number(clamped.y.toFixed(2)),
        };

        if (mapState.snapped.distanceKm >= 0.01) {
          // Dashed connector
          ctx.save();
          ctx.strokeStyle = cEast;
          ctx.lineWidth = 2;
          ctx.setLineDash([5, 4]);
          ctx.beginPath();
          ctx.moveTo(clamped.x, clamped.y);
          ctx.lineTo(sp.x, sp.y);
          ctx.stroke();
          ctx.restore();

          // Arrowhead pointing to snapped ocean cell
          const ang = Math.atan2(sp.y - clamped.y, sp.x - clamped.x);
          const headLen = 8;
          ctx.save();
          ctx.fillStyle = cEast;
          ctx.beginPath();
          ctx.moveTo(sp.x - Math.cos(ang) * 6, sp.y - Math.sin(ang) * 6);
          ctx.lineTo(
            sp.x - Math.cos(ang - 0.45) * (6 + headLen),
            sp.y - Math.sin(ang - 0.45) * (6 + headLen)
          );
          ctx.lineTo(
            sp.x - Math.cos(ang + 0.45) * (6 + headLen),
            sp.y - Math.sin(ang + 0.45) * (6 + headLen)
          );
          ctx.closePath();
          ctx.fill();
          ctx.restore();

          if (inPlot) {
            // Entered diamond marker with glowing pin
            ctx.save();
            if (isDark) { ctx.shadowColor = cEast; ctx.shadowBlur = 10; }
            ctx.fillStyle = cEast;
            ctx.strokeStyle = "#ffffff";
            ctx.lineWidth = 1.8;
            ctx.beginPath();
            ctx.moveTo(ep.x, ep.y - 7.5);
            ctx.lineTo(ep.x + 7.5, ep.y);
            ctx.lineTo(ep.x, ep.y + 7.5);
            ctx.lineTo(ep.x - 7.5, ep.y);
            ctx.closePath();
            ctx.fill();
            ctx.stroke();
            ctx.restore();

            drawPillLabel(ctx, "Entered", ep.x, ep.y, cPillBg, cEast, cEast, geom, ep.x > sp.x);
          } else {
            // Off-map directional indicator at plot boundary
            const degAng = Math.atan2(ep.y - sp.y, ep.x - sp.x);
            let dirArrow = "↗";
            const deg = (degAng * 180) / Math.PI;
            if (deg >= -22.5 && deg < 22.5) dirArrow = "→";
            else if (deg >= 22.5 && deg < 67.5) dirArrow = "↘";
            else if (deg >= 67.5 && deg < 112.5) dirArrow = "↓";
            else if (deg >= 112.5 && deg < 157.5) dirArrow = "↙";
            else if (deg >= 157.5 || deg < -157.5) dirArrow = "←";
            else if (deg >= -157.5 && deg < -112.5) dirArrow = "↖";
            else if (deg >= -112.5 && deg < -67.5) dirArrow = "↑";

            ctx.save();
            ctx.fillStyle = cEast;
            ctx.strokeStyle = cCard;
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.arc(clamped.x, clamped.y, 5.5, 0, Math.PI * 2);
            ctx.fill();
            ctx.stroke();
            ctx.restore();

            drawPillLabel(
              ctx,
              `${dirArrow} Entered (off-map)`,
              clamped.x,
              clamped.y,
              cPillBg,
              cEast,
              cEast,
              geom,
              clamped.x > geom.cx
            );
          }
        }
      }

      // Snapped Ocean Marker (Luminous Radar Target Reticle)
      ctx.save();
      if (isDark) { ctx.shadowColor = cTeal; ctx.shadowBlur = 12; }
      ctx.fillStyle = cHalo;
      ctx.beginPath();
      ctx.arc(sp.x, sp.y, 14, 0, Math.PI * 2);
      ctx.fill();

      ctx.strokeStyle = cTeal;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(sp.x, sp.y, 9.5, 0, Math.PI * 2);
      ctx.stroke();

      ctx.fillStyle = cTeal;
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 2.0;
      ctx.beginPath();
      ctx.arc(sp.x, sp.y, 5.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.restore();

      const snapTxt =
        mapState.snapped.distanceKm < 0.01
          ? `Exact: ${mapState.snapped.lat.toFixed(2)}°N, ${mapState.snapped.lon.toFixed(2)}°E`
          : `Snapped (${mapState.snapped.distanceKm.toFixed(1)} km)`;
      drawPillLabel(ctx, snapTxt, sp.x, sp.y + (enteredInfo && enteredInfo.inPlot ? 16 : 0), cPillBg, cTeal, cTeal, geom, false);
    }

    ctx.restore(); // end plot clip

    // Crisp edge coordinate ticks (offset nicely away from left HUD / bottom cards)
    ctx.save();
    ctx.font = "600 11px Fira Code, ui-monospace, monospace";
    ctx.fillStyle = hasSatellite ? "rgba(241, 245, 249, 0.85)" : cMuted;
    if (hasSatellite) {
      ctx.shadowColor = "rgba(0, 0, 0, 0.85)";
      ctx.shadowBlur = 4;
    }

    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    for (let la = latStart; la <= latEnd; la += step) {
      const p = projectGeo(REGION.lonMin, la, geom);
      if (p.y >= 24 && p.y <= geom.H - 64) {
        const lbl = `${Math.abs(la)}°${la >= 0 ? "N" : "S"}`;
        ctx.fillText(lbl, 10, p.y);
      }
    }

    ctx.textAlign = "center";
    ctx.textBaseline = "bottom";
    let lastTickX = -999;
    for (let lo = lonStart; lo <= lonEnd; lo += step) {
      const p = projectGeo(lo, REGION.latMin, geom);
      if (p.x >= 260 && p.x <= geom.W - 260 && p.x - lastTickX >= 68) {
        const lbl = `${Math.abs(lo)}°${lo >= 0 ? "E" : "W"}`;
        ctx.fillText(lbl, p.x, geom.H - 58);
        lastTickX = p.x;
      }
    }
    ctx.restore();

    mapState.drawCount += 1;
    publishMapState(canvas, geom, enteredInfo, snappedInfo, isDark);

    const zoomReadout = document.getElementById("lookupMapZoomReadout");
    if (zoomReadout) {
      zoomReadout.textContent = `${mapState.zoom.toFixed(1)}×`;
    }
  }

  function drawSparkline() {
    const canvas = document.getElementById("lookupSparkCanvas");
    if (!canvas) return;
    const panel = document.getElementById("tab-lookup");
    if (panel && !panel.classList.contains("active")) return;

    const titleEl = document.getElementById("lookupSparkTitle");
    const metaEl = document.getElementById("lookupSparkMeta");
    const readoutEl = document.getElementById("lookupSparkReadout");

    const rect = canvas.getBoundingClientRect();
    const W = Math.max(280, Math.round(rect.width) || (canvas.parentElement ? canvas.parentElement.clientWidth : 0) || 480);
    const H = 210;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const cs = getComputedStyle(document.documentElement);
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    const cBorder = cs.getPropertyValue("--border").trim() || (isDark ? "#273449" : "#e2e8f0");
    const cMuted = cs.getPropertyValue("--muted").trim() || (isDark ? "#94a3b8" : "#475569");
    const cPrimary = cs.getPropertyValue("--primary").trim() || (isDark ? "#38bdf8" : "#0284c7");
    const cTeal = cs.getPropertyValue("--teal").trim() || (isDark ? "#2dd4bf" : "#0d9488");
    const cEast = cs.getPropertyValue("--east").trim() || (isDark ? "#fb923c" : "#ea580c");
    const cText = cs.getPropertyValue("--text").trim() || (isDark ? "#f1f5f9" : "#0f172a");

    ctx.clearRect(0, 0, W, H);

    const res = uiState.lastResult;
    if (!res || !res.items || res.items.length === 0) {
      ctx.font = "12px -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";
      ctx.fillStyle = cMuted;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText("Select or query a coordinate to inspect annual trajectory", W * 0.5, H * 0.5);
      return;
    }

    const item = res.items.find((it) => it.param.key === uiState.activeSparkParam) || res.items[0];
    const param = item.param;
    const years = param.years;
    const series = item.series || [];
    const meanStats = item.meanStats;

    if (titleEl) {
      titleEl.textContent = `${param.label} (${param.unit})`;
    }
    if (metaEl) {
      const snapTxt = formatCoordPair(item.snap.lat, item.snap.lon);
      metaEl.textContent = `${param.grid_id} · ${snapTxt} · ${param.start_year}–${param.end_year}${param.caveat ? " · " + param.caveat : ""}`;
    }

    const pad = { l: 58, r: 16, t: 18, b: 28 };
    const cw = W - pad.l - pad.r;
    const ch = H - pad.t - pad.b;

    if (!meanStats || meanStats.validCount === 0) {
      ctx.font = "12px sans-serif";
      ctx.fillStyle = cMuted;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText("No finite observations at this cell", W * 0.5, H * 0.5);
      return;
    }

    let yMin = meanStats.min;
    let yMax = meanStats.max;
    const span = yMax - yMin || Math.abs(yMax) * 0.1 || 1;
    yMin -= span * 0.12;
    yMax += span * 0.12;

    const minYear = years[0];
    const maxYear = years[years.length - 1];
    const yearSpan = Math.max(1, maxYear - minYear);
    const xOfYear = (yr) => pad.l + ((yr - minYear) / yearSpan) * cw;
    const yOfVal = (v) => pad.t + ch - ((v - yMin) / (yMax - yMin)) * ch;

    // Horizontal grid & Y labels (>= 12px)
    ctx.font = "12px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";
    for (let g = 0; g <= 3; g++) {
      const v = yMin + (g / 3) * (yMax - yMin);
      const y = yOfVal(v);
      ctx.strokeStyle = cBorder;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(pad.l, y);
      ctx.lineTo(W - pad.r, y);
      ctx.stroke();

      ctx.fillStyle = cMuted;
      ctx.textAlign = "right";
      ctx.textBaseline = "middle";
      const tickDec = param.decimals >= 3 ? 3 : (span < 1 ? 2 : 1);
      ctx.fillText(v.toFixed(tickDec), pad.l - 6, y);
    }

    // X ticks
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    const tickCount = Math.min(5, Math.max(2, Math.floor(cw / 75)));
    for (let t = 0; t <= tickCount; t++) {
      const yr = Math.round(minYear + (t / tickCount) * yearSpan);
      ctx.fillStyle = cMuted;
      ctx.fillText(String(yr), xOfYear(yr), H - pad.b + 8);
    }

    // Complete-range mean reference line
    if (meanStats.mean !== null) {
      const my = yOfVal(meanStats.mean);
      ctx.save();
      ctx.strokeStyle = cTeal;
      ctx.lineWidth = 1.5;
      ctx.setLineDash([5, 4]);
      ctx.beginPath();
      ctx.moveTo(pad.l, my);
      ctx.lineTo(W - pad.r, my);
      ctx.stroke();
      ctx.restore();
    }

    // Break polyline cleanly on null or non-contiguous year gaps (e.g. cmip6_npp 2010-2014)
    sparkState.points = [];
    for (let i = 0; i < years.length; i++) {
      const yr = years[i];
      const v = series[i];
      const finite = v !== null && v !== undefined && typeof v === "number" && Number.isFinite(v);
      const px = xOfYear(yr);
      const py = finite ? yOfVal(v) : null;
      sparkState.points.push({ yr, v: finite ? v : null, x: px, y: py });
    }

    // Area fill under sparkline curve
    const validPts = sparkState.points.filter(p => p.v !== null);
    if (validPts.length > 1) {
      ctx.save();
      const sGrad = ctx.createLinearGradient(0, pad.t, 0, pad.t + ch);
      sGrad.addColorStop(0, isDark ? "rgba(56, 189, 248, 0.28)" : "rgba(2, 132, 199, 0.20)");
      sGrad.addColorStop(1, isDark ? "rgba(56, 189, 248, 0.00)" : "rgba(2, 132, 199, 0.00)");
      ctx.fillStyle = sGrad;
      ctx.beginPath();
      ctx.moveTo(validPts[0].x, pad.t + ch);
      for (let i = 0; i < sparkState.points.length; i++) {
        const pt = sparkState.points[i];
        if (pt.v !== null) ctx.lineTo(pt.x, pt.y);
      }
      ctx.lineTo(validPts[validPts.length - 1].x, pad.t + ch);
      ctx.closePath();
      ctx.fill();
      ctx.restore();
    }

    ctx.save();
    ctx.strokeStyle = cPrimary;
    ctx.lineWidth = 2.4;
    if (isDark) {
      ctx.shadowColor = cPrimary;
      ctx.shadowBlur = 6;
    }
    ctx.beginPath();
    let penDown2 = false;
    let prevValidYear2 = null;
    for (let i = 0; i < sparkState.points.length; i++) {
      const pt = sparkState.points[i];
      if (pt.v === null) { penDown2 = false; prevValidYear2 = null; continue; }
      const gap = prevValidYear2 !== null && pt.yr - prevValidYear2 > 1;
      if (!penDown2 || gap) { ctx.moveTo(pt.x, pt.y); penDown2 = true; }
      else { ctx.lineTo(pt.x, pt.y); }
      prevValidYear2 = pt.yr;
    }
    ctx.stroke();
    ctx.restore();

    // Isolated non-null points (or sparse segments) as 3px dots
    ctx.fillStyle = cPrimary;
    for (let i = 0; i < sparkState.points.length; i++) {
      const pt = sparkState.points[i];
      if (pt.v === null) continue;
      const prevOk = i > 0 && sparkState.points[i - 1].v !== null && sparkState.points[i - 1].yr === pt.yr - 1;
      const nextOk = i < sparkState.points.length - 1 && sparkState.points[i + 1].v !== null && sparkState.points[i + 1].yr === pt.yr + 1;
      if (!prevOk && !nextOk) {
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, 3, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Single-Year mode vertical cursor
    if (uiState.mode === "single") {
      const sy = item.singleResult;
      const targetYear = Number(uiState.year);
      if (targetYear >= minYear && targetYear <= maxYear) {
        const sx = xOfYear(targetYear);
        ctx.save();
        ctx.strokeStyle = cEast;
        ctx.lineWidth = 1.5;
        ctx.setLineDash([4, 3]);
        ctx.beginPath();
        ctx.moveTo(sx, pad.t);
        ctx.lineTo(sx, H - pad.b);
        ctx.stroke();
        ctx.restore();

        if (sy && sy.available) {
          const cy = yOfVal(sy.value);
          ctx.save();
          ctx.fillStyle = cEast;
          ctx.beginPath();
          ctx.arc(sx, cy, 4.5, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        }
      }
    }

    // Hover highlight
    if (sparkState.hoverIndex >= 0 && sparkState.hoverIndex < sparkState.points.length) {
      const hp = sparkState.points[sparkState.hoverIndex];
      ctx.save();
      ctx.strokeStyle = cText;
      ctx.globalAlpha = 0.35;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(hp.x, pad.t);
      ctx.lineTo(hp.x, H - pad.b);
      ctx.stroke();
      ctx.restore();

      if (hp.v !== null) {
        ctx.fillStyle = cPrimary;
        ctx.beginPath();
        ctx.arc(hp.x, hp.y, 4, 0, Math.PI * 2);
        ctx.fill();
      }
      if (readoutEl) {
        readoutEl.textContent = hp.v !== null
          ? `${hp.yr}: ${hp.v.toFixed(param.decimals)} ${param.unit}`
          : `${hp.yr}: N/A`;
      }
    } else if (readoutEl) {
      if (uiState.mode === "single") {
        const sy = item.singleResult;
        readoutEl.textContent = sy && sy.available
          ? `${uiState.year}: ${sy.value.toFixed(param.decimals)} ${param.unit} (Mean: ${meanStats.mean.toFixed(param.decimals)})`
          : `${uiState.year}: N/A (Mean: ${meanStats.mean.toFixed(param.decimals)} ${param.unit})`;
      } else {
        readoutEl.textContent = `Mean: ${meanStats.mean.toFixed(param.decimals)} ${param.unit} (${meanStats.validCount}/${meanStats.totalYears} yrs)`;
      }
    }
  }

  // =========================================================================
  // 4. DOM Rendering & Query Execution
  // =========================================================================

  function showError(msg) {
    const errEl = document.querySelector('[data-testid="lookup-error"]');
    if (!errEl) return;
    if (msg) {
      errEl.textContent = msg;
      errEl.style.display = "block";
    } else {
      errEl.textContent = "";
      errEl.style.display = "none";
    }
  }

  function setResultsLoading(isLoading) {
    const resEl = document.querySelector('[data-testid="lookup-results"]');
    if (!resEl) return;
    if (isLoading) {
      resEl.setAttribute("data-loading", "true");
      resEl.setAttribute("aria-busy", "true");
    } else {
      resEl.removeAttribute("data-loading");
      resEl.removeAttribute("aria-busy");
    }
  }

  function updateModeButtons() {
    const btnMean = document.querySelector('[data-testid="lookup-mode-mean"]');
    const btnSingle = document.querySelector('[data-testid="lookup-mode-single"]');
    if (btnMean) {
      const isMean = uiState.mode === "mean";
      btnMean.classList.toggle("active", isMean);
      btnMean.setAttribute("aria-pressed", isMean ? "true" : "false");
    }
    if (btnSingle) {
      const isSingle = uiState.mode === "single";
      btnSingle.classList.toggle("active", isSingle);
      btnSingle.setAttribute("aria-pressed", isSingle ? "true" : "false");
    }
  }

  let timelineTimer = null;

  function syncTimelineUI(yr) {
    const slider = document.getElementById("timelineSlider");
    const badge = document.getElementById("timelineYearBadge");
    const yearEl = document.getElementById("lookupYear");
    if (slider && Number(slider.value) !== yr) slider.value = String(yr);
    if (badge) badge.textContent = String(yr);
    if (yearEl && Number(yearEl.value) !== yr) yearEl.value = String(yr);
  }

  function setTimelineYear(newYear) {
    const min = 1950;
    const max = 2025;
    const yr = Math.max(min, Math.min(max, Number(newYear) || min));
    uiState.year = yr;
    uiState.mode = "single";
    updateModeButtons();
    syncTimelineUI(yr);
    if (uiState.lastResult) renderResultRows();
    drawLookupMap();
  }

  function toggleTimelinePlay() {
    const playBtn = document.getElementById("timelinePlayBtn");
    if (timelineTimer) {
      clearInterval(timelineTimer);
      timelineTimer = null;
      if (playBtn) {
        playBtn.classList.remove("active");
        playBtn.innerHTML = '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>';
        playBtn.setAttribute("aria-label", "Play annual animation");
        playBtn.setAttribute("title", "Play 1950–2025 time-series");
      }
    } else {
      if (playBtn) {
        playBtn.classList.add("active");
        playBtn.innerHTML = '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/></svg>';
        playBtn.setAttribute("aria-label", "Pause annual animation");
        playBtn.setAttribute("title", "Pause animation");
      }
      timelineTimer = setInterval(() => {
        let yr = Number(uiState.year) || 1950;
        if (yr >= 2025) {
          yr = 1950;
        } else {
          yr += 1;
        }
        setTimelineYear(yr);
      }, 400);
    }
  }

  function bindTimelineControls() {
    const playBtn = document.getElementById("timelinePlayBtn");
    const slider = document.getElementById("timelineSlider");
    const prevBtn = document.getElementById("timelinePrevBtn");
    const nextBtn = document.getElementById("timelineNextBtn");

    if (slider) {
      slider.addEventListener("input", (e) => {
        setTimelineYear(Number(e.target.value));
      });
      slider.addEventListener("change", (e) => {
        setTimelineYear(Number(e.target.value));
      });
    }

    if (playBtn) {
      playBtn.addEventListener("click", () => {
        toggleTimelinePlay();
      });
    }

    if (prevBtn) {
      prevBtn.addEventListener("click", () => {
        if (timelineTimer) toggleTimelinePlay();
        setTimelineYear((Number(uiState.year) || 2025) - 1);
      });
    }

    if (nextBtn) {
      nextBtn.addEventListener("click", () => {
        if (timelineTimer) toggleTimelinePlay();
        setTimelineYear((Number(uiState.year) || 2025) + 1);
      });
    }

    syncTimelineUI(uiState.year);
  }

  function populateYearDropdown(allYears) {
    const sel = document.getElementById("lookupYear") || document.querySelector('[data-testid="lookup-year"]');
    if (!sel) return;
    const years = Array.isArray(allYears) && allYears.length > 0
      ? allYears
      : Array.from({ length: 126 }, (_, i) => 1900 + i);
    const prev = sel.value;
    if (sel.options.length === years.length) {
      return;
    }
    sel.innerHTML = "";
    for (let i = 0; i < years.length; i++) {
      const opt = document.createElement("option");
      opt.value = String(years[i]);
      opt.textContent = String(years[i]);
      sel.appendChild(opt);
    }
    if (prev && years.includes(Number(prev))) {
      sel.value = prev;
    } else {
      sel.value = String(uiState.year);
    }
    syncTimelineUI(uiState.year);
  }

  function bindPresetChip(btn) {
    if (btn.dataset.bound === "true") return;
    btn.dataset.bound = "true";
    btn.addEventListener("click", () => {
      const lat = btn.dataset.lat;
      const lon = btn.dataset.lon;
      const latEl = document.getElementById("lookupLat");
      const lonEl = document.getElementById("lookupLon");
      if (latEl) latEl.value = String(lat);
      if (lonEl) lonEl.value = String(lon);
      runLookup(lat, lon);
    });
  }

  function populatePresets(presets) {
    const strip = document.getElementById("lookupPresets");
    if (!strip || !Array.isArray(presets) || presets.length === 0) return;
    if (strip.dataset.synced === "true") return;
    strip.dataset.synced = "true";
    strip.innerHTML = "";
    presets.forEach((p) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "lookup-chip";
      btn.setAttribute("data-testid", "lookup-preset");
      btn.dataset.lat = String(p.lat);
      btn.dataset.lon = String(p.lon);
      btn.textContent = p.name;
      bindPresetChip(btn);
      strip.appendChild(btn);
    });
  }

  function renderResultRows() {
    const res = uiState.lastResult;
    if (!res) return;

    const enteredEl = document.querySelector('[data-testid="lookup-entered-coords"]');
    const snappedEl = document.querySelector('[data-testid="lookup-snapped-coords"]');
    const distEl = document.querySelector('[data-testid="lookup-distance"]');
    const matchEl = document.querySelector('[data-testid="lookup-match-type"]');
    const tbody = document.getElementById("lookupResultsBody");

    if (enteredEl) enteredEl.textContent = formatCoordPair(res.entered.lat, res.entered.lon);
    if (snappedEl) snappedEl.textContent = formatCoordPair(res.primarySnap.lat, res.primarySnap.lon);
    if (distEl) distEl.textContent = formatDistanceKm(res.primarySnap.distanceKm);
    if (matchEl) {
      matchEl.textContent = res.matchType;
      matchEl.className = "lookup-badge " + (res.primarySnap.distanceKm < 0.01 ? "is-exact" : "is-snapped");
    }

    if (!tbody) return;
    tbody.innerHTML = "";

    const targetYear = Number(uiState.year);
    res.items.forEach((item) => {
      const { param, snap, series, meanStats } = item;
      const singleResult = getSingleYearValue(series, param.years, targetYear);
      item.singleResult = singleResult;

      let valueText = "N/A";
      let spanText = `${param.start_year}–${param.end_year}`;
      let subMeta = "";

      if (uiState.mode === "single") {
        if (singleResult.available) {
          valueText = singleResult.value.toFixed(param.decimals);
          subMeta = `Year ${targetYear} · Mean ${meanStats.mean !== null ? meanStats.mean.toFixed(param.decimals) : "N/A"}`;
        } else {
          valueText = "N/A";
          spanText = `${param.start_year}–${param.end_year} (N/A for ${targetYear})`;
          subMeta = `Available ${param.start_year}–${param.end_year}`;
        }
      } else {
        if (meanStats.mean !== null && meanStats.validCount > 0) {
          valueText = meanStats.mean.toFixed(param.decimals);
          if (meanStats.validCount < meanStats.totalYears) {
            spanText = `${param.start_year}–${param.end_year} (${meanStats.validCount}/${meanStats.totalYears} yrs: ${meanStats.startYear}–${meanStats.endYear})`;
          }
          subMeta = `Min ${meanStats.min.toFixed(param.decimals)} · Max ${meanStats.max.toFixed(param.decimals)}`;
        } else {
          valueText = "N/A";
          spanText = `${param.start_year}–${param.end_year} (No finite obs)`;
        }
      }

      const tr = document.createElement("tr");
      tr.setAttribute("data-param", param.key);
      tr.setAttribute("tabindex", "0");
      tr.setAttribute("role", "button");
      const isSelected = uiState.activeSparkParam === param.key;
      tr.setAttribute("aria-selected", isSelected ? "true" : "false");
      if (isSelected) tr.classList.add("is-selected");

      // Parameter cell
      const tdParam = document.createElement("td");
      tdParam.className = "lookup-param-cell";
      const lblStrong = document.createElement("strong");
      lblStrong.textContent = param.label;
      const catTag = document.createElement("div");
      catTag.className = "lookup-subline";
      catTag.textContent = `${param.category} · ${param.key}`;
      tdParam.appendChild(lblStrong);
      tdParam.appendChild(catTag);

      // Value cell
      const tdVal = document.createElement("td");
      tdVal.className = "lookup-val-cell";
      const valSpan = document.createElement("span");
      valSpan.setAttribute("data-field", "value");
      valSpan.className = "mono-num lookup-val-num" + (valueText === "N/A" ? " is-na" : "");
      valSpan.textContent = valueText;
      tdVal.appendChild(valSpan);
      if (subMeta) {
        const metaDiv = document.createElement("div");
        metaDiv.className = "lookup-subline mono-num";
        metaDiv.textContent = subMeta;
        tdVal.appendChild(metaDiv);
      }

      // Unit cell
      const tdUnit = document.createElement("td");
      tdUnit.setAttribute("data-field", "unit");
      tdUnit.textContent = param.unit;

      // Span cell
      const tdSpan = document.createElement("td");
      tdSpan.setAttribute("data-field", "span");
      tdSpan.className = "mono-num lookup-span-cell";
      tdSpan.textContent = spanText;

      // Source & caveat cell
      const tdSrc = document.createElement("td");
      tdSrc.className = "lookup-source-cell";
      const srcMain = document.createElement("div");
      srcMain.setAttribute("data-field", "source");
      srcMain.textContent = param.source;
      tdSrc.appendChild(srcMain);

      if (param.caveat) {
        const cav = document.createElement("div");
        cav.className = "lookup-caveat";
        cav.textContent = `Note: ${param.caveat}`;
        tdSrc.appendChild(cav);
      }
      const gridNote = document.createElement("div");
      gridNote.className = "lookup-subline mono-num";
      gridNote.textContent = `${param.grid_id}: ${formatCoordPair(snap.lat, snap.lon)} · ${formatDistanceKm(snap.distanceKm)}`;
      tdSrc.appendChild(gridNote);

      tr.appendChild(tdParam);
      tr.appendChild(tdVal);
      tr.appendChild(tdUnit);
      tr.appendChild(tdSpan);
      tr.appendChild(tdSrc);

      const selectRow = () => {
        uiState.activeSparkParam = param.key;
        uiState.activeHeatmapParam = param.key;
        const hmSel = document.getElementById("heatmapParamSelect");
        if (hmSel && hmSel.value !== param.key) hmSel.value = param.key;
        tbody.querySelectorAll("tr[data-param]").forEach((row) => {
          const sel = row.getAttribute("data-param") === param.key;
          row.setAttribute("aria-selected", sel ? "true" : "false");
          row.classList.toggle("is-selected", sel);
        });
        sparkState.hoverIndex = -1;
        drawSparkline();
        drawLookupMap();
      };

      tr.addEventListener("click", selectRow);
      tr.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          selectRow();
        }
      });

      if (uiState.activeCategory !== "ALL" && param.category !== uiState.activeCategory) {
        tr.style.display = "none";
      }
      tbody.appendChild(tr);
    });

    sparkState.hoverIndex = -1;
    drawSparkline();
  }

  function populateHeatmapSelect(parameters) {
    const hmSel = document.getElementById("heatmapParamSelect");
    if (!hmSel || !Array.isArray(parameters) || hmSel.dataset.populated === "1") return;
    hmSel.innerHTML = "";
    parameters.forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p.key;
      opt.textContent = `${p.category}: ${p.label}`;
      hmSel.appendChild(opt);
    });
    hmSel.value = uiState.activeHeatmapParam || parameters[0].key;
    hmSel.dataset.populated = "1";
  }

  async function runLookup(latRaw, lonRaw) {
    const check = validateCoords(latRaw, lonRaw);
    if (!check.ok) {
      showError(check.error);
      setResultsLoading(false);
      return;
    }
    showError("");
    const seq = ++querySeq;
    setResultsLoading(true);

    try {
      const manifest = await loadManifest();
      if (seq !== querySeq) return;

      populateYearDropdown(manifest.all_years);
      populatePresets(manifest.presets);
      populateHeatmapSelect(manifest.parameters);

      const gridIds = Object.keys(manifest.grids);
      const gridCoordsList = await Promise.all(
        gridIds.map((gid) => loadGridCoords(gid, manifest.grids[gid]))
      );
      if (seq !== querySeq) return;

      const snaps = Object.create(null);
      for (let i = 0; i < gridIds.length; i++) {
        const gid = gridIds[i];
        snaps[gid] = findNearestIndex(check.lat, check.lon, gridCoordsList[i]);
      }

      const tilesList = await Promise.all(
        gridIds.map((gid) => loadTile(gid, manifest.grids[gid].tile_dir, snaps[gid].tileKey))
      );
      if (seq !== querySeq) return;

      const tilesByGrid = Object.create(null);
      for (let i = 0; i < gridIds.length; i++) {
        tilesByGrid[gridIds[i]] = tilesList[i];
      }

      const items = manifest.parameters.map((param) => {
        const snap = snaps[param.grid_id];
        const tile = tilesByGrid[param.grid_id];
        const pointData = tile && tile.points ? tile.points[String(snap.index)] : null;
        const series = pointData && Array.isArray(pointData[param.key]) ? pointData[param.key] : [];
        const meanStats = computeCompleteRangeMean(series, param.years);
        return { param, snap, series, meanStats, singleResult: null };
      });

      const primaryGridId = manifest.primary_grid || "phy_0083";
      const primarySnap = snaps[primaryGridId] || snaps[gridIds[0]];
      const matchType = classifyMatch(check.lat, check.lon, primarySnap.distanceKm, manifest.region);

      uiState.lastResult = {
        entered: { lat: check.lat, lon: check.lon },
        primarySnap: { ...primarySnap, gridId: primaryGridId, matchType },
        matchType,
        snaps,
        items,
      };

      mapState.entered = { lat: check.lat, lon: check.lon };
      mapState.snapped = {
        lat: primarySnap.lat,
        lon: primarySnap.lon,
        distanceKm: primarySnap.distanceKm,
        matchType,
        gridId: primaryGridId,
      };

      setResultsLoading(false);
      renderResultRows();
      drawLookupMap();
    } catch (err) {
      if (seq !== querySeq) return;
      setResultsLoading(false);
      showError(`Unable to load coastal lookup dataset: ${err && err.message ? err.message : String(err)}`);
    }
  }

  // =========================================================================
  // 5. Event Binding & Lazy Tab Activation
  // =========================================================================

  function bindMapInteractions() {
    const canvas = document.getElementById("lookupMapCanvas");
    if (!canvas) return;
    const cursorEl = document.getElementById("lookupMapCursor");

    canvas.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 && e.pointerType === "mouse") return;
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;
      if (canvas.setPointerCapture) {
        try { canvas.setPointerCapture(e.pointerId); } catch (_) {}
      }
      mapState.drag = {
        pointerId: e.pointerId,
        startX: mx,
        startY: my,
        startCenterLon: mapState.centerLon,
        startCenterLat: mapState.centerLat,
        movedPx: 0,
      };
    });

    canvas.addEventListener("pointermove", (e) => {
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;
      const geom = getMapGeometry(canvas);

      if (mapState.drag && mapState.drag.pointerId === e.pointerId) {
        const dx = mx - mapState.drag.startX;
        const dy = my - mapState.drag.startY;
        mapState.drag.movedPx = Math.max(mapState.drag.movedPx, Math.hypot(dx, dy));
        if (mapState.drag.movedPx > 4) {
          mapState.centerLon = clamp(
            mapState.drag.startCenterLon - dx / geom.scale,
            REGION.lonMin,
            REGION.lonMax
          );
          mapState.centerLat = invMercYDeg(
            clamp(
              mercYDeg(mapState.drag.startCenterLat) + dy / geom.scale,
              mercYDeg(REGION.latMin),
              mercYDeg(REGION.latMax)
            )
          );
          drawLookupMap();
        }
      }

      if (cursorEl && isPointInPlot(mx, my, geom)) {
        const geo = unprojectGeo(mx, my, geom);
        const hmHit = uiState.showHeatmap ? getHeatmapValueAt(geo.lat, geo.lon) : null;
        let featureTip = "";
        const lZoom = lLookupMap ? lLookupMap.getZoom() : 5.5;
        if (uiState.showBeaches && lZoom >= 11 && globalScope.COASTAL_BEACHES) {
          for (const b of globalScope.COASTAL_BEACHES.beaches || []) {
            const p = projectGeo(b.lat, b.lon, geom);
            if (Math.hypot(p.x - mx, p.y - my) < 16) {
              featureTip = ` · ${b.name} (${b.type})`;
              break;
            }
          }
        }
        if (!featureTip && uiState.showTerrain && globalScope.WEST_TERRAIN) {
          for (const pk of globalScope.WEST_TERRAIN.peaks || []) {
            const p = projectGeo(pk.lat, pk.lon, geom);
            if (Math.hypot(p.x - mx, p.y - my) < 14) {
              featureTip = ` · ▲ ${pk.name} (${pk.elev_m} m)`;
              break;
            }
          }
        }
        if (!featureTip && uiState.showRivers && globalScope.COASTAL_RIVERS) {
          for (const rv of globalScope.COASTAL_RIVERS.rivers || []) {
            if (!rv.mouth) continue;
            const p = projectGeo(rv.mouth[0], rv.mouth[1], geom);
            if (Math.hypot(p.x - mx, p.y - my) < 14) {
              featureTip = ` · ${rv.name} Mouth (${rv.estuary})`;
              break;
            }
          }
        }
        if (hmHit) {
          cursorEl.textContent = `${formatCoordPair(geo.lat, geo.lon)} · ${hmHit.hm.key}: ${hmHit.val.toFixed(hmHit.hm.decimals)} ${hmHit.hm.unit}${featureTip}`;
        } else {
          cursorEl.textContent = `Cursor: ${formatCoordPair(geo.lat, geo.lon)}${featureTip || (lZoom < 11 ? " (Z11+ shows beach types)" : "")}`;
        }
      }
    });

    const endPointer = (e) => {
      if (!mapState.drag || mapState.drag.pointerId !== e.pointerId) return;
      const dragInfo = mapState.drag;
      mapState.drag = null;
      if (canvas.releasePointerCapture) {
        try { canvas.releasePointerCapture(e.pointerId); } catch (_) {}
      }
      if (dragInfo.movedPx <= 4) {
        const rect = canvas.getBoundingClientRect();
        const mx = e.clientX - rect.left;
        const my = e.clientY - rect.top;
        const geom = getMapGeometry(canvas);
        if (isPointInPlot(mx, my, geom)) {
          const geo = unprojectGeo(mx, my, geom);
          const qLat = Number(clamp(geo.lat, -90, 90).toFixed(4));
          const qLon = Number(clamp(geo.lon, -180, 180).toFixed(4));
          const latEl = document.getElementById("lookupLat");
          const lonEl = document.getElementById("lookupLon");
          if (latEl) latEl.value = String(qLat);
          if (lonEl) lonEl.value = String(qLon);
          runLookup(qLat, qLon);
        }
      }
    };

    canvas.addEventListener("pointerup", endPointer);
    canvas.addEventListener("pointercancel", () => { mapState.drag = null; });
    canvas.addEventListener("pointerleave", () => {
      if (cursorEl) cursorEl.textContent = "Click ocean or coast to query";
    });

    canvas.addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        const rect = canvas.getBoundingClientRect();
        const mx = e.clientX - rect.left;
        const my = e.clientY - rect.top;
        const geom = getMapGeometry(canvas);
        const anchor = unprojectGeo(mx, my, geom);

        const factor = e.deltaY < 0 ? 1.18 : 1.0 / 1.18;
        const nextZoom = clamp(mapState.zoom * factor, MIN_ZOOM, MAX_ZOOM);
        mapState.zoom = nextZoom;

        if (nextZoom <= 1.001) {
          mapState.zoom = DEFAULT_VIEW.zoom;
          mapState.centerLon = DEFAULT_VIEW.centerLon;
          mapState.centerLat = DEFAULT_VIEW.centerLat;
        } else {
          const newScale = geom.baseScale * nextZoom;
          const nextLon = anchor.lon - (mx - geom.cx) / newScale;
          const nextMercY = mercYDeg(anchor.lat) + (my - geom.cy) / newScale;
          mapState.centerLon = clamp(nextLon, REGION.lonMin, REGION.lonMax);
          mapState.centerLat = invMercYDeg(clamp(nextMercY, mercYDeg(REGION.latMin), mercYDeg(REGION.latMax)));
        }
        drawLookupMap();
      },
      { passive: false }
    );

    const zoomInBtn = document.getElementById("lookupZoomIn");
    const zoomOutBtn = document.getElementById("lookupZoomOut");
    const resetBtn = document.getElementById("lookupMapReset") || document.querySelector('[data-testid="lookup-map-reset"]');
    const gridToggle = document.getElementById("lookupGridToggle");

    if (zoomInBtn) {
      zoomInBtn.addEventListener("click", () => {
        mapState.zoom = clamp(mapState.zoom * 1.45, MIN_ZOOM, MAX_ZOOM);
        drawLookupMap();
      });
    }
    if (zoomOutBtn) {
      zoomOutBtn.addEventListener("click", () => {
        const next = clamp(mapState.zoom / 1.45, MIN_ZOOM, MAX_ZOOM);
        mapState.zoom = next;
        if (next <= 1.001) {
          mapState.zoom = DEFAULT_VIEW.zoom;
          mapState.centerLon = DEFAULT_VIEW.centerLon;
          mapState.centerLat = DEFAULT_VIEW.centerLat;
        }
        drawLookupMap();
      });
    }
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        mapState.zoom = DEFAULT_VIEW.zoom;
        mapState.centerLon = DEFAULT_VIEW.centerLon;
        mapState.centerLat = DEFAULT_VIEW.centerLat;
        drawLookupMap();
      });
    }
    if (gridToggle) {
      gridToggle.checked = uiState.showGrid;
      gridToggle.addEventListener("change", () => {
        uiState.showGrid = Boolean(gridToggle.checked);
        drawLookupMap();
      });
    }
  }

  function bindSparkInteractions() {
    const canvas = document.getElementById("lookupSparkCanvas");
    if (!canvas) return;

    canvas.addEventListener("mousemove", (e) => {
      if (!sparkState.points.length) return;
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      let best = -1;
      let bestD = Infinity;
      for (let i = 0; i < sparkState.points.length; i++) {
        const d = Math.abs(sparkState.points[i].x - mx);
        if (d < bestD) {
          bestD = d;
          best = i;
        }
      }
      if (best !== sparkState.hoverIndex) {
        sparkState.hoverIndex = best;
        drawSparkline();
      }
    });

    canvas.addEventListener("mouseleave", () => {
      if (sparkState.hoverIndex !== -1) {
        sparkState.hoverIndex = -1;
        drawSparkline();
      }
    });
  }

  function activateLookupTab() {
    initLookupUI();
    drawLookupMap();
    drawSparkline();
    requestAnimationFrame(() => {
      drawLookupMap();
      drawSparkline();
    });
    if (!initialQueryStarted) {
      initialQueryStarted = true;
      const latEl = document.getElementById("lookupLat");
      const lonEl = document.getElementById("lookupLon");
      const latVal = latEl && latEl.value.trim() ? latEl.value.trim() : "18.92";
      const lonVal = lonEl && lonEl.value.trim() ? lonEl.value.trim() : "72.75";
      if (latEl && !latEl.value.trim()) latEl.value = latVal;
      if (lonEl && !lonEl.value.trim()) lonEl.value = lonVal;
      runLookup(latVal, lonVal);
    }
  }

  function initLookupUI() {
    if (initialized) return;
    initialized = true;

    populateYearDropdown(null);
    updateModeButtons();
    document.querySelectorAll('#lookupPresets [data-testid="lookup-preset"]').forEach(bindPresetChip);

    const form = document.getElementById("lookupForm");
    const latEl = document.getElementById("lookupLat");
    const lonEl = document.getElementById("lookupLon");
    const yearEl = document.getElementById("lookupYear");
    const btnMean = document.querySelector('[data-testid="lookup-mode-mean"]');
    const btnSingle = document.querySelector('[data-testid="lookup-mode-single"]');

    if (form) {
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        runLookup(latEl ? latEl.value : "", lonEl ? lonEl.value : "");
      });
    }

    if (btnMean) {
      btnMean.addEventListener("click", () => {
        const changed = uiState.mode !== "mean";
        uiState.mode = "mean";
        updateModeButtons();
        if (uiState.lastResult) {
          renderResultRows();
          drawLookupMap();
        } else if (changed && latEl && lonEl) {
          runLookup(latEl.value, lonEl.value);
        }
      });
    }

    if (btnSingle) {
      btnSingle.addEventListener("click", () => {
        const changed = uiState.mode !== "single";
        uiState.mode = "single";
        if (yearEl) uiState.year = Number(yearEl.value) || 2025;
        updateModeButtons();
        syncTimelineUI(uiState.year);
        if (uiState.lastResult) {
          renderResultRows();
          drawLookupMap();
        } else if (changed && latEl && lonEl) {
          runLookup(latEl.value, lonEl.value);
        }
      });
    }

    if (yearEl) {
      yearEl.addEventListener("change", () => {
        uiState.year = Number(yearEl.value) || 2025;
        uiState.mode = "single";
        updateModeButtons();
        syncTimelineUI(uiState.year);
        if (uiState.lastResult) {
          renderResultRows();
          drawLookupMap();
        } else if (latEl && lonEl) {
          runLookup(latEl.value, lonEl.value);
        }
      });
    }

    const hmSel = document.getElementById("heatmapParamSelect");
    if (hmSel) {
      hmSel.addEventListener("change", () => {
        uiState.activeHeatmapParam = hmSel.value;
        uiState.activeSparkParam = hmSel.value;
        if (uiState.lastResult) renderResultRows();
        drawLookupMap();
      });
    }

    const hmToggle = document.getElementById("lookupHeatmapToggle");
    if (hmToggle) {
      hmToggle.checked = uiState.showHeatmap;
      hmToggle.addEventListener("change", () => {
        uiState.showHeatmap = Boolean(hmToggle.checked);
        drawLookupMap();
      });
    }

    const lblToggle = document.getElementById("lookupLabelsToggle");
    if (lblToggle) {
      lblToggle.checked = uiState.showLabels;
      lblToggle.addEventListener("change", () => {
        uiState.showLabels = Boolean(lblToggle.checked);
        syncLookupSatelliteLayers();
      });
    }

    const trToggle = document.getElementById("lookupTerrainToggle");
    if (trToggle) {
      trToggle.checked = uiState.showTerrain;
      trToggle.addEventListener("change", () => {
        uiState.showTerrain = Boolean(trToggle.checked);
        syncLookupSatelliteLayers();
      });
    }

    const rvToggle = document.getElementById("lookupRiversToggle");
    if (rvToggle) {
      rvToggle.checked = uiState.showRivers;
      rvToggle.addEventListener("change", () => {
        uiState.showRivers = Boolean(rvToggle.checked);
        syncLookupSatelliteLayers();
      });
    }

    const bchToggle = document.getElementById("lookupBeachesToggle");
    if (bchToggle) {
      bchToggle.checked = uiState.showBeaches;
      bchToggle.addEventListener("change", () => {
        uiState.showBeaches = Boolean(bchToggle.checked);
        syncLookupSatelliteLayers();
      });
    }

    document.querySelectorAll("#lookupCatPills [data-cat]").forEach((btn) => {
      btn.addEventListener("click", () => {
        uiState.activeCategory = btn.getAttribute("data-cat") || "ALL";
        document.querySelectorAll("#lookupCatPills [data-cat]").forEach((b) => {
          b.classList.toggle("active", b === btn);
        });
        if (uiState.lastResult) renderResultRows();
      });
    });

    bindMapInteractions();
    bindSparkInteractions();
    bindTimelineControls();

    CoastalLookupAPI.setTimelineYear = setTimelineYear;
    CoastalLookupAPI.toggleTimelinePlay = toggleTimelinePlay;
    CoastalLookupAPI.syncTimelineUI = syncTimelineUI;

    window.addEventListener("themechange", () => {
      drawLookupMap();
      drawSparkline();
    });

    window.addEventListener("resize", () => {
      drawLookupMap();
      drawSparkline();
    });

    const mapStageEl = document.getElementById("lookupMapContainer") || document.getElementById("lookupMapCanvas");
    if (mapStageEl && typeof ResizeObserver !== "undefined") {
      const roMap = new ResizeObserver(() => {
        drawLookupMap();
      });
      roMap.observe(mapStageEl);
    }

    const sparkEl = document.getElementById("lookupSparkCanvas");
    if (sparkEl && typeof ResizeObserver !== "undefined") {
      const roSpark = new ResizeObserver(() => {
        drawSparkline();
      });
      roSpark.observe(sparkEl.parentElement || sparkEl);
    }

    window.addEventListener("tabchange", (e) => {
      if (e && e.detail && e.detail.tab === "lookup") {
        activateLookupTab();
      }
    });

    const panel = document.getElementById("tab-lookup");
    if (panel && panel.classList.contains("active")) {
      activateLookupTab();
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initLookupUI);
  } else {
    initLookupUI();
  }
})(typeof window !== "undefined" ? window : globalThis);
