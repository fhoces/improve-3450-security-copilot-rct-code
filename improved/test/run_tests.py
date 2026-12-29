"""Tests of the chain on made-up files, and planted errors that must fail.

    python3 test/run_tests.py [<scratch folder>]

1. Makes made-up records (test/make_fake.py) with three seeds: 1 and 2 with five one-point questions of four choices
   in each task, 3 with an uneven key (added at the second check: there a section differs from its raw points and a
   total can equal the points of guessing, so a raw-points section or a "lower or equal" guessing rule fails).
2. Runs code/run_all.py on them, and an independent calculation written here in plain loops (no pandas merge),
   from the same files and the same settings. Every number must agree to less than 0.000005.
3. Checks sizes, the stop on a missing file, the percent step on the means the paper prints.
4. Plants five errors in a copy of code/chain.py; each must make at least one check fail.
Writes out/checks.txt.
"""
import os, sys, csv, json, math, shutil, subprocess, tempfile, importlib.util
import warnings
import numpy as np
from scipy import stats
warnings.filterwarnings("ignore", category=RuntimeWarning)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CODE = os.path.join(ROOT, "code")
sys.path.insert(0, HERE)
import make_fake

TASKS = ["script_analysis", "incident_report", "incident_response"]
ALL = TASKS + ["incident_summarization"]
TOL = 0.000005


def rd(folder, name):
    return list(csv.DictReader(open(os.path.join(folder, name))))


def independent(folder, st):
    """Our second, plain version of the steps that make the main number, and of the speed step."""
    assert st["section_scale"] == "five" and st["blank_answer"] == "wrong" and st["guess_rule"] == "overall"
    assert st["pvalue_test"] == "welch" and st["task_cell_sample"] == "attempted"
    key = {}
    for r in rd(folder, "key.csv"):
        key[(r["task"], r["question_id"])] = (r["correct"].strip(), float(r["points"]), float(r["n_choices"]))
    ans = {}
    for r in rd(folder, "answers.csv"):
        ans[(r["subject_id"], r["task"], r["question_id"])] = r["answer"].strip()
    subj = rd(folder, "subjects.csv")
    ess = {r["subject_id"]: r for r in rd(folder, "essays.csv")}
    dur = {}
    for r in rd(folder, "durations.csv"):
        dur[(r["subject_id"], r["task"])] = float(r["minutes"]) if r["minutes"].strip() else None
    people = []
    for s in subj:
        sid = s["subject_id"]; earned_all = chance_all = 0.0; sec = {}; att = {}
        for t in TASKS:
            e = poss = 0.0; any_ans = False
            for (kt, q), (c, pts, nch) in key.items():
                if kt != t:
                    continue
                a = ans.get((sid, t, q), "")
                poss += pts; chance_all += pts / nch
                if a != "":
                    any_ans = True
                    if a == c:
                        e += pts
            earned_all += e; sec[t] = 5 * e / poss; att[t] = any_ans
        if s["good_faith"].strip() == "0" or earned_all < chance_all:
            continue
        c_ = ess[sid]["content"].strip(); q_ = ess[sid]["quality"].strip()
        people.append(dict(sample=s["sample"], arm=s["arm"], overall=sum(sec[t] for t in TASKS), sec=sec, att=att,
                           content=float(c_) if c_ else None, quality=float(q_) if q_ else None,
                           minutes={t: dur.get((sid, t)) for t in ALL}))
    res = {}
    for sample in sorted({p["sample"] for p in people}):
        P = [p for p in people if p["sample"] == sample]

        def welch(vals_c, vals_k):
            a, b = np.array(vals_c), np.array(vals_k)
            va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
            tt = (a.mean() - b.mean()) / math.sqrt(va + vb)
            df = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
            pooled = np.r_[a, b].mean()  # the printed "Overall" column: all retained subjects of both arms
            return a.mean(), b.mean(), 100 * (a.mean() / b.mean() - 1), 2 * stats.t.sf(abs(tt), df), len(a), len(b), pooled

        res[(sample, "overall")] = welch([p["overall"] for p in P if p["arm"] == "copilot"],
                                         [p["overall"] for p in P if p["arm"] == "control"])
        for t in TASKS:
            res[(sample, t)] = welch([p["sec"][t] for p in P if p["arm"] == "copilot" and p["att"][t]],
                                     [p["sec"][t] for p in P if p["arm"] == "control" and p["att"][t]])
        for t in ["overall"] + ALL:
            xs = {"copilot": [], "control": []}; ys = {"copilot": [], "control": []}
            for p in P:
                if t == "overall":
                    m = [p["minutes"][k] for k in ALL]; m = None if None in m else sum(m); x = p["overall"]
                elif t == "incident_summarization":
                    m = p["minutes"][t]; x = p["content"]
                else:
                    m = p["minutes"][t]; x = p["sec"][t]
                if m is None or x is None:
                    continue
                xs[p["arm"]].append(x); ys[p["arm"]].append(m)
            slope, icpt = np.polyfit(xs["control"], ys["control"], 1)
            pred = icpt + slope * np.mean(xs["copilot"])
            res[(sample, "speed_" + t)] = 100 * (1 - np.mean(ys["copilot"]) / pred)
    return res


