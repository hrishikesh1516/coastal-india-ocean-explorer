"""
tests/test_dashboard_interactions.py - Automated Streamlit AppTest Suite for Milestone M5
Validates dynamic widget interactions, tab rendering, category switches, parameter switches,
dual-overlay modes, NetCDF spatial mappings, and table explorer exports.
"""

import unittest
import os
from streamlit.testing.v1 import AppTest

class TestStreamlitDashboardInteractions(unittest.TestCase):
    def setUp(self):
        self.app_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app.py"))
        self.assertTrue(os.path.exists(self.app_path), "app.py must exist")

    def test_app_initial_load_clean(self):
        """Verify app runs headlessly on initial load with zero exceptions."""
        at = AppTest.from_file(self.app_path, default_timeout=30)
        at.run()
        self.assertEqual(len(at.exception), 0, f"Exceptions on initial run: {at.exception}")

    def test_app_cdf_matching_toggle(self):
        """Test toggling the CDF matching checkbox."""
        at = AppTest.from_file(self.app_path, default_timeout=30)
        at.run()
        self.assertTrue(len(at.checkbox) > 0, "Expected at least one checkbox")
        # Toggle checkbox off and on
        at.checkbox[0].uncheck().run()
        self.assertEqual(len(at.exception), 0, f"Exception after unchecking CDF: {at.exception}")
        at.checkbox[0].check().run()
        self.assertEqual(len(at.exception), 0, f"Exception after re-checking CDF: {at.exception}")

    def test_app_view_modes(self):
        """Test switching between Standardized, Raw, and Dual Overlay view modes."""
        modes = ["Standardized (CDF Matched)", "Raw Historical Simulations", "Dual Overlay (Compare Raw vs. CDF Matched)"]
        for mode in modes:
            at = AppTest.from_file(self.app_path, default_timeout=30)
            at.run()
            radio_view = at.sidebar.radio[0]
            radio_view.set_value(mode).run()
            self.assertEqual(len(at.exception), 0, f"Exception selecting view mode '{mode}': {at.exception}")

    def test_app_all_categories_and_parameters(self):
        """Test cycling through all 5 categories and their parameters."""
        categories = ["Physics", "Biology", "Acidity", "Photic Optics", "Energy"]
        for cat in categories:
            at = AppTest.from_file(self.app_path, default_timeout=30)
            at.run()
            # Select Category
            cat_sb = at.sidebar.selectbox(key="selected_domain_key")
            cat_sb.select(cat).run()
            self.assertEqual(len(at.exception), 0, f"Exception selecting category '{cat}': {at.exception}")
            
            # Select Variable within that category
            param_sb = at.sidebar.selectbox(key=f"param_select_{cat}")
            for param in list(param_sb.options):
                param_sb.select(param).run()
                self.assertEqual(len(at.exception), 0, f"Exception selecting param '{param}' in '{cat}': {at.exception}")

    def test_app_year_range_filter(self):
        """Test year slider adjustments."""
        at = AppTest.from_file(self.app_path, default_timeout=30)
        at.run()
        slider = at.sidebar.slider[0]
        slider.set_value((1970, 2010)).run()
        self.assertEqual(len(at.exception), 0, f"Exception adjusting year slider: {at.exception}")

    def test_app_data_table_explorer_filters(self):
        """Test filtering the multi-decadal data table by various subsets."""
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
        for opt in filter_options:
            at = AppTest.from_file(self.app_path, default_timeout=30)
            at.run()
            tbl_selects = [sb for sb in at.selectbox if "All 24 Parameters" in sb.options]
            self.assertTrue(len(tbl_selects) > 0, "Data table explorer selectbox should exist")
            tbl_sb = tbl_selects[0]
            tbl_sb.select(opt).run()
            self.assertEqual(len(at.exception), 0, f"Exception filtering table with '{opt}': {at.exception}")

if __name__ == "__main__":
    unittest.main()
