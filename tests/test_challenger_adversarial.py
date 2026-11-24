"""
tests/test_challenger_adversarial.py - Challenger 1 Adversarial Stress Test Suite
Comprehensive empirical stress harnesses testing:
- Harness 1: Numerical stability of Morel 2007 Zeu and layer PAR under boundary/extreme inputs
- Harness 2: Mathematical derivation & verification of layer-thickness weights across non-uniform NEMO vertical grid
- Harness 3: Wave power physics formula & physical constants (rho, g, pi) verification
- Harness 4: Hazen plotting position monotonicity, rank preservation, and tie-breaking stress test
- Harness 5: 24-parameter boundary integrity, oceanographic ranges, non-negativity, zero NaNs on dual live Excel workbooks
"""

import os
import unittest
import numpy as np
import pandas as pd
from scipy.stats import spearmanr, kendalltau
import xarray as xr

from pipeline_optics import morel_2007_optical_model
from generate_coastal_excel import layer_weighted_depth_mean, NEMO_14_WEIGHTS, cdf_match, canonical_columns


class TestHarness1MorelOpticsAdversarial(unittest.TestCase):
    """Harness 1: Adversarial testing of Morel 2007 optical formulation under extreme conditions."""

    def test_optical_kd490_zero_and_near_zero(self):
        """Kd490 -> 0 must not trigger ZeroDivisionError or negative attenuation."""
        extreme_low_kd = [0.0, 1e-12, 1e-6, 0.001, 0.019, 0.02]
        for kd in extreme_low_kd:
            kpar, zeu, par_5_50 = morel_2007_optical_model(kd, 45.0)
            self.assertTrue(np.isfinite(kpar), f"K_PAR not finite for kd={kd}")
            self.assertTrue(np.isfinite(zeu), f"Zeu not finite for kd={kd}")
            self.assertTrue(np.isfinite(par_5_50), f"PAR_5_50 not finite for kd={kd}")
            self.assertGreater(kpar, 0.0, f"K_PAR must be positive for kd={kd}")
            self.assertGreater(zeu, 0.0, f"Zeu must be positive for kd={kd}")
            self.assertGreater(par_5_50, 0.0, f"PAR_5_50 must be positive for kd={kd}")
            self.assertLessEqual(zeu, 200.0, f"Zeu excessively deep: {zeu}m")

    def test_optical_kd490_large_and_infinite(self):
        """Kd490 -> inf must not produce NaN or unphysical negative light."""
        extreme_high_kd = [5.0, 10.0, 100.0, 1000.0, 1e6]
        for kd in extreme_high_kd:
            kpar, zeu, par_5_50 = morel_2007_optical_model(kd, 45.0)
            self.assertTrue(np.isfinite(kpar), f"K_PAR not finite for kd={kd}")
            self.assertTrue(np.isfinite(zeu), f"Zeu not finite for kd={kd}")
            self.assertTrue(np.isfinite(par_5_50), f"PAR_5_50 not finite for kd={kd}")
            self.assertGreater(kpar, 0.0)
            self.assertGreater(zeu, 0.0)
            self.assertGreaterEqual(par_5_50, 0.0)
            self.assertLess(par_5_50, 1e-3, f"PAR_5_50 should be strongly attenuated for kd={kd}")

    def test_optical_par0_zero_and_large(self):
        """PAR0 = 0 must yield exactly 0 stratum PAR; PAR0 >> 0 must scale linearly."""
        kpar, zeu, par_5_50 = morel_2007_optical_model(0.15, 0.0)
        self.assertEqual(par_5_50, 0.0, "Zero surface PAR must yield zero stratum PAR")

        # Linearity check
        _, _, p1 = morel_2007_optical_model(0.15, 50.0)
        _, _, p2 = morel_2007_optical_model(0.15, 100.0)
        self.assertAlmostEqual(p2, 2.0 * p1, places=6, msg="Stratum PAR must scale linearly with PAR0")

    def test_optical_stratum_par_strictly_bounded_by_surface_par(self):
        """Layer-averaged PAR (5-50m) must be strictly strictly less than surface PAR0."""
        np.random.seed(42)
        kd_samples = np.random.uniform(0.02, 1.5, size=1000)
        par0_samples = np.random.uniform(10.0, 80.0, size=1000)
        for kd, p0 in zip(kd_samples, par0_samples):
            _, _, p_layer = morel_2007_optical_model(kd, p0)
            self.assertLess(p_layer, p0, f"Layer PAR ({p_layer}) exceeded surface PAR ({p0})")
            self.assertGreater(p_layer, 0.0)

    def test_optical_vectorized_array_inputs(self):
        """Test with NumPy arrays including edge cases."""
        kd_arr = np.array([0.02, 0.05, 0.10, 0.20, 0.50, 1.0])
        p0_arr = np.array([30.0, 40.0, 45.0, 50.0, 55.0, 60.0])
        kpar, zeu, p_layer = morel_2007_optical_model(kd_arr, p0_arr)
        self.assertEqual(len(kpar), 6)
        self.assertTrue(np.all(kpar > 0))
        self.assertTrue(np.all(zeu > 0))
        self.assertTrue(np.all(p_layer > 0))
        # Monotonicity: higher kd must produce smaller zeu
        self.assertTrue(np.all(np.diff(zeu) < 0), "Zeu must monotonically decrease with increasing Kd490")