def run_chain(chain_mod, folder, st):
    d = chain_mod.load(folder, os.path.join(CODE, "columns.tsv"))
    t = chain_mod.subject_table(d, st)
    st2 = dict(st, bootstrap_draws=50)  # the point estimate does not depend on the draws
    return chain_mod.accuracy_table(t, st), chain_mod.speed_table(t, d, st2), chain_mod.counts(t)


def compare(acc, spd, ind):
    checks = []
    for (sample, row), v in ind.items():
        if row.startswith("speed_"):
            r = spd[(spd["sample"] == sample) & (spd.row == row[6:])].iloc[0]
            checks.append((f"{sample} {row} savings", r.savings_percent, v))
            continue
        r = acc[(acc["sample"] == sample) & (acc.row == row)].iloc[0]
        for name, ours, theirs in [("mean Copilot", r.mean_copilot, v[0]), ("mean Control", r.mean_control, v[1]),
                                   ("percent", r.percent, v[2]), ("p-value", r.p, v[3]),
                                   ("n Copilot", r.n_copilot, v[4]), ("n Control", r.n_control, v[5]),
                                   ("pooled", r.pooled, v[6])]:
            checks.append((f"{sample} {row} {name}", float(ours), float(theirs)))
    return [(n, a, b, abs(a - b) < TOL) for n, a, b in checks]


def load_chain(source, name):
    path = os.path.join(tempfile.mkdtemp(), name + ".py")
    open(path, "w").write(source)
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


PLANTED = [
    ("P1a wrong filter: guessing rule reversed", "t.earned < t.chance", "t.earned > t.chance"),
    ("P1b wrong filter: guessing rule not applied", 't["kept"] = ~t.below_chance & ~t.no_good_faith',
     't["kept"] = ~t.no_good_faith'),
    ("P2 wrong merge key: answers matched on question number alone",
     'grid = grid.merge(ans, on=["subject_id", "task", "question_id"], how="left")',
     'grid = grid.merge(ans.drop(columns="task").drop_duplicates(["subject_id", "question_id"]), '
     'on=["subject_id", "question_id"], how="left")'),
    ("P3a wrong aggregation: overall as the mean of the sections", 't[MC_TASKS].sum(axis=1, skipna=False)',
     't[MC_TASKS].mean(axis=1, skipna=False)'),
    ("P3b wrong aggregation: blank answers dropped instead of counted wrong",
     'grid["chance"] = grid.points / grid.n_choices',
     'grid = grid[~grid.blank].copy(); grid["chance"] = grid.points / grid.n_choices'),
    ("P4 wrong arm: percent as Control over Copilot", "100.0 * (mean_copilot / mean_control - 1.0)",
     "100.0 * (mean_control / mean_copilot - 1.0)"),
    ("P5 speed regression fitted on both arms", "est = savings(cop, con, xcols)", "est = savings(cop, r, xcols)"),
    # added at the second check: errors that the even key of seeds 1 and 2 hid, or that no check compared
    ("P6 wrong aggregation: pooled column as the mean of the two arm means", "pooled=r[var].mean()",
     "pooled=(a.mean() + b.mean()) / 2"),
    ("P7 wrong filter: guessing rule as lower or equal", "t.earned < t.chance", "t.earned <= t.chance"),
    ("P8 wrong aggregation: section as raw points, not rescaled to 5",
     'g["section"] = 5.0 * g.earned / g.possible', 'g["section"] = g.earned.astype(float)'),
]


