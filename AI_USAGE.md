# Dashboard development - Van Mont
## MODELS:

- Claude by Anthropic
- Opus 4.5

Claude worked in its own cloud workspace, where it cloned our repo. It read the cleaned CSV, and helped with cowork with the user where the AI made a plan before it acted and did not do anything until the user reviewed it.

AI coworked with the user to generate `app.py`, `src/charts.py`, `src/dashboard_helpers.py` and `.streamlit/config.toml`

## Key Prompts Used

- Review the repository and cleaned CSV file. Create a plan for building the Streamlit dashboard, but do not make any changes until I approve the plan.
- Calculate weighted averages rather than simply averaging county prevalence values.
- Move the chart generation code into `src/charts.py` to make `app.py` more readable and modular.
- What caused these Git errors, and how can I transfer the changed files to my Mac?
- Verify that the committed files match the versions that were tested.

## Where AI output went wrong or got corrected?

AI tried to export the code to my MAC as a git bundle files which failed on my Mac.

```text
fatal: '/Users/vanmont/Downloads/van-dashboard.bundle' does not appear to be a git repository
fatal: Could not read from remote repository.
error: pathspec 'van-dashboard' did not match any file(s) known to git
Error: Invalid value: File does not exist: app.py
```

I pasted the output into the chat. Claude said git couldn't find the bundle file, so every command after it failed too. It gave me a zip of the four changed files instead and I committed from that.

Claude built everything in one big `app.py`, which grew to around 160 lines, with a couple over 100 characters which was just one giant script.

Because of this we moved the chart code into `src/charts.py`

After I pushed the three Dec 1 commits, my terminal showed that git pull had brought in new commits from other froup members first. Claude told me not to merge yet because it thought its zips might have overwritten their README edits. I then compared the branch with main and found the zips were built on that same commit, so nothing of theirs was lost. I merged after that.

## How We Double Checked:

- Ran the app with Streamlit's test runner on 7 filter combinations (all states, Colorado, Colorado with 3 counties, DC, Delaware, Texas lowest counties, counties from different states)
- Recalculated averages from the CSV and compared them with the app
- Same check after the weighting change
- Before-and-after snapshot of the 7 combinations when the chart code moved
- Removed the national file to test the fallback
- Pushed commits compared with the tested versions

---

# Data cleaning and preparation - Afrah Beshir

## Model

- Claude by Anthropic, used in the Claude app (configured model: Claude Sonnet 5.5). 
- Claude worked in a cloud workspace with no access to the full CDC file, so it tested code on small made-up samples only. All runs on the real data were done by us in Google Colab.

## What AI did and what we did

| AI | Us |
|---|---|
| Drafted `src/clean_data.py` and its revisions | Ran it on the full CDC file in Colab and pasted the output back |
| Drafted the main README and `data/README.md` | Decided what to commit and uploaded the cleaned files to GitHub |
| Drafted starter exploration notebook code | Ran it, and the team used a teammate's notebook for the final analysis |
| Helped debug Colab and GitHub errors from pasted error messages | Judged what the results meant and which fixes to keep |
| Drafted slide and poster wording | Edited it and chose what to present |

## Key Prompts Used

- The population column is blank for most counties. Could the commas in the numbers be causing it?
- The national estimates are missing from the cleaned data. Fix the cleaning script so the dashboard can use them.
- Why does Pennsylvania appear in the raw data if it is missing from the cleaned file?

## Where AI output went wrong or got corrected

- **Blank population column.** The first script turned numbers like "58,805" into blanks. A teammate noticed in the dashboard. We fixed it by stripping the commas, and population is now complete.
- **Fake "United States" state.** The first script treated CDC's national summary row as a county, creating a fake state with 335 million people. We spotted it in the output and removed it. That later cost us the national estimate the dashboard needed, so the script now saves it separately in `places_national_clean.csv`.
- **Kentucky and Pennsylvania.** The AI's first guess was that they were missing one measure. The data showed they have none of the three, and CDC's release notes confirm no 2023 estimates for these states. We documented it instead of "fixing" it.
- **Setup mistakes.** An old script version kept running in Colab, a placeholder filename caused "file not found," and a cut-off file upload caused a parser error. We re-downloaded the data and reran.
- **Untested charts.** The AI could only test on fake data and could not run the plotting libraries, so we ran everything on the real data.

## How we double-checked

- Row counts at each step: 229,298 raw rows, 17,748 after keeping the three indicators, 17,736 after removing the national row and empty rows, 2,956 areas in the final file.
- After cleaning: no duplicate IDs, no missing values, no "United States" row, no blank population, 49 states/DC.
- Reloaded the published files directly from GitHub and repeated the checks.
- Looked at the raw Kentucky and Pennsylvania rows and read CDC's release notes.

## Project limitations (data side)

- Values are model-based estimates, not direct counts, so small counties have wide confidence intervals.
- One year of data (2023 estimates, 2025 release), at county level, so it can't show cause or individual risk.
- No data for Kentucky and Pennsylvania. Connecticut uses planning regions and Alaska uses boroughs, so a few areas show blank on the map.
