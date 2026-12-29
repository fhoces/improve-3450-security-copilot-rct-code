"""Made-up records shaped as the paper describes the trial. Never the study's data; never compared with its numbers.

    python3 test/make_fake.py <output folder> [seed] [even|uneven]

Sizes from the paper: 149 novices and 147 professionals; the Copilot share implied by the printed pooled column
(about 81 of 149 and 72 of 147); professionals' analyst levels 1 to 4 with 9, 28, 58 and 52 subjects.
Not stated in the paper, so set here: five questions of four choices in each of the three multiple-choice tasks,
one point each, and question numbers that repeat across tasks (key shape "even", seeds 1 and 2 of the tests).
Key shape "uneven" (seed 3 of the tests, added at the second check): tasks of 4, 6 and 4 questions with 4, 3 and 2
choices and 1, 1 and 2 points, so that a section is not its raw points and a total can equal the points of guessing.
Blanks: frequent among novice Control subjects, some of whom leave a whole task empty. A few subjects answer at
random or give up (below chance), a few are flagged without good faith, most have a blank flag.
"""
import os, sys, csv
import numpy as np

TASKS = ["script_analysis", "incident_report", "incident_response"]
N_Q, CHOICES = 5, "ABCD"
SHAPES = {"even": {t: (N_Q, 4, 1) for t in TASKS},  # questions, choices, points
          "uneven": {"script_analysis": (4, 4, 1), "incident_report": (6, 3, 1), "incident_response": (4, 2, 2)}}


def make(folder, seed=1, shape="even"):
    rng = np.random.default_rng(seed)
    os.makedirs(folder, exist_ok=True)
    sh = SHAPES[shape]
    key = [(t, f"q{q}", CHOICES[rng.integers(sh[t][1])]) for t in TASKS for q in range(1, sh[t][0] + 1)]
    total_pts = sum(n * pts for n, _, pts in sh.values())
    subjects, answers, essays, durations = [], [], [], []
    levels = [1] * 9 + [2] * 28 + [3] * 58 + [4] * 52
    rng.shuffle(levels)
    plan = [("novice", 149, 81), ("professional", 147, 72)]
    sid = 1000
    for sample, n, n_cop in plan:
        arms = np.array(["copilot"] * n_cop + ["control"] * (n - n_cop)); rng.shuffle(arms)
        for i, arm in enumerate(arms):
            sid += 1
            s = f"S{sid}"
            level = levels[i] if sample == "professional" else ""
            base = {"novice": 0.45, "professional": 0.62}[sample] + (0.18 if arm == "copilot" else 0.0)
            if sample == "professional" and level:
                base += 0.03 * (level - 2.5)
            p_blank = 0.25 if (sample == "novice" and arm == "control") else 0.06
            kind = rng.choice(["normal", "guesser", "quitter"], p=[0.92, 0.04, 0.04])
            gf = rng.choice(["", "1", "0"], p=[0.80, 0.17, 0.03])
            subjects.append([s, sample, arm, level, gf])
            acc_pts = 0
            for t in TASKS:
                gives_up = rng.random() < (0.10 if p_blank > 0.1 else 0.02)
                for (kt, q, correct) in key:
                    if kt != t:
                        continue
                    if kind == "quitter" or gives_up or rng.random() < p_blank:
                        a = ""
                    elif kind == "guesser":
                        a = CHOICES[rng.integers(sh[t][1])] if rng.random() < 0.5 else ""
                    else:
                        a = correct if rng.random() < base else CHOICES[rng.integers(sh[t][1])]
                    acc_pts += (a == correct) * sh[t][2]
                    if a != "" or rng.random() < 0.5:  # some blanks are written as empty rows, others are absent
                        answers.append([s, t, q, a])
            content = int(np.clip(rng.normal(4.5 + 4.0 * (arm == "copilot") + 1.0 * (sample == "novice"), 2.5), 0, 15))
            quality = int(np.clip(round(rng.normal(2.8 + 0.4 * (arm == "copilot"), 0.8)), 1, 5))
            essays.append([s, content if rng.random() > 0.02 else "", quality])
            # minutes: Control subjects who score more take longer; Copilot saves time at a given score
            for t, m0 in zip(TASKS + ["incident_summarization"], [14.0, 16.0, 6.0, 18.0]):
                m = m0 * (0.6 + 0.9 * acc_pts / total_pts) * (0.78 if arm == "copilot" else 1.0) * np.exp(rng.normal(0, 0.25))
                if arm == "copilot":
                    m += 0.35  # Copilot takes some seconds to open
                durations.append([s, t, "" if rng.random() < 0.01 else round(m, 2)])
    w = lambda name, head, rows: csv.writer(open(os.path.join(folder, name), "w", newline="")).writerows([head] + rows)
    w("subjects.csv", ["subject_id", "sample", "arm", "analyst_level", "good_faith"], subjects)
    w("answers.csv", ["subject_id", "task", "question_id", "answer"], answers)
    w("key.csv", ["task", "question_id", "correct", "n_choices", "points"], [[t, q, c, sh[t][1], sh[t][2]] for t, q, c in key])
    w("essays.csv", ["subject_id", "content", "quality"], essays)
    w("durations.csv", ["subject_id", "task", "minutes"], durations)


if __name__ == "__main__":
    make(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1, sys.argv[3] if len(sys.argv) > 3 else "even")