def main():
    scratch = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
    st = json.load(open(os.path.join(CODE, "settings.json")))
    src = open(os.path.join(CODE, "chain.py")).read()
    good = load_chain(src, "chain_good")
    lines, ok_all = [], True

    def add(name, a, b, ok):
        nonlocal ok_all
        ok_all &= ok
        lines.append(f"{'PASSED' if ok else 'FAILED'}\t{name}\t{a}\t{b}")

    folders = []
    for seed, shape in ((1, "even"), (2, "even"), (3, "uneven")):
        f = os.path.join(scratch, f"fake{seed}"); make_fake.make(f, seed, shape); folders.append(f)
        subj = rd(f, "subjects.csv")
        add(f"seed {seed}: novices in the made-up file (paper: 149)", sum(s["sample"] == "novice" for s in subj), 149,
            sum(s["sample"] == "novice" for s in subj) == 149)
        add(f"seed {seed}: professionals (paper: 147)", sum(s["sample"] == "professional" for s in subj), 147,
            sum(s["sample"] == "professional" for s in subj) == 147)
        lv = [sum(s["analyst_level"] == str(k) for s in subj) for k in (1, 2, 3, 4)]
        add(f"seed {seed}: analyst levels 1 to 4 (paper: 9, 28, 58, 52)", lv, [9, 28, 58, 52], lv == [9, 28, 58, 52])
        acc, spd, cnt = run_chain(good, f, st)
        for n, a, b, ok in compare(acc, spd, independent(f, st)):
            add(f"seed {seed}: {n} (chain, independent)", round(a, 6), round(b, 6), ok)

    # the full command, from the files, matches the module run
    out = os.path.join(scratch, "cmd_out")
    r = subprocess.run([sys.executable, os.path.join(CODE, "run_all.py"), folders[0], out], capture_output=True, text=True)
    add("run_all.py exits cleanly on seed 1", r.returncode, 0, r.returncode == 0)
    # a missing input stops with a clear message
    broken = os.path.join(scratch, "broken"); shutil.copytree(folders[0], broken, dirs_exist_ok=True)
    os.remove(os.path.join(broken, "key.csv"))
    r = subprocess.run([sys.executable, os.path.join(CODE, "run_all.py"), broken, out], capture_output=True, text=True)
    add("missing key.csv stops the run", r.returncode != 0 and "key.csv is missing" in r.stderr, True,
        r.returncode != 0 and "key.csv is missing" in r.stderr)
    # the percent step, on the means the paper prints (test/targets.tsv): the only use of printed numbers
    for t in csv.DictReader(open(os.path.join(HERE, "targets.tsv")), delimiter="\t"):
        if t["row"] != "overall":
            continue
        pc = good.percent(float(t["copilot"]), float(t["control"]))
        tgt = float(t["percent"])
        ok = round(pc) == tgt  # frozen note: the step on printed means must give the printed whole number
        add(f"percent step on printed means rounds to the printed percent, {t['sample']} ({t['copilot']} / {t['control']})",
            round(pc, 2), tgt, ok)
        lines.append(f"NOTE\t4 percent band around the printed percent, {t['sample']}: {round(pc, 2)} against {tgt} "
                     f"({'inside' if abs(pc / tgt - 1) <= 0.04 else 'outside'}; see log/frozen.txt, addition of 28 December)\t\t")

    # every alternative of every switch runs on seed 1 (no number is compared: these are other readings of the paper)
    alts = dict(section_scale="raw", blank_answer="drop_subject_task", guess_rule="any_task", good_faith="keep",
                task_cell_sample="all", pvalue_test=["student", "ols_hc1", "permutation"],
                speed_overall_regressors="accuracy_content_quality", bootstrap_p="one_sided")
    for k, vals in alts.items():
        for v in (vals if isinstance(vals, list) else [vals]):
            try:
                a2, s2, c2 = run_chain(good, folders[0], dict(st, **{k: v}, permutation_draws=500))
                okk = len(a2) > 0 and len(s2) > 0  # runs to the end; an arm left empty gives a blank row, reported
                if not np.isfinite(a2[a2.row == "overall"].percent).all():
                    lines.append(f"NOTE\t{k} = {v}: an overall row is blank (an arm has fewer than two subjects left)\t\t")
            except Exception as e:
                okk = False
            add(f"alternative switch {k} = {v} runs on seed 1", okk, True, okk)

    # planted errors: each must make at least one check fail
    for name, old, new in PLANTED:
        if src.count(old) != 1:
            add(f"{name}: the line to change is in chain.py once", src.count(old), 1, False); continue
        bad = load_chain(src.replace(old, new), "chain_bad")
        fails = 0
        try:
            for f in folders:
                acc, spd, cnt = run_chain(bad, f, st)
                fails += sum(not ok for *_, ok in compare(acc, spd, independent(f, st)))
                fails += 0 if round(bad.percent(9.67, 7.15)) == 35 else 1
        except Exception as e:
            fails += 1
        add(f"{name}: caught (failed checks)", fails, ">0", fails > 0)

    lines.insert(0, "result\tcheck\tours\texpected")
    text = "\n".join(lines) + f"\n\nALL PASSED: {ok_all} ({sum(l.startswith('PASSED') for l in lines)} passed, "\
        f"{sum(l.startswith('FAILED') for l in lines)} failed)\n"
    os.makedirs(os.path.join(ROOT, "out"), exist_ok=True)
    open(os.path.join(ROOT, "out", "checks.txt"), "w").write(text)
    print(text[-400:])
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
