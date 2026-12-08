# CDC PLACES Health Dashboard: Source Code

## src/
Python modules used by the dashboard and the data pipeline.

| File | Purpose |
|------|---------|
| `charts.py` | Builds each Plotly chart (map, rankings, distribution, scatter, selected counties, state bar chart). |
| `clean_data.py` | Command-line script. Cleans the raw CDC PLACES county download and writes the county (wide and long) and national CSVs to `data/`. |
| `dashboard_helpers.py` | Loads the cleaned data and does the calculations: population-weighted state averages, state summaries, correlation, and the county-vs-state comparison table. |


## Usage

Regenerate the cleaned data (see the main README for where to download the raw file):

    python src/clean_data.py <raw_file.csv> data

`dashboard_helpers.py` and `charts.py` are imported by `app.py` and aren't run directly.
