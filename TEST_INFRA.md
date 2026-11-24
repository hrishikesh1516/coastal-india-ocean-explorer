# Test Infrastructure & Verification Architecture: Indian Coastal Shelf Multi-Decadal Ocean Integration (1950–2025)

**Document Version**: 1.0.0  
**Author**: `e2e_test_writer` (E2E Testing Track)  
**Authoritative Specifications**: `ORIGINAL_REQUEST.md`, `PROJECT.md`, `spec_miner_survey_2/handoff.md`  
**Test Suite Path**: `tests/test_e2e_suite.py`  
**Date**: 2026-11-20  

---

## 1. Overview & Verification Philosophy

This document defines the automated end-to-end (E2E) testing infrastructure for the multi-decadal (1950–2025) Indian coastal shelf oceanographic data integration system.

The test suite enforces an **opaque-box, requirement-driven testing standard**:
- Expected outputs, physical parameter bounds, and mathematical models are strictly derived from peer-reviewed scientific literature and authoritative project specifications (`ORIGINAL_REQUEST.md`, `PROJECT.md`, `spec_miner_survey_2/handoff.md`), never reverse-engineered from flawed code.
- Verification covers all five core scientific disciplines: **Physical Oceanography**, **Biogeochemistry**, **Marine Acidity**, **Photic Zone Optics**, and **Wave/Wind Energy Mechanics**.
- Harmonization integrity via non-parametric **Quantile Delta Mapping (CDF Matching)** is verified for strict Spearman rank-order conservation ($\rho \ge 0.990$).
- Data delivery contracts for the dual 24-parameter Excel workbooks and the interactive Streamlit dashboard (`app.py`) are rigorously validated.

---

## 2. Test Environment & Toolchain

| Component | Specification | Purpose |
|---|---|---|
| **Runtime** | Python 3.14.6+ (64-bit AMD64) | Primary execution environment |
| **Test Runners** | `pytest` 9.2.0+ & `unittest` (Standard Library) | Dual-compatible automated runner execution |
| **Data Engine** | `pandas` 3.0.3+, `numpy` 2.4.6+, `openpyxl` 3.1.5+ | Excel workbook I/O, array math, and table inspection |
| **Scientific Math** | `scipy` 1.18.0+ (`scipy.stats`) | Spearman rank correlation ($\rho$), empirical quantiles |
| **Grid Data** | `xarray` 2026.7.0+, `netCDF4` 1.7.4+ | NetCDF coordinate bounds, Voronoi vertical levels |
| **Visualization** | `streamlit` 1.60.0+, `plotly` 6.9.0+ | Dashboard syntax and interactive plotting checks |

---

## 3. The 4-Tier Test Methodology

The test suite in `tests/test_e2e_suite.py` is partitioned into four hierarchical tiers:

```
+-------------------------------------------------------------------------+
|                  TIER 4: REAL-WORLD APPLICATION SCENARIOS               |
|  Multi-decadal trends (1950-2025), shelf contrast, dashboard ingestion  |
+-------------------------------------------------------------------------+
                                    ▲
+-------------------------------------------------------------------------+
|                TIER 3: CROSS-FEATURE PAIRWISE INTERACTIONS              |
|   Physics vs Optics, Biology vs Acidity, Wave vs Wind, CDF Invariance   |
+-------------------------------------------------------------------------+
                                    ▲
+-------------------------------------------------------------------------+
|                 TIER 2: BOUNDARY CONDITIONS & CORNER CASES              |
|  Zero/negative handling, shallow bathymetry, 5/50m limits, mojibake     |
+-------------------------------------------------------------------------+
                                    ▲
+-------------------------------------------------------------------------+
|                    TIER 1: COMPREHENSIVE FEATURE COVERAGE               |
|   >=5 tests per feature across all 19 features in the Feature Inventory |
+-------------------------------------------------------------------------+
```