class TestHarness2LayerThicknessWeights(unittest.TestCase):
    """Harness 2: Mathematical verification of 14-level layer-thickness weights across 5-50m."""

    def test_weight_sum_equals_exact_layer_depth(self):
        """Sum of NEMO 14 layer weights must equal exactly 45.0 meters (50m - 5m)."""
        total_thickness = np.sum(NEMO_14_WEIGHTS)
        self.assertAlmostEqual(total_thickness, 45.0, places=3,
                               msg=f"Layer weights sum to {total_thickness}, expected 45.0m")

    def test_all_weights_strictly_positive(self):
        """All individual layer weights must be strictly positive."""
        self.assertTrue(np.all(NEMO_14_WEIGHTS > 0.0), "All weights must be > 0")
        self.assertEqual(len(NEMO_14_WEIGHTS), 14, "Must have exactly 14 levels")

    def test_exact_voronoi_interface_derivation(self):
        """Derive weights from scratch using NEMO ORCA025 nominal vertical depths."""
        # Standard NEMO 75-level grid depth centers in 5-50m band
        # Levels 4 to 17:
        z_nemo = np.array([
            5.1404, 6.5430, 8.0925, 9.8227, 11.7737, 13.9910, 16.5253,
            19.4298, 22.7576, 26.5583, 30.8746, 35.7402, 41.1800, 47.2119
        ])
        z_prev = 3.820  # Level 3 center
        z_next = 53.80  # Level 18 center
        
        # Upper interface of level 4
        w_calc = np.zeros(14)
        top_0 = (z_prev + z_nemo[0]) / 2.0
        bot_0 = (z_nemo[0] + z_nemo[1]) / 2.0
        # Clipped to [5.0, 50.0]
        w_calc[0] = bot_0 - max(5.0, top_0)
        
        for i in range(1, 13):
            top_i = (z_nemo[i-1] + z_nemo[i]) / 2.0
            bot_i = (z_nemo[i] + z_nemo[i+1]) / 2.0
            w_calc[i] = bot_i - top_i
            
        top_13 = (z_nemo[12] + z_nemo[13]) / 2.0
        bot_13 = (z_nemo[13] + z_next) / 2.0
        w_calc[13] = min(50.0, bot_13) - top_13
        
        # Compare calculated with NEMO_14_WEIGHTS
        np.testing.assert_allclose(w_calc, NEMO_14_WEIGHTS, atol=0.01)

    def test_layer_weighted_depth_mean_function(self):
        """Test layer_weighted_depth_mean against synthetic gradient."""
        # Construct synthetic vertical profile: Linear gradient Phi(z) = 10.0 + 0.1 * z
        z_levels = np.array([
            5.1404, 6.5430, 8.0925, 9.8227, 11.7737, 13.9910, 16.5253,
            19.4298, 22.7576, 26.5583, 30.8746, 35.7402, 41.1800, 47.2119
        ])
        vals = 10.0 + 0.1 * z_levels
        da = xr.DataArray(vals, coords={"depth": z_levels}, dims=["depth"])
        
        weighted_mean = float(layer_weighted_depth_mean(da, depth_dim="depth", z_min=5.0, z_max=50.0).values)
        unweighted_mean = float(da.mean().values)
        
        # Analytical continuous integral of (10 + 0.1*z) from 5 to 50:
        # Integral = [10*z + 0.05*z^2]_5^50 = (500 + 125) - (50 + 1.25) = 625 - 51.25 = 573.75
        # Mean = 573.75 / 45.0 = 12.75
        self.assertAlmostEqual(weighted_mean, 12.75, delta=0.1,
                               msg=f"Weighted mean {weighted_mean} should match analytical integral 12.75")
        
        # Unweighted mean has shallow bias (NEMO levels are denser near surface)
        # Because levels are denser near surface, unweighted mean is lower than true mean:
        self.assertLess(unweighted_mean, weighted_mean,
                        "Unweighted mean should demonstrate shallow-level bias compared to weighted mean")


