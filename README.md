# CDC PLACES Health Dashboard

Interactive dashboard for comparing county-level chronic disease and health indicators using CDC PLACES data.

<!-- Add a screenshot of the dashboard here once it is running:
![Dashboard screenshot](docs/screenshot.png) -->

## Project Overview

This project develops an interactive dashboard using CDC PLACES county-level data to explore and compare community health indicators across the United States.

The dashboard focuses on three health indicators:

| Indicator | PLACES measure ID |
|---|---|
| Diabetes among adults | `DIABETES` |
| Obesity among adults | `OBESITY` |
| Lack of health insurance among adults aged 18-64 | `ACCESS2` |

Users will be able to filter by state and county, compare indicators, and explore differences in estimated chronic disease burden across communities.

## Data Source

CDC PLACES: Local Data for Better Health, County Data, 2025 Release.

Dataset: https://data.cdc.gov/500-Cities-Places/PLACES-Local-Data-for-Better-Health-County-Data-20/swc5-untb

**Data notes:** PLACES values are model-based estimates, not direct survey counts for each county. Treat small differences between counties with caution, and use the confidence intervals included in the dataset when interpreting comparisons.

**Coverage:** Kentucky and Pennsylvania are not included. CDC did not provide estimates for these states for the 2023 BRFSS-based measures (diabetes, obesity, lack of health insurance) in the 2025 release.

### Getting the data

The cleaned data is already included in the repository, so you can use it directly:

- `data/places_county_clean_wide.csv`: one row per county with the diabetes, obesity and uninsured percentages (age-adjusted), confidence limits and population. The dashboard loads this file.
- `data/places_county_clean_long.csv`: one row per county, measure and estimate type, including crude prevalence.
- `data/places_national_clean.csv`: CDC's national estimate for the same three indicators (one row).

When loading the data in pandas, keep the county code as text so leading zeros are preserved:

```python
import pandas as pd

df = pd.read_csv("data/places_county_clean_wide.csv", dtype={"locationid": str})
```

To regenerate the cleaned files from the raw CDC data:

1. Download the county-level CSV from the dataset link above.
2. Run:

   ```bash
   python src/clean_data.py <raw_file.csv> data
   ```

The script keeps the three dashboard indicators (`DIABETES`, `OBESITY`, `ACCESS2`), removes missing and duplicate rows, and writes the county and national CSVs to the `data/` folder.


## Dashboard

Use the sidebar to pick a state (or all states), an indicator, and any counties you want to compare. The dashboard has these tabs:

- **Map**: county map of the selected indicator, with selected counties outlined.
- **County rankings**: highest or lowest counties, with 95% confidence intervals and lines for the state and national values.
- **Distribution**: how the indicator is spread across counties.
- **Compare indicators**: scatter plot of any two indicators, with a trend line and correlation.
- **Selected counties**: each selected county next to its state average and the national estimate, plus a table that marks a county as higher or lower than its state only when its whole confidence interval is above or below the state average.
- **State summaries**: county average, median, range and rank for every state.
- **Data table**: the county data in view, with a CSV download.

How the numbers are calculated:

- State averages are population-weighted: each county's estimate is weighted by its adult population (`totalpop18plus`), so large counties count more than small ones. The uninsured measure covers ages 18-64, but the file only has the 18+ population, so that is used as the weight for all three indicators.
- State averages are calculated from the county estimates, so they are close to, but not exactly the same as, CDC's own state estimates.
- The U.S. numbers (the all-states headline numbers, the dotted U.S. lines and the "vs U.S." comparisons) are CDC's own national estimate from `data/places_national_clean.csv`. If that file is missing, the dashboard falls back to the population-weighted average of all counties in the file.
- The State summaries tab also shows the simple county average, where every county counts the same, and the median county.
- The map needs an internet connection the first time it loads, to download county outlines.
  
## Limitations

- Values are model-based estimates, not direct counts. Small counties have wide confidence intervals.
- One year of data (2023 estimates, 2025 release), at county level, so results can't show cause or individual risk.
- Kentucky and Pennsylvania are not included because CDC did not provide these measures for them.
- Connecticut (planning regions) and two Alaska areas appear blank on the map because the map outlines use older boundaries.

## AI Use

See [AI_USAGE.md](AI_USAGE.md) for the models, key prompts, what AI did and didn't do, and how we checked its work.

## Contributions

- **Afrah Beshir:** data cleaning and preparation, data documentation
- **Van Mont:** Streamlit dashboard, charts and helper code
- **Taylor DiMenna:** data exploration notebook, presentation slides, and poster
    
## Technologies

- Python 3.12 or newer
- pandas, NumPy
- Plotly and Streamlit (dashboard)
- matplotlib and seaborn (exploration notebook)
- Jupyter
- GitHub

## Repository Structure

```
cdc-places-health-dashboard/
├── data/              # Cleaned CDC PLACES files (county and national) used by the dashboard
├── notebooks/         
    ├──data_exploration.ipynb  # Data exploration
├── src/
    ├──clean_data.py           # Cleans the raw CDC download into data/
    ├──dashboard_helpers.py    # Loads the data and calculates averages
    ├──charts.py               # Builds each dashboard chart
├── .gitignore          # Aspects of project that git should ignore
├── .streamlit/config.toml   # Streamlit settings
├── AI_USAGE.md              # How we used AI
├── app.py             # Streamlit dashboard (page layout, filters and text)
├── requirements.txt   # Project dependencies
└── README.md          # Project overview and setup instuctions
```

## Running the Project

1. Clone the repository and move into it:

   ```bash
   git clone https://github.com/Amy123-hash/cdc-places-health-dashboard.git
   cd cdc-places-health-dashboard
   ```

2. Create virtual environment (Python 3.12 or newer):

   ```bash
   python -m venv venv
   ```

3. Activate virtual environment (Python 3.12 or newer):

   ```bash
   source venv/bin/activate        # macOS/Linux
   source venv/Scripts/activate    # Git for Windows
   .\venv\Scripts\Activate.ps1     # Windows Powershell
   ```

4. Install the pinned dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

5. The cleaned data is already in `data/`, so there is nothing to download. To rebuild it from a fresh CDC export, see [Getting the data](#getting-the-data).

6. Explore the data within the notebook:
From the repository root, run:

   ```bash
   jupyter notebook notebooks/data_exploration.ipynb
   ```

7. Launch the dashboard:

   Open a second terminal and navigate to repository

   ```bash
   cd cdc-places-health-dashboard
   ```

   Create virtual environment (Python 3.12 or newer):

   ```bash
   python -m venv venv
   ```

   Activate virtual environment (Python 3.12 or newer):

   ```bash
   source venv/bin/activate        # macOS/Linux
   source venv/Scripts/activate    # Git for Windows
   .\venv\Scripts\Activate.ps1     # Windows Powershell
   ```

   Launch the dashboard itself

   ```bash
   streamlit run app.py
   ```

## Team Members

- Taylor DiMenna
- Van Mont
- Afrah Beshir

## Project Status

Final project, completed December 2026