### Tier 1: Feature Coverage (>=5 tests per feature across all 19 features)
- Minimum: $19 \times 5 = 95$ tests.
- Covers each of the 19 features in the project's Feature Inventory:
  1. 3D Ocean pH on Total Scale ($pH_T$)
  2. Layer-Thickness Weighting Matrix ($w_k$, sum = 45m)
  3. Surface PAR ($PAR_0$)
  4. Diffuse Attenuation ($K_d 490$)
  5. Euphotic Depth ($Z_{eu}$) (Morel et al. 2007)
  6. Stratum PAR (5–50m) ($\overline{PAR}_{5-50}$)
  7. Current Kinetic Energy ($KE_{5-50}$)
  8. Altimetric EKE ($0.5(u_{gosa}^2 + v_{gosa}^2)$)
  9. Surface Wind Stress ($\tau$)
  10. Kraus-Turner Stirring Power ($U_{10}^3$)
  11. Coastal Wave Energy Flux ($P_{wave}$)
  12. Quantile Delta Mapping (CDF Matching)
  13. Rank-Order Preservation ($\rho \ge 0.99$)
  14. 24-Parameter Raw Excel Workbook (`Coastal_India_Ocean_Averages_1950_2025.xlsx`)
  15. 24-Parameter CDF-Matched Excel Workbook (`Coastal_India_Ocean_Averages_1950_2025_Standardized_CDF_Matched.xlsx`)
  16. Streamlit Dashboard Multi-Parameter Explorer (`app.py`)
  17. Streamlit CDF Comparison & Shelf Comparison
  18. E2E Test Suite (Tiers 1–4)
  19. Adversarial Coverage Hardening (Tier 5)

### Tier 2: Boundary & Corner Cases (>=5 tests per feature across all 19 features)
- Minimum: $19 \times 5 = 95$ tests.
- Stresses physical and numerical limits:
  - Extreme acidification and calcification boundaries.
  - Shallow shelf bathymetry truncation ($H = 15\text{ m}, 30\text{ m}$) where $\sum w_k < 45\text{ m}$.
  - Strict layer clipping at 5.0 m and 50.0 m boundaries.
  - Zero/calm conditions ($U_{10}=0, H_s=0, SW_\downarrow=0$).
  - High turbidity ($K_d 490 > 1.5\text{ m}^{-1}$) and ultra-oligotrophic clear waters ($K_d 490 < 0.02\text{ m}^{-1}$).
  - Character encoding integrity: elimination of mojibake (`C`) in Excel headers.
  - Out-of-bounds, infinite (`inf`), and NaN input rejection.

### Tier 3: Cross-Feature Interactions (Pairwise combinations across features)
- Count: 20 tests.
- Cross-validates inter-module relationships and physical coupling:
  - Physics vs Optics: Sea surface temperature and surface irradiance seasonal phase.
  - Biology vs Acidity: Phytoplankton primary production ($NPP$) and seawater pH equilibrium.
  - Optics Stratum Coupling: Stratum PAR attenuation vs euphotic depth $Z_{eu}$.
  - Energy Coupling: Current KE vs Altimetric EKE vs Wave Energy Flux.
  - Wind Stress vs Kraus-Turner Power: Non-linear $3/2$ power scaling $\tau \propto U_{10}^2$ vs $P_{KT} \propto U_{10}^3$.
  - Dual Workbook Parity: Row/column dimension parity, modern period (2010–2025) identity.
  - Regional Shelf Asymmetry: Arabian Sea vs Bay of Bengal salinity and upwelling contrasts.

### Tier 4: Real-World Application Scenarios
- Count: 10 tests.
- Exercises multi-decadal macro scenarios:
  - Scenario 1: Multi-decadal Indian Ocean shelf warming trend (1950–2025).
  - Scenario 2: Multi-decadal anthropogenic ocean acidification trend (1950–2025).
  - Scenario 3: Southwest Monsoon vs Pre-Monsoon seasonal dynamics.
  - Scenario 4: East-West shelf salinity asymmetry (evaporation vs river discharge).
  - Scenario 5: Dashboard end-to-end data ingestion and Plotly visualization generation.
  - Scenario 6: Severe cyclone wind and wave energy surge.
  - Scenario 7: Seamless historical-to-observational transition at year 2010.
  - Scenario 8: Schema completeness for all 24 standardized parameters.

---

## 4. Minimum Test Count Threshold

Per project governance guidelines:
$$\text{Threshold} = 11 \times N + \max\left(5, \, \left\lceil \frac{N}{2} \right\rceil\right)$$
For $N = 19$ features in the Feature Inventory:
$$\text{Threshold} = 11 \times 19 + \max(5, 10) = 209 + 10 = 219 \text{ tests}$$