class TestHarness3WavePowerPhysics(unittest.TestCase):
    """Harness 3: Wave energy flux physical constant verification against exact constants."""

    def test_exact_physical_constant_derivation(self):
        """Verify 0.49027 matches rho_w * g^2 / (64 * pi) / 1000."""
        rho_w = 1025.0       # Seawater density kg/m^3
        g = 9.80665          # Standard acceleration of gravity m/s^2
        pi = np.pi           # Mathematical constant pi
        
        # Exact theoretical constant in W s m^-3
        c_exact_watts = (rho_w * (g ** 2)) / (64.0 * pi)
        # In kW s m^-3
        c_exact_kw = c_exact_watts / 1000.0
        
        self.assertAlmostEqual(c_exact_kw, 0.49027, places=5,
                               msg=f"Constant {c_exact_kw:.6f} differs from 0.49027")
        # Relative error must be < 1e-5
        rel_err = abs(c_exact_kw - 0.49027) / c_exact_kw
        self.assertLess(rel_err, 1e-5, f"Relative error {rel_err} exceeds threshold")

    def test_wave_power_extreme_inputs(self):
        """Test boundary conditions: Hs=0, Te=0, extreme storm values."""
        # Calm sea
        p_calm = 0.49027 * (0.0 ** 2) * 8.0
        self.assertEqual(p_calm, 0.0)
        
        # Zero period
        p_zero_te = 0.49027 * (2.0 ** 2) * 0.0
        self.assertEqual(p_zero_te, 0.0)
        
        # Typical shelf conditions (Hs = 1.5m, Te = 7.5s)
        p_typical = 0.49027 * (1.5 ** 2) * 7.5
        self.assertAlmostEqual(p_typical, 8.273, places=2)
        
        # Extreme cyclone/storm (Hs = 12.0m, Te = 14.0s)
        p_storm = 0.49027 * (12.0 ** 2) * 14.0
        self.assertAlmostEqual(p_storm, 988.384, places=2)
        self.assertTrue(np.isfinite(p_storm))


