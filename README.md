# Coastal India Multi-Decadal Ocean Explorer (1950–2025)

Multi-decadal (1950–2025) physical, biological, ocean acidity, photic optics, and ocean energy integration across the **West Coast (Arabian Sea Shelf)** and **East Coast (Bay of Bengal Shelf)** of India (5–50 m water depth), plus **38 East Coast coastal stations pH (1993–2025)**.

## Key Deliverables
- **`app.py`**: Interactive Streamlit web dashboard comparing West vs. East shelves across all 24 standardized parameters, 38 East Coast pH stations, NetCDF spatial maps, and data downloads.
- **`Coastal_India_Ocean_Averages_1950_2025_Standardized_CDF_Matched.xlsx`**: Bias-corrected 76-year (1950–2025) dataset using Quantile Delta Mapping (CDF Matching).
- **`Coastal_India_Ocean_Averages_1950_2025.xlsx`**: Raw multi-decadal 24-parameter dataset.
- **`East_Coast_Stations_pH_1993_2025.xlsx`**: Extracted 5–50 m pH (total scale) across 38 East Coast stations (Tajpur to Manapadu).
- **`generate_coastal_excel.py`**, **`pipeline_acidity.py`**, **`pipeline_optics.py`**, **`pipeline_energy.py`**, **`extract_station_ph.py`**: Reproducible data pipelines.

## Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy a Permanent 24/7 Public Link (Streamlit Community Cloud)
1. Push this repository to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Click **New app**, select this repository, branch `main`, and main file `app.py`.
4. Click **Deploy** to receive a permanent public `https://*.streamlit.app` URL.
