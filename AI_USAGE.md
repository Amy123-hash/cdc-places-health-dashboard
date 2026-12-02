# Document AI usage here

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