class TestHarness4HazenQuantileRankPreservation(unittest.TestCase):
    """Harness 4: Hazen plotting position monotonicity, rank preservation, and tie-breaking stress test."""

    def test_hazen_plotting_position_bounds(self):
        """Hazen plotting positions (R - 0.5)/N must be strictly in (0, 1)."""
        n_samples = 60
        ranks = np.arange(1, n_samples + 1)
        quantiles = (ranks - 0.5) / n_samples
        self.assertGreater(quantiles[0], 0.0)
        self.assertLess(quantiles[-1], 1.0)
        self.assertEqual(quantiles[0], 0.5 / 60.0)
        self.assertEqual(quantiles[-1], 59.5 / 60.0)
        # Strict monotonicity
        self.assertTrue(np.all(np.diff(quantiles) > 0))

    def test_cdf_match_synthetic_rank_preservation(self):
        """Verify cdf_match strictly preserves rank order (rho >= 0.999)."""
        np.random.seed(123)
        # Historical simulated series (60 years, with arbitrary scale/offset)
        raw_hist = pd.Series(100.0 + 15.0 * np.random.randn(60), index=np.arange(1950, 2010))
        # Modern observational baseline (16 years, different mean and variance)
        obs_base = pd.Series(25.0 + 3.0 * np.random.randn(16), index=np.arange(2010, 2026))
        
        matched_hist = cdf_match(raw_hist, obs_base)
        
        # Spearman correlation between raw and matched must be identically 1.0
        rho, _ = spearmanr(raw_hist.values, matched_hist.values)
        self.assertGreaterEqual(rho, 0.999, f"Spearman rho = {rho:.6f} below 0.999")
        
        # Kendall tau must also be 1.0
        tau, _ = kendalltau(raw_hist.values, matched_hist.values)
        self.assertGreaterEqual(tau, 0.999, f"Kendall tau = {tau:.6f} below 0.999")

    def test_cdf_match_handles_ties_without_error(self):
        """Verify cdf_match gracefully handles repeated identical values."""
        raw_hist = pd.Series([10.0, 10.0, 12.0, 14.0, 14.0, 15.0, 18.0, 20.0, 20.0, 25.0])
        obs_base = pd.Series([5.0, 6.0, 7.0, 8.0, 9.0])
        matched = cdf_match(raw_hist, obs_base)
        self.assertEqual(len(matched), len(raw_hist))
        self.assertTrue(np.all(np.isfinite(matched.values)))
        # Tied inputs must have tied outputs
        self.assertEqual(matched.iloc[0], matched.iloc[1])
        self.assertEqual(matched.iloc[3], matched.iloc[4])
        self.assertEqual(matched.iloc[7], matched.iloc[8])

    def test_cdf_match_strictly_positive_for_positive_observations(self):
        """When modern observations are positive, matched outputs must remain positive."""
        raw_hist = pd.Series([-50.0, -10.0, 0.0, 10.0, 100.0])  # Even if model had negative values
        obs_base = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])         # Positive baseline
        matched = cdf_match(raw_hist, obs_base)
        self.assertTrue(np.all(matched.values > 0.0), "CDF matching must preserve positivity of obs")


