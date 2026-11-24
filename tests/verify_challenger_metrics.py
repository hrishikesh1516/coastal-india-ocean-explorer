"""
tests/verify_challenger_metrics.py
Extracts exact numerical ranges, rank correlations, Kendall's tau, and continuity deltas.
"""

import pandas as pd
import numpy as np
from scipy.stats import spearmanr, kendalltau

df_raw = pd.read_excel('Coastal_India_Ocean_Averages_1950_2025.xlsx', index_col=0)
df_std = pd.read_excel('Coastal_India_Ocean_Averages_1950_2025_Standardized_CDF_Matched.xlsx', index_col=0)

print(f"Raw Shape: {df_raw.shape}, NaNs: {df_raw.isna().sum().sum()}")
print(f"Std Shape: {df_std.shape}, NaNs: {df_std.isna().sum().sum()}")

print("\n" + "="*95)
print(f"{'Parameter':<42} | {'Raw Range':<16} | {'Std Range':<16} | {'Spearman rho':<12} | {'Kendall tau':<11}")
print("="*95)

cdf_vars = [
    'NPP (mg C m^-3 d^-1)', 'pH (total scale)', 'Surface PAR (E m^-2 d^-1)',
    'Kd490 (m^-1)', 'Euphotic Depth Zeu (m)', 'PAR 5-50m (E m^-2 d^-1)',
    'Current KE 5-50m (m^2 s^-2)', 'Altimetric EKE (m^2 s^-2)',
    'Wind Stress (N m^-2)', 'Wave Energy Flux (kW m^-1)'
]

for col in df_raw.columns:
    r_vals = df_raw[col].values
    s_vals = df_std[col].values
    r_str = f"[{r_vals.min():.3f}, {r_vals.max():.3f}]"
    s_str = f"[{s_vals.min():.3f}, {s_vals.max():.3f}]"
    
    # Historical rank correlation (1950-2009)
    is_cdf = any(cv in col for cv in cdf_vars)
    if is_cdf:
        rho, _ = spearmanr(df_raw.loc[1950:2009, col], df_std.loc[1950:2009, col])
        tau, _ = kendalltau(df_raw.loc[1950:2009, col], df_std.loc[1950:2009, col])
        rho_str = f"{rho:.6f}"
        tau_str = f"{tau:.6f}"
    else:
        rho_str = "N/A (Phys)"
        tau_str = "N/A"
    print(f"{col:<42} | {r_str:<16} | {s_str:<16} | {rho_str:<12} | {tau_str:<11}")

# Check 2010-2025 modern baseline exact match
max_mod_diff = 0.0
for col in df_raw.columns:
    d = np.max(np.abs(df_raw.loc[2010:2025, col].values - df_std.loc[2010:2025, col].values))
    if d > max_mod_diff:
        max_mod_diff = d
print(f"\nMax absolute discrepancy in modern baseline (2010-2025): {max_mod_diff:.8f}")

# Check transition jump at 2009->2010:
print("\nTransition step-change between 2009 and 2010 (Raw Delta vs Std Delta):")
for col in df_raw.columns:
    if any(cv in col for cv in cdf_vars):
        delta_raw = abs(df_raw.loc[2010, col] - df_raw.loc[2009, col])
        delta_std = abs(df_std.loc[2010, col] - df_std.loc[2009, col])
        print(f"  {col:<42}: Raw |2010-2009| = {delta_raw:.4f}, Std |2010-2009| = {delta_std:.4f}")
