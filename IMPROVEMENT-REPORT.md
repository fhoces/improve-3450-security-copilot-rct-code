# Improvement report: Randomized Controlled Trials for Copilot for Security

| | |
|---|---|
| Study | Randomized Controlled Trial(s) for Microsoft (Security) Copilot / Copilot for Security |
| Authors | Ben Edelman, James Bono, Sida Peng, Roberto Rodriguez and Sandra Ho, 2023 to 2024 |
| Version used | Working paper of March 2024 (SSRN 4648700, https://ssrn.com/abstract=4648700), read with the whitepaper of January 2024; both print the same accuracy tables. The study's page: https://www.benedelman.org/randomized-controlled-trial-for-microsoft-security-copilot/ |
| Census score before | 3 of 7: method described in detail; no code or data published |
| Census score after | 4 of 7: code for the chain from the trial's records to the accuracy tables and the speed tables, written from the paper; mark "our code, never run on the authors' data" |
| Date | 28 December 2026 |
| Done by | Claude Opus 5.5, under the census project's improvement protocol |
| Cost | 4.71 dollars at API list prices: 2.34 for the searches, the code and its checks and 2.37 for the second check and this repository |

## 1. Summary
The authors published no code and no data: the trial's records (answers of each subject, the answer key, timings, essay grades) are private.
This repository adds Python code, written from the paper, that goes from records shaped as the paper describes them to the main number, the Overall row of the accuracy table, and to the speed result that holds accuracy constant.
It has run only on made-up files, so it reproduces no published number; with the authors' records it would test the main result directly.

## 2. What the authors published
A working paper (March 2024) and an earlier whitepaper (January 2024), with tables of means, p-values and time savings. No statement on data or code.
Searched on 28 December 2026: GitHub repositories (three queries, none); DataCite by title, authors and DOI, which covers Harvard Dataverse, openICPSR, Zenodo, figshare, Dryad and Mendeley Data (none); the first author's page of the study, last updated 1 August 2024 (links to the paper, a Microsoft summary page and a Microsoft report only); arXiv by title (another paper only); Crossref by title (only the working paper's record). The OSF search refused the script. The census had found the same on 22 and 23 December 2026, including in the project lead's browser.

## 3. What was improved
`code/chain.py` holds the chain. It scores each subject's multiple-choice answers against the key (matched on task and question together), rescales each of the three multiple-choice tasks to 5 points, adds them into the 15-point overall score, drops subjects below the score of random guessing and those flagged without good faith (the paper's footnote 1), and compares the Copilot and Control arms: the two means, the pooled mean, the percent difference and a p-value. It does the same for each task row and for the two essay scores.
The speed step follows the three steps the paper states (p. 3): a linear regression of minutes on accuracy among Control subjects, the minutes a Control subject would need at the Copilot subjects' accuracy, and the percent saved, with a bootstrap p-value.
`code/settings.json` holds every choice the paper leaves open; `out/choices.tsv` gives each with its place in the paper. `code/columns.tsv` maps the column names of the records to ours, so the code can be pointed at the authors' files without editing it.
`test/make_fake.py` makes records of the trial's shape: 149 novices and 147 professionals, the Copilot share implied by the printed pooled column (about 81 and 72), the professionals' analyst levels (9, 28, 58 and 52 subjects), blanks frequent among novice Control subjects, subjects below chance and without good faith.

## 4. How it was checked
`test/run_tests.py` (231 checks, all passed, in `out/checks.txt`):
- On three sets of made-up records, a second calculation written in plain loops, without the code's merges, gives the same means, pooled means, percents, p-values, counts and time savings, to less than 0.000005. Two sets have five one-point questions of four choices in each task; the third has an uneven key (4, 6 and 4 questions; 4, 3 and 2 choices; 1, 1 and 2 points).
- Ten planted errors each make checks fail: the guessing rule reversed, left out or read as "lower or equal" (wrong filters), answers matched to the key on the question number alone (a wrong merge key), the overall score as the mean of the sections, with blank answers dropped, or from raw points not rescaled to 5, and the pooled column as the mean of the two arm means (wrong aggregations), the percent with the arms swapped, and the speed regression fitted on both arms.
- The made-up files have the printed group sizes. A missing input stops the run with a message. Every alternative of every switch runs.
- The percent step, on the means the paper prints, gives the printed percents: 9.67 / 7.15 gives 35.24 (printed 35) and 9.74 / 9.07 gives 7.39 (printed 7).
- The whole chain was run again from a clean copy; every output file was the same.
A second check by a new agent wrote its own version of the step that makes the main number before reading this code. It agreed on every Overall and task row of the made-up records. It found that no check compared the pooled column, and that the even key of the first two sets of made-up records hid two kinds of error (a section left in raw points, a guessing rule read as "lower or equal"). The third set, the pooled comparison and the last three planted errors were added then. The chain itself did not change.

## 5. What it does not do
It computes no number of the study: made-up records give made-up numbers. It does not grade the essays: the paper's grader is a language model whose model and prompt are not printed, so the essay scores are taken as an input. It does not cover the sentiment questions or the self-reported time saved.
The printed task rows do not add up to the Overall row (novices, Copilot 3.84 + 3.59 + 3.87 = 11.30 against 9.67). The code's default reading (task rows over the subjects who attempted the task, the overall row counting an unattempted task as 0) is one way this can happen; the paper does not say which subjects enter each row.
For the professionals, the percent of the printed means (7.39) rounds to the printed 7 but lies 5.6 percent from it, so on real records the professionals' match would rest on the two means.

## 6. Choices the paper does not state
Each has a switch in `code/settings.json`; details in `out/choices.tsv`.
- Section scale: each task's points rescaled to 5. Blank answers: wrong.
- Guessing rule: total points over the three tasks against the expected points of random guessing, strict "lower than". Whether the printed 149 and 147 count subjects before or after it is not stated; `out/counts.tsv` gives both.
- Good faith: a flag in the records if they hold one; how the authors judged it is not stated.
- Task rows: subjects who attempted the task.
- P-value: Welch t-test, two-sided (the test is not named); OLS with robust errors, equal-variance t and permutation are alternatives.
- Speed: overall minutes as the sum of the four tasks, overall accuracy as the 15-point score, prediction at each Copilot subject's accuracy, 2,000 bootstrap draws within arms, two-sided p.

## 7. How to get the data
The trial's records are held by the authors (Microsoft). They are not public, and no way to request them is printed. This repository holds no data. Made-up records of the same shape come from `test/make_fake.py`.

## 8. How to run it
Python 3.11 with numpy 1.26, pandas 2.2 and scipy 1.13. From the folder `improved/`:
- `python3 test/make_fake.py fake 1` makes made-up records in `fake/` (a third argument `uneven` gives the uneven key).
- `python3 code/run_all.py fake` runs the chain and writes `out/main.txt`, `out/counts.tsv`, `out/accuracy.tsv` and `out/speed.tsv`.
- `python3 test/run_tests.py` runs every check, with the planted errors, and writes `out/checks.txt`.
With the authors' records, point `code/run_all.py` at their folder after filling `code/columns.tsv`.

## 9. Files
- `improved/code/`: the chain (`chain.py`), the command that runs it (`run_all.py`), its settings and the column map.
- `improved/test/`: the made-up records' generator, the tests with planted errors, and the printed targets (read only by the tests).
- `improved/out/`: the outputs on made-up records of seed 1, the checks and the choices.
- `improved/inputs/`: what the chain needs and why no input file is here.