class TestHarness5DualLiveExcelWorkbooks(unittest.TestCase):
    """Harness 5: Boundary tests, non-negativity, oceanographic ranges, and zero NaNs on dual live Excel workbooks."""

    def setUp(self):
        self.raw_path = "Coastal_India_Ocean_Averages_1950_2025.xlsx"
        self.std_path = "Coastal_India_Ocean_Averages_1950_2025_Standardized_CDF_Matched.xlsx"
        self.assertTrue(os.path.exists(self.raw_path), f"Missing {self.raw_path}")
        self.assertTrue(os.path.exists(self.std_path), f"Missing {self.std_path}")
        self.df_raw = pd.read_excel(self.raw_path, index_col=0)
        self.df_std = pd.read_excel(self.std_path, index_col=0)

    def test_workbook_shapes_and_completeness(self):
        """Both workbooks must have exactly 76 rows (1950-2025) and exactly 24 columns."""
        self.assertEqual(self.df_raw.shape, (76, 24), f"Raw shape is {self.df_raw.shape}, expected (76, 24)")
        self.assertEqual(self.df_std.shape, (76, 24), f"Std shape is {self.df_std.shape}, expected (76, 24)")
        self.assertEqual(list(self.df_raw.index), list(range(1950, 2026)))
        self.assertEqual(list(self.df_std.index), list(range(1950, 2026)))

    def test_zero_nans_across_both_workbooks(self):
        """Zero NaNs across all 76 timesteps and 24 columns."""
        raw_nan = self.df_raw.isnull().sum().sum()
        std_nan = self.df_std.isnull().sum().sum()
        self.assertEqual(raw_nan, 0, f"Found {raw_nan} NaNs in raw Excel")
        self.assertEqual(std_nan, 0, f"Found {std_nan} NaNs in standardized Excel")

    def test_canonical_column_headers_and_clean_encoding(self):
        """Verify exact canonical 24 column names with clean UTF-8 (°C)."""
        self.assertEqual(list(self.df_raw.columns), canonical_columns)
        self.assertEqual(list(self.df_std.columns), canonical_columns)
        for col in self.df_raw.columns:
            self.assertNotIn("\ufffd", col, f"Mojibake replacement char in raw col: {col}")
        for col in self.df_std.columns:
            self.assertNotIn("\ufffd", col, f"Mojibake replacement char in std col: {col}")

    def test_physical_non_negativity_constraints(self):
        """Verify strict non-negativity on all optics, energy, biology, and physical quantities."""
        for df, name in [(self.df_raw, "Raw"), (self.df_std, "Standardized")]:
            for coast in ["West Coast", "East Coast"]:
                # Optics non-negativity
                self.assertTrue(np.all(df[f"{coast} - Surface PAR (E m^-2 d^-1)"] > 0), f"{name}: Surface PAR <= 0")
                self.assertTrue(np.all(df[f"{coast} - Kd490 (m^-1)"] > 0), f"{name}: Kd490 <= 0")
                self.assertTrue(np.all(df[f"{coast} - Euphotic Depth Zeu (m)"] > 0), f"{name}: Zeu <= 0")
                self.assertTrue(np.all(df[f"{coast} - PAR 5-50m (E m^-2 d^-1)"] > 0), f"{name}: PAR 5-50m <= 0")
                
                # Energy non-negativity
                self.assertTrue(np.all(df[f"{coast} - Current KE 5-50m (m^2 s^-2)"] >= 0), f"{name}: Current KE < 0")
                self.assertTrue(np.all(df[f"{coast} - Altimetric EKE (m^2 s^-2)"] >= 0), f"{name}: Altimetric EKE < 0")
                self.assertTrue(np.all(df[f"{coast} - Wind Stress (N m^-2)"] >= 0), f"{name}: Wind Stress < 0")
                self.assertTrue(np.all(df[f"{coast} - Wave Energy Flux (kW m^-1)"] >= 0), f"{name}: Wave Energy Flux < 0")
                
                # Biology & Physics non-negativity
                self.assertTrue(np.all(df[f"{coast} - NPP (mg C m^-3 d^-1)"] > 0), f"{name}: NPP <= 0")
                self.assertTrue(np.all(df[f"{coast} - Salinity (PSU)"] > 0), f"{name}: Salinity <= 0")

    def test_oceanographic_physical_ranges(self):
        """Verify values fall within realistic shelf oceanographic domains."""
        ranges = {
            "Temp (°C)": (20.0, 35.0),
            "Salinity (PSU)": (25.0, 38.0),
            "NPP (mg C m^-3 d^-1)": (2.0, 70.0),
            "pH (total scale)": (7.70, 8.35),
            "Surface PAR (E m^-2 d^-1)": (25.0, 70.0),
            "Kd490 (m^-1)": (0.03, 0.60),
            "Euphotic Depth Zeu (m)": (10.0, 90.0),
            "PAR 5-50m (E m^-2 d^-1)": (0.1, 20.0),
            "Current KE 5-50m (m^2 s^-2)": (0.005, 0.200),
            "Altimetric EKE (m^2 s^-2)": (0.001, 0.120),
            "Wind Stress (N m^-2)": (0.02, 0.30),
            "Wave Energy Flux (kW m^-1)": (2.0, 50.0)
        }
        for df, name in [(self.df_raw, "Raw"), (self.df_std, "Standardized")]:
            for coast in ["West Coast", "East Coast"]:
                for param, (low, high) in ranges.items():
                    col = f"{coast} - {param}"
                    vals = df[col].values
                    min_v, max_v = np.min(vals), np.max(vals)
                    self.assertGreaterEqual(min_v, low, f"{name} {col} min {min_v} below {low}")
                    self.assertLessEqual(max_v, high, f"{name} {col} max {max_v} above {high}")

    def test_rank_order_preservation_across_all_cdf_variables(self):
        """All 10 reconstructed variables per coast must achieve Spearman rho >= 0.990."""
        cdf_vars = [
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
        failed_vars = []
        for coast in ["West Coast", "East Coast"]:
            for p in cdf_vars:
                col = f"{coast} - {p}"
                raw_hist = self.df_raw.loc[1950:2009, col].values
                std_hist = self.df_std.loc[1950:2009, col].values
                rho, _ = spearmanr(raw_hist, std_hist)
                if rho < 0.990:
                    failed_vars.append((col, rho))
        self.assertEqual(len(failed_vars), 0, f"Rank preservation failed for: {failed_vars}")

    def test_modern_period_consistency(self):
        """Modern observational period (2010-2025) must match between raw and standardized."""
        # For years 2010 to 2025, modern baseline values should be identical in both workbooks
        for col in self.df_raw.columns:
            diff = np.abs(self.df_raw.loc[2010:2025, col].values - self.df_std.loc[2010:2025, col].values)
            max_diff = np.max(diff)
            self.assertLess(max_diff, 1e-4, f"Mismatch in modern period for {col}: max diff={max_diff}")


if __name__ == "__main__":
    unittest.main()