**Actual Implemented Test Count**:
- Tier 1: 95 tests
- Tier 2: 95 tests
- Tier 3: 20 tests
- Tier 4: 10 tests
- **Total**: **220 tests** (Exceeds the 219 threshold).

---

## 5. Execution Commands

The test suite is natively runnable with both `pytest` and Python's built-in `unittest` runner:

### Running with Pytest (Recommended)
```powershell
# Run the entire E2E test suite with verbose reporting
python -m pytest tests/test_e2e_suite.py -v

# Run a specific Tier
python -m pytest tests/test_e2e_suite.py -k "TestTier1FeatureCoverage" -v
python -m pytest tests/test_e2e_suite.py -k "TestTier2BoundaryCornerCases" -v
python -m pytest tests/test_e2e_suite.py -k "TestTier3CrossFeatureInteractions" -v
python -m pytest tests/test_e2e_suite.py -k "TestTier4RealWorldScenarios" -v

# Run with summary of test counts
python -m pytest tests/test_e2e_suite.py -q
```

### Running with Standard Library Unittest
```powershell
# Execute via unittest discovery
python -m unittest tests/test_e2e_suite.py -v

# Direct execution
python tests/test_e2e_suite.py
```

---

## 6. Authoritative Reference Oracles

All tests in `tests/test_e2e_suite.py` are grounded in authoritative mathematical and scientific oracles:

1. **Morel et al. (2007) Photic Optics**:
   $$\overline{K}_{PAR} = 0.0665 + 0.874 K_d(490) - \frac{0.00121}{K_d(490)}$$
   $$Z_{eu} \approx \frac{4.60517}{\overline{K}_{PAR}}$$
   $$\overline{PAR}_{5-50} = \frac{PAR_0}{45 \cdot \overline{K}_{PAR}} \left( e^{-5 \overline{K}_{PAR}} - e^{-50 \overline{K}_{PAR}} \right)$$

2. **Airy Wave Energy Flux**:
   $$P_{wave} = \frac{\rho_w g^2}{64\pi} H_s^2 T_e = 0.490270 \times H_s^2 T_e \quad [\text{kW m}^{-1}]$$
   with $\rho_w = 1025.0\text{ kg m}^{-3}$ and $g = 9.80665\text{ m s}^{-2}$.

3. **Aerodynamic Wind Stress (Large & Pond 1981)**:
   $$\tau = \rho_a C_D U_{10}^2, \quad C_D = (0.8 + 0.065 U_{10}) \times 10^{-3}, \quad \rho_a = 1.225\text{ kg m}^{-3}$$

4. **Voronoi Vertical Layer Weighting**:
   $$z_{k-1/2} = \frac{z_{k-1} + z_k}{2}, \quad w_k = \max\left(0, \min(50, z_{k, bot}) - \max(5, z_{k, top})\right)$$
   $$\sum_{k=1}^K w_k = 45.0\text{ m} \quad (\text{for } H \ge 50\text{ m})$$

5. **Hazen Quantile Delta Mapping & Spearman Rank Invariance**:
   $$p_t = \frac{\text{rank}(x_t) - 0.5}{N_h}, \quad \tilde{x}_t = Q_{obs}(p_t) \implies \rho_{\text{Spearman}}(X, \tilde{X}) = 1.000 \ge 0.990$$

---

## 7. Progressive Milestone Tracking & Defect Escalation

The test suite acts as an automated quality gate for all implementation milestones (M1–M5):
- **Milestone M1 (Ocean Acidity)**: Tested via F01, F02, F18, F19.
- **Milestone M2 (Photic Zone Optics)**: Tested via F03, F04, F05, F06, F18, F19.
- **Milestone M3 (Physical Ocean Energy)**: Tested via F07, F08, F09, F10, F11, F18, F19.
- **Milestone M4 (Quantile Delta Mapping & Workbooks)**: Tested via F12, F13, F14, F15, F18, F19.
- **Milestone M5 (Streamlit Dashboard)**: Tested via F16, F17, F18, F19.
- **Milestone M6 (Final Gate)**: 100% pass across all 220 tests.

Any failure in live data files triggers a descriptive assertion pinpointing the missing milestone deliverable or defective encoding, ensuring seamless coordination across engineering agents.
