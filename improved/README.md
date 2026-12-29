# Code for the accuracy and speed tables, written from the paper

The study is "Randomized Controlled Trials for Copilot for Security" (Edelman, Bono, Peng, Rodriguez and Ho, working paper of March 2024).
The code goes from the trial's records to the accuracy table (Overall row and the three task rows, for novices and for professionals), the
essay scores and the speed table that holds accuracy constant. **It has never been run on the authors' data. It has no result.**
What was done and checked: [the report](../IMPROVEMENT-REPORT.md).

## The chain
1. `code/chain.py`: scores each answer against the key (matched on task and question together), rescales each task to 5 points, adds the
   three tasks into the 15-point score, drops subjects flagged without good faith and those below the points of random guessing, then
   compares the arms (means, pooled mean, percent, p-value). The speed step regresses minutes on accuracy among Control subjects, predicts the
   minutes at the Copilot subjects' accuracy and reports the percent saved with a bootstrap p-value.
2. `code/run_all.py`: runs the chain and writes `main.txt`, `counts.tsv`, `accuracy.tsv` and `speed.tsv`.

`code/settings.json` holds every choice the paper leaves open; `out/choices.tsv` gives each its place in the paper.

## How to run it on the trial's records

    python3 code/run_all.py <folder with subjects.csv, answers.csv, key.csv, essays.csv, durations.csv> [<output folder>]

Fill `code/columns.tsv` with the column names of the records first. `out/counts.tsv` gives the counts before and after the exclusions.

## The tests, on made-up files

    python3 test/run_tests.py
    python3 test/make_fake.py <folder> [seed] [even|uneven]     # writes one set of made-up records

The made-up subjects and their answers are invented and say nothing about the study.
