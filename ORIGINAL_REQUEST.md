# Original User Request

## Initial Request — 2026-11-20T16:39:07Z

Acquire, process, and integrate multi-decadal (1950–2025) time-series data for ocean pH (total scale), sunlight/photic zone optics (surface PAR, Kd490, euphotic depth Zeu, 5–50m layer PAR), and physical energy conditions (water column current KE, altimetric EKE, wind stress, wave energy flux P_wave) across the western and eastern continental shelves of the Indian subcontinent (5–50m depth). Apply non-parametric Quantile Delta Mapping (CDF Matching) to harmonize historical simulations (1950–2009) with modern observational reanalyses (2010–2025) and update the project spreadsheets and Streamlit dashboard.

Working directory: d:/nasa panoply
Integrity mode: development

## Requirements

### R1. Ocean Acidity (pH) Pipeline
Acquire 3D ocean pH on the total scale across the 5–50 m depth layer for the Indian coastal shelf (Arabian Sea and Bay of Bengal piecewise coastal shelf boxes) spanning 1950–2025 using CMEMS Global Ocean Biogeochemistry Reanalysis (modern) and CMIP6 Earth System Model ensemble (historical). Apply layer-thickness weighted vertical averaging across the 5–50 m depth band.

### R2. Sunlight & Photic Zone Optics Pipeline
Acquire and compute surface Photosynthetically Active Radiation ($PAR_0$), diffuse attenuation coefficient ($K_d 490$), euphotic depth ($Z_{eu} \approx 4.605 / K_{PAR}$ using Morel et al. 2007 optical formulation), and 5–50 m stratum-integrated PAR for both coastal shelves spanning 1950–2025 using satellite ocean color (MODIS/SeaWiFS via OSU Ocean Productivity / CMEMS) and long-term atmospheric reanalysis (ERA5 downward solar radiation).

### R3. Physical Ocean Energy Pipeline
Acquire and compute physical energy metrics spanning 1950–2025:
1. Layer-thickness weighted 5–50 m current kinetic energy ($KE_{5-50} = \frac{1}{2}(u^2+v^2)$) from GLORYS/CMIP6.
2. Satellite altimetry geostrophic eddy kinetic energy ($EKE = \frac{1}{2}(u_{gosa}^2+v_{gosa}^2)$) from Copernicus Sea Level Anomaly.
3. Surface wind stress ($\tau$) and Kraus-Turner wind stirring power ($U_{10}^3$) from ERA5.
4. Coastal wave energy flux ($P_{wave} \approx \frac{\rho g^2}{64\pi} H_s^2 T_e$) from ERA5 wave reanalysis.

### R4. Quantile Delta Mapping & Dataset Harmonization
Apply non-parametric Quantile Delta Mapping (CDF Matching) calibrated against the 2010–2025 observational baseline to remove structural climate model biases from the 1950–2009 historical series for all new variables, ensuring smooth multi-decadal continuity while preserving historical interannual ranks.

### R5. Data Delivery & Interactive Dashboard Integration
Update and expand the Excel spreadsheets (`Coastal_India_Ocean_Averages_1950_2025.xlsx` and `Coastal_India_Ocean_Averages_1950_2025_Standardized_CDF_Matched.xlsx`) to include all 24 standardized parameters (Physics, Biology, Acidity, Photic Optics, Energy). Update the Streamlit dashboard (`app.py`) to visualize the new parameters with regional shelf comparisons.

## Acceptance Criteria

### Automated Verification & Integrity
- [ ] Automated verification confirms all 76 annual timesteps (1950–2025) are complete with zero NaN or unhandled null values for both coasts across all parameters.
- [ ] Vertical depth averaging strictly enforces layer-thickness weighting across the non-uniform 5–50 m vertical grid rather than simple unweighted arithmetic averaging.
- [ ] CDF matching preserves annual rank-order correlation ($\rho \ge 0.99$) with historical raw simulations while matching 2010–2025 empirical cumulative distribution percentiles.
- [ ] Excel spreadsheets open cleanly and contain properly formatted headers with standard physical/chemical units.
- [ ] Streamlit web application (`app.py`) runs cleanly without errors or deprecated arguments.
