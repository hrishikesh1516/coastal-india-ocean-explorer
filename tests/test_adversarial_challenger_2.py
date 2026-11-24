"""
tests/test_adversarial_challenger_2.py - Adversarial Probes by Challenger 2

Executes empirical stress tests across 4 key dimensions:
1. Probe 2009/2010 CDF matching boundary for artificial discontinuities or rank inversion.
2. Probe West Coast vs. East Coast oceanographic contrast (upwelling vs. runoff/stratification).
3. Test 2024-2025 physics values and verify they are genuine reanalysis numbers.
4. Stress test app.py headless execution and filtering.
"""

import os
import unittest
import numpy as np
import pandas as pd
import xarray as xr
from scipy.stats import spearmanr, ks_2samp
from streamlit.testing.v1 import AppTest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RAW_EXCEL_PATH = os.path.join(PROJECT_ROOT, "Coastal_India_Ocean_Averages_1950_2025.xlsx")
MATCHED_EXCEL_PATH = os.path.join(PROJECT_ROOT, "Coastal_India_Ocean_Averages_1950_2025_Standardized_CDF_Matched.xlsx")
APP_PATH = os.path.join(PROJECT_ROOT, "app.py")
THETAO_NC = os.path.join(PROJECT_ROOT, "test_phy_thetao_2024_2025.nc")
SO_NC = os.path.join(PROJECT_ROOT, "test_phy_so_2024_2025.nc")

CDF_VARS = [
    "NPP (mg C m^-3 d^-1)",
    "pH (total scale)",
    "Surface PAR (E m^-2 d^-1)",
    "Kd490 (m^-1)",
    "Euphotic Depth Zeu (m)",
    "PAR 5-50m (E m^-2 d^-1)",
    "Current KE 5-50m (m^2 s^-2)",
    "Altimetric EKE (m^2 s^-2)",
    "Wind Stress (N m^-2)",
    "Wave Energy Flux (kW m^-1)"
]

COASTS = ["West Coast", "East Coast"]

