# Improvement of "Randomized Controlled Trials for Copilot for Security" (Edelman, Bono, Peng, Rodriguez and Ho)

Working paper of March 2024 (SSRN 4648700), read with the Microsoft whitepaper of January 2024. Both print the same accuracy tables.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the paper
by the census project, for the main result of the paper (the novices' Overall accuracy, Copilot against Control, on a 15-point score, with the
percent difference and its p-value), the same for the security professionals, the task rows, the essay scores, and the speed result that holds
accuracy constant. **It holds code and no result.** The trial's records are not public, so the code has been run only on made-up files, and no
result was compared with the paper. **It has never run on the authors' data.**
Everything is in `improved/`. It holds none of the authors' materials and no data.

## Where to get the original materials

- **The paper**: https://ssrn.com/abstract=4648700 (SSRN Working Paper 4648700, March 2024). The study's page, with its versions:
  https://www.benedelman.org/randomized-controlled-trial-for-microsoft-security-copilot/. No code and no data of the authors were found for it.
  Section 2 of the report lists the places searched.
- **The trial's records** (each subject's arm and sample, the multiple-choice answers, the answer key, the essay grades and the task durations):
  held by the authors (Microsoft). No way to request them is printed. The code needs five files, laid out as in `improved/code/columns.tsv`
  (the column names are ours; the map points the code at other names).

## Running

Python 3 with numpy, pandas and scipy. From `improved/`:

    python3 test/run_tests.py        # made-up files of three seeds, the second calculation and ten planted errors; under a minute

The command for a holder of the data is in `improved/README.md`.
