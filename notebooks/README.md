# Notebooks

This folder contains the data exploration analysis and validation notebooks for the County-Level Chronic Disease Dashboard with CDC PLACES Data project.

The notebooks document the analytical work that support the interactive Streamlit dashboard.

## Files
### ```data_exploration.ipynb```
Purpose: Explore and characterize the cleaned CDC PLACES county-level dataset.

Includes:
- Structure of each dataset
- Geographic coverage
- Data quality checks
- Distributions and visualizations of the health estimates
- Indicator differences across counties and states
    - Identifying counties with the highest and lowest estimates.
    - Identifying the mean of each county-level estimate per state.
- Relationships between each health indicator
    - Diabetes and obesity
    - Diabetes and lack of health insurance
    - Obesity and lack of health insurance

### ```dashboard_validation.ipynb```
Purpose: Independently evaluate the accuracy and consistency of the data and calculations used in the Streamlit dashboard.

Includes:

## Data Sources
The notebooks use the cleaned datasets included in the project's ```data/``` directory:
- ```places_county_clean_wide.csv```: One row per geographic area, with separate columns for each health indicator and associated confidence limits.
- ```places_county_clean_long.csv```: One row per geographic area, measure, and estimate type.

These files are generated using ```src/clean_data.py``` from the CDC PLACES 2025 release.

## Notes
- PLACES estimates are model-based community-level estimates, not individual patient records.
- County-level estimates should be interpreted with their associated confidence intervals.
- State averages calculated from county estimates are unweighted county averages, not overall state prevalance estimates.
- Correlations between indicators do not establish causation.
- Geographic coverage and boundary differences may affect map visualizations.