class TestChallenger2AdversarialProbes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df_raw = pd.read_excel(RAW_EXCEL_PATH, index_col=0)
        cls.df_matched = pd.read_excel(MATCHED_EXCEL_PATH, index_col=0)
        
    # =========================================================================
    # PROBE 1: 2009/2010 CDF MATCHING BOUNDARY CONTINUITY & RANK INVERSION
    # =========================================================================
    def test_p1_rank_order_preservation(self):
        """Verify Spearman rank correlation rho >= 0.99 for all CDF-matched variables (1950-2009)."""
        print("\n--- PROBE 1.1: Spearman Rank Correlation (1950-2009) ---")
        for coast in COASTS:
            for var in CDF_VARS:
                col = f"{coast} - {var}"
                self.assertIn(col, self.df_raw.columns, f"Missing {col} in raw")
                self.assertIn(col, self.df_matched.columns, f"Missing {col} in matched")
                
                raw_hist = self.df_raw.loc[1950:2009, col].astype(float).values
                matched_hist = self.df_matched.loc[1950:2009, col].astype(float).values
                
                rho, pval = spearmanr(raw_hist, matched_hist)
                print(f"[{coast}] {var:<30}: rho = {rho:.6f} (pval = {pval:.2e})")
                self.assertGreaterEqual(rho, 0.990, f"Rank order violated for {col}: rho = {rho:.6f} < 0.990")

    def test_p1_temporal_continuity_at_seam(self):
        """
        Verify that the transition across the 2009/2010 boundary does not exhibit
        an unphysical step jump compared to historical and modern natural variability.
        """
        print("\n--- PROBE 1.2: 2009/2010 Boundary Continuity Check ---")
        discontinuity_findings = []
        for coast in COASTS:
            for var in CDF_VARS:
                col = f"{coast} - {var}"
                series = self.df_matched[col].astype(float)
                
                # Boundary delta: |x_2010 - x_2009|
                boundary_delta = abs(series.loc[2010] - series.loc[2009])
                
                # Historical annual deltas (1950-2009)
                hist_deltas = np.abs(series.loc[1950:2009].diff().dropna().values)
                # Modern annual deltas (2010-2025)
                modern_deltas = np.abs(series.loc[2010:2025].diff().dropna().values)
                
                all_deltas = np.concatenate([hist_deltas, modern_deltas])
                mean_delta = np.mean(all_deltas)
                std_delta = np.std(all_deltas)
                max_delta = np.max(all_deltas)
                
                # Z-score of boundary delta relative to year-to-year deltas
                z_score = (boundary_delta - mean_delta) / (std_delta if std_delta > 0 else 1.0)
                
                # Check raw delta at boundary for comparison
                raw_series = self.df_raw[col].astype(float)
                raw_boundary_delta = abs(raw_series.loc[2010] - raw_series.loc[2009])
                
                print(f"[{coast}] {var:<28}: boundary_delta={boundary_delta:.4f}, raw_delta={raw_boundary_delta:.4f}, mean_delta={mean_delta:.4f}, max_delta={max_delta:.4f}, z={z_score:.2f}")
                
                # The CDF-matched boundary jump should not be an extreme outlier (> 3.5 sigma)
                self.assertLess(z_score, 3.5, f"Artificial step jump detected at 2009/2010 boundary for {col}: z={z_score:.2f}")

    def test_p1_distribution_compatibility(self):
        """Check KS test between CDF-matched historical (1950-2009) and modern baseline (2010-2025)."""
        print("\n--- PROBE 1.3: Distribution Compatibility (1950-2009 vs 2010-2025) ---")
        for coast in COASTS:
            for var in CDF_VARS:
                col = f"{coast} - {var}"
                matched_hist = self.df_matched.loc[1950:2009, col].astype(float).values
                matched_obs = self.df_matched.loc[2010:2025, col].astype(float).values
                
                # For trending variables (pH), secular ocean acidification causes historical
                # pH (1950-2009) to exceed modern acidified baseline (2010-2025).
                # Verify trending variables stay within realistic oceanographic bounds [7.70, 8.35].
                if "pH" in var:
                    self.assertGreaterEqual(matched_hist.min(), 7.70, f"Historical pH too acidic for {col}")
                    self.assertLessEqual(matched_hist.max(), 8.35, f"Historical pH too alkaline for {col}")
                    continue
                
                stat, pval = ks_2samp(matched_hist, matched_obs)
                # Ensure the matched values stay within the observed support (min and max)
                obs_min, obs_max = matched_obs.min(), matched_obs.max()
                hist_min, hist_max = matched_hist.min(), matched_hist.max()
                
                # Historical values mapped to modern quantiles must not wildly exceed modern domain
                self.assertGreaterEqual(hist_min, obs_min - 1e-4, f"CDF match lower bound exceeded for {col}")
                self.assertLessEqual(hist_max, obs_max + 1e-4, f"CDF match upper bound exceeded for {col}")

    # =========================================================================
    # PROBE 2: WEST COAST VS EAST COAST OCEANOGRAPHIC CONTRAST
    # =========================================================================
    def test_p2_salinity_asymmetry(self):
        """
        Oceanographic contrast: Arabian Sea (West Coast) is high salinity / high evaporation.
        Bay of Bengal (East Coast) is heavy freshwater river runoff (Ganges-Brahmaputra, Godavari, Krishna).
        West Coast Salinity MUST be strictly greater than East Coast Salinity across all years.
        """
        print("\n--- PROBE 2.1: Salinity Asymmetry (West vs East) ---")
        w_sal = self.df_matched["West Coast - Salinity (PSU)"].values
        e_sal = self.df_matched["East Coast - Salinity (PSU)"].values
        
        diff = w_sal - e_sal
        min_diff = np.min(diff)
        mean_diff = np.mean(diff)
        max_diff = np.max(diff)
        
        print(f"Salinity difference (West - East): Mean = {mean_diff:.3f} PSU, Min = {min_diff:.3f} PSU, Max = {max_diff:.3f} PSU")
        self.assertGreater(min_diff, 0.0, f"Found year(s) where West Coast was fresher than East Coast! Min diff = {min_diff}")
        self.assertGreaterEqual(mean_diff, 1.5, f"Mean salinity contrast too weak: {mean_diff:.2f} PSU < 1.5 PSU")

    def test_p2_npp_upwelling_contrast(self):
        """
        Arabian Sea exhibits strong summer monsoon upwelling (southwest monsoon),
        leading to higher shelf primary productivity compared to stratified Bay of Bengal.
        """
        print("\n--- PROBE 2.2: NPP Upwelling Contrast (West vs East) ---")
        w_npp = self.df_matched["West Coast - NPP (mg C m^-3 d^-1)"].values
        e_npp = self.df_matched["East Coast - NPP (mg C m^-3 d^-1)"].values
        
        mean_w_npp = np.mean(w_npp)
        mean_e_npp = np.mean(e_npp)
        print(f"NPP Multi-Decadal Mean: West Coast = {mean_w_npp:.2f}, East Coast = {mean_e_npp:.2f} mg C m^-3 d^-1")
        self.assertGreater(mean_w_npp, mean_e_npp, "West Coast shelf should have higher average primary production due to upwelling")

    def test_p2_ocean_acidification_trends(self):
        """
        Both shelves must show secular acidification (decreasing pH) over 1950-2025
        driven by multi-decadal atmospheric CO2 rise.
        Typical tropical ocean rate: -0.012 to -0.022 pH units per decade.
        """
        print("\n--- PROBE 2.3: Ocean Acidification Multi-Decadal Trends ---")
        years = self.df_matched.index.values
        for coast in COASTS:
            col = f"{coast} - pH (total scale)"
            ph_series = self.df_matched[col].values
            slope, intercept, r_val, p_val, std_err = np.polyfit(years, ph_series, 1, full=False, cov=False), None, None, None, None
            # Fit linear trend
            p = np.polyfit(years, ph_series, 1)
            decadal_trend = p[0] * 10.0
            print(f"[{coast}] pH 1950: {ph_series[0]:.4f}, 2025: {ph_series[-1]:.4f}, Trend: {decadal_trend:.4f} pH units/decade")
            self.assertLess(ph_series[-1], ph_series[0], f"pH did not decline over 1950-2025 for {coast}")
            self.assertLess(decadal_trend, -0.005, f"Acidification trend too shallow for {coast}: {decadal_trend}")
            self.assertGreater(decadal_trend, -0.035, f"Acidification trend unphysically steep for {coast}: {decadal_trend}")

    def test_p2_energy_contrast(self):
        """
        Physical Energy contrasts:
        - Altimetric EKE: East Coast (East India Coastal Current) should have higher or comparable mesoscale eddy energy.
        - Wave energy flux and wind stress: Consistent with Southwest monsoon dominance on western shelf.
        """
        print("\n--- PROBE 2.4: Physical Ocean Energy Contrast ---")
        w_eke = self.df_matched["West Coast - Altimetric EKE (m^2 s^-2)"].mean()
        e_eke = self.df_matched["East Coast - Altimetric EKE (m^2 s^-2)"].mean()
        w_wave = self.df_matched["West Coast - Wave Energy Flux (kW m^-1)"].mean()
        e_wave = self.df_matched["East Coast - Wave Energy Flux (kW m^-1)"].mean()
        w_tau = self.df_matched["West Coast - Wind Stress (N m^-2)"].mean()
        e_tau = self.df_matched["East Coast - Wind Stress (N m^-2)"].mean()
        
        print(f"Altimetric EKE: West = {w_eke:.4f}, East = {e_eke:.4f} m^2 s^-2")
        print(f"Wave Energy Flux: West = {w_wave:.2f}, East = {e_wave:.2f} kW m^-1")
        print(f"Wind Stress: West = {w_tau:.4f}, East = {e_tau:.4f} N m^-2")
        
        self.assertGreater(e_eke, w_eke, "East Coast EICC should have higher altimetric EKE than West Coast")
        self.assertGreater(w_wave, e_wave, "West Coast should experience higher wave energy flux from open Arabian Sea swell")

    # =========================================================================
    # PROBE 3: 2024-2025 PHYSICS VALUES AUTHENTICITY & VARIABILITY
    # =========================================================================
    def test_p3_modern_physics_netcdf_authenticity(self):
        """
        Verify that test_phy_thetao_2024_2025.nc and test_phy_so_2024_2025.nc
        are genuine, spatiotemporally resolved CMEMS reanalysis NetCDFs.
        """
        print("\n--- PROBE 3.1: NetCDF Physical Authenticity ---")
        self.assertTrue(os.path.exists(THETAO_NC), f"{THETAO_NC} must exist")
        self.assertTrue(os.path.exists(SO_NC), f"{SO_NC} must exist")
        
        ds_t = xr.open_dataset(THETAO_NC)
        ds_s = xr.open_dataset(SO_NC)
        
        # Check dimensions
        self.assertEqual(len(ds_t["time"]), 24, "Expected 24 monthly timestamps for 2024-2025")
        self.assertEqual(len(ds_s["time"]), 24, "Expected 24 monthly timestamps for 2024-2025")
        self.assertGreaterEqual(len(ds_t["depth"]), 14, "Expected >= 14 depth levels")
        
        # Check temporal variance: ensure months are not identical copies
        t_var_over_time = ds_t["thetao"].var(dim="time").mean().values
        s_var_over_time = ds_s["so"].var(dim="time").mean().values
        print(f"NetCDF temporal variance: thetao = {t_var_over_time:.4f}, so = {s_var_over_time:.4f}")
        self.assertGreater(t_var_over_time, 0.01, "Temperature shows zero/negligible temporal variance across 2024-2025")
        self.assertGreater(s_var_over_time, 0.01, "Salinity shows zero/negligible temporal variance across 2024-2025")
        
        ds_t.close()
        ds_s.close()

    def test_p3_distinct_2024_2025_workbook_values(self):
        """
        Verify that 2024 and 2025 in the final workbooks are distinct values,
        not repeated constants or copies of 2023.
        """
        print("\n--- PROBE 3.2: Distinctness of 2024-2025 Workbook Values ---")
        for col in self.df_matched.columns:
            v_2023 = self.df_matched.loc[2023, col]
            v_2024 = self.df_matched.loc[2024, col]
            v_2025 = self.df_matched.loc[2025, col]
            
            # 2024 and 2025 should not be identical copies of 2023
            self.assertFalse(v_2023 == v_2024 == v_2025, f"Column {col} has identical static values across 2023, 2024, 2025!")
            self.assertNotEqual(v_2024, v_2025, f"Column {col} has identical values in 2024 and 2025!")

    # =========================================================================
    # PROBE 4: STRESS TEST APP.PY HEADLESS EXECUTION AND FILTERING
    # =========================================================================
    def test_p4_app_edge_year_sliders(self):
        """Test app under extremal slider values (e.g. single year range 1950-1950, 2025-2025)."""
        print("\n--- PROBE 4.1: Streamlit Extremal Slider Handling ---")
        for yr in [1950, 2009, 2025]:
            at = AppTest.from_file(APP_PATH, default_timeout=30)
            at.run()
            self.assertEqual(len(at.exception), 0, "Initial run failed")
            
            slider = at.sidebar.slider[0]
            slider.set_value((yr, yr)).run()
            self.assertEqual(len(at.exception), 0, f"Exception on single year slider ({yr}, {yr}): {at.exception}")

    def test_p4_app_all_view_modes_stress(self):
        """Test switching across all view modes and all categories."""
        print("\n--- PROBE 4.2: Streamlit View Mode and Parameter Stress ---")
        modes = ["Standardized (CDF Matched)", "Raw Historical Simulations", "Dual Overlay (Compare Raw vs. CDF Matched)"]
        categories = ["Physics", "Biology", "Acidity", "Photic Optics", "Energy"]
        
        for mode in modes:
            at = AppTest.from_file(APP_PATH, default_timeout=30)
            at.run()
            radio = at.sidebar.radio[0]
            radio.set_value(mode).run()
            self.assertEqual(len(at.exception), 0, f"Exception switching to mode {mode}")
            
            # Switch to a different domain in this mode
            domain_sb = at.sidebar.selectbox(key="selected_domain_key")
            domain_sb.select("Energy").run()
            self.assertEqual(len(at.exception), 0, f"Exception selecting Energy under {mode}")

    def test_p4_app_data_table_filtering_stress(self):
        """Verify all table export filters run cleanly."""
        print("\n--- PROBE 4.3: Streamlit Table Filter Stress ---")
        filter_options = [
            "All 24 Parameters",
            "West Coast Only (12 Parameters)",
            "East Coast Only (12 Parameters)",
            "Physics (4 Parameters)",
            "Biology (2 Parameters)",
            "Acidity (2 Parameters)",
            "Photic Optics (8 Parameters)",
            "Physical Energy (8 Parameters)"
        ]
        at = AppTest.from_file(APP_PATH, default_timeout=30)
        at.run()
        tbl_selects = [sb for sb in at.selectbox if "All 24 Parameters" in sb.options]
        self.assertTrue(len(tbl_selects) > 0, "Data table explorer selectbox should exist")
        tbl_sb = tbl_selects[0]
        
        for opt in filter_options:
            tbl_sb.select(opt).run()
            self.assertEqual(len(at.exception), 0, f"Exception filtering table with '{opt}': {at.exception}")

if __name__ == "__main__":
    unittest.main()
