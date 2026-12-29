"""From the trial's records to the accuracy table and the speed table of
"Randomized Controlled Trials for Copilot for Security" (Edelman, Bono, Peng, Rodriguez and Ho, March 2024).

Written from the paper. Never run on the authors' records, which are not public.
Every open choice is a switch in settings.json; out/choices.tsv gives its place in the paper.
"""
import os, sys, json, csv
import numpy as np
import pandas as pd
from scipy import stats

MC_TASKS = ["script_analysis", "incident_report", "incident_response"]
ALL_TASKS = MC_TASKS + ["incident_summarization"]
FILES = ["subjects", "answers", "key", "essays", "durations"]


def stop(msg):
    sys.exit("STOP: " + msg)


def load(inputs, columns_file):
    cmap = pd.read_csv(columns_file, sep="\t", dtype=str)
    out = {}
    for f in FILES:
        path = os.path.join(inputs, f + ".csv")
        if not os.path.exists(path):
            stop(f"input file {f}.csv is missing in {inputs}")
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        m = cmap[cmap.file == f]
        missing = [c for c in m.their_name if c not in df.columns]
        if missing:
            stop(f"{f}.csv lacks the columns {missing} (see code/columns.tsv)")
        df = df[list(m.their_name)].rename(columns=dict(zip(m.their_name, m.our_name)))
        out[f] = df
    s = out["subjects"]
    if s.subject_id.duplicated().any():
        stop("subjects.csv has a subject twice")
    bad = set(s.arm) - {"copilot", "control"}
    if bad:
        stop(f"arm must be copilot or control, found {bad}")
    k = out["key"]
    for c in ["n_choices", "points"]:
        k[c] = pd.to_numeric(k[c])
    if k.duplicated(["task", "question_id"]).any():
        stop("key.csv has a question twice within a task")
    for c in ["content", "quality"]:
        out["essays"][c] = pd.to_numeric(out["essays"][c].replace("", np.nan))
    out["durations"]["minutes"] = pd.to_numeric(out["durations"]["minutes"].replace("", np.nan))
    return out


def score_sections(d, st):
    """One row per subject and task: points earned, points possible, chance points, attempted, the 5-point section."""
    subj, key, ans = d["subjects"], d["key"], d["answers"]
    grid = subj[["subject_id"]].merge(key, how="cross")  # every subject meets every question
    grid = grid.merge(ans, on=["subject_id", "task", "question_id"], how="left")  # task and question together
    grid["answer"] = grid["answer"].fillna("")
    grid["blank"] = grid["answer"].str.strip() == ""
    grid["earned"] = np.where(~grid.blank & (grid.answer.str.strip() == grid.correct.str.strip()), grid.points, 0.0)
    grid["chance"] = grid.points / grid.n_choices
    g = grid.groupby(["subject_id", "task"]).agg(earned=("earned", "sum"), possible=("points", "sum"),
                                                  chance=("chance", "sum"), n_blank=("blank", "sum"),
                                                  n_q=("blank", "size")).reset_index()
    g["attempted"] = g.n_blank < g.n_q
    if st["section_scale"] == "five":
        g["section"] = 5.0 * g.earned / g.possible
    elif st["section_scale"] == "raw":
        g["section"] = g.earned.astype(float)
    else:
        stop("section_scale must be five or raw")
    if st["blank_answer"] == "drop_subject_task":
        g.loc[g.n_blank > 0, "section"] = np.nan
    elif st["blank_answer"] != "wrong":
        stop("blank_answer must be wrong or drop_subject_task")
    return g


def subject_table(d, st):
    """One row per subject: arm, sample, the three sections, the 15-point overall, flags of exclusion."""
    g = score_sections(d, st)
    wide = g.pivot(index="subject_id", columns="task", values="section")[MC_TASKS]
    att = g.pivot(index="subject_id", columns="task", values="attempted")[MC_TASKS].add_prefix("att_")
    tot = g.groupby("subject_id")[["earned", "chance"]].sum()
    below_any = (g.earned < g.chance).groupby(g.subject_id).any()
    t = d["subjects"].set_index("subject_id").join(wide).join(att).join(tot)
    t["below_any"] = below_any
    t["overall"] = t[MC_TASKS].sum(axis=1, skipna=False)
    rule = st["guess_rule"]
    if rule == "overall":
        t["below_chance"] = t.earned < t.chance
    elif rule == "any_task":
        t["below_chance"] = t.below_any
    elif rule == "none":
        t["below_chance"] = False
    else:
        stop("guess_rule must be overall, any_task or none")
    gf = t.good_faith.str.strip()
    t["no_good_faith"] = (gf == "0") if st["good_faith"] == "drop_zero" else False
    t["kept"] = ~t.below_chance & ~t.no_good_faith
    e = d["essays"].set_index("subject_id")
    t = t.join(e[["content", "quality"]])
    return t.reset_index()


def pvalue(a, b, st):
    test = st["pvalue_test"]
    if test == "welch":
        return stats.ttest_ind(a, b, equal_var=False).pvalue
    if test == "student":
        return stats.ttest_ind(a, b, equal_var=True).pvalue
    if test == "ols_hc1":
        y = np.r_[a, b]; x = np.r_[np.ones(len(a)), np.zeros(len(b))]
        X = np.c_[np.ones_like(x), x]; n, k = X.shape
        beta = np.linalg.lstsq(X, y, rcond=None)[0]; u = y - X @ beta
        XtXi = np.linalg.inv(X.T @ X)
        V = XtXi @ (X.T * u**2) @ X @ XtXi * n / (n - k)
        z = beta[1] / np.sqrt(V[1, 1])
        return 2 * stats.norm.sf(abs(z))
    if test == "permutation":
        rng = np.random.default_rng(st["seed"]); y = np.r_[a, b]; obs = abs(a.mean() - b.mean()); hit = 0
        for _ in range(st["permutation_draws"]):
            p = rng.permutation(y)
            hit += abs(p[:len(a)].mean() - p[len(a):].mean()) >= obs
        return (hit + 1) / (st["permutation_draws"] + 1)
    stop("pvalue_test must be welch, student, ols_hc1 or permutation")


def percent(mean_copilot, mean_control):
    return 100.0 * (mean_copilot / mean_control - 1.0)


def compare(rows, var, st):
    r = rows.dropna(subset=[var])
    a = r.loc[r.arm == "copilot", var].to_numpy(float)
    b = r.loc[r.arm == "control", var].to_numpy(float)
    if len(a) < 2 or len(b) < 2:
        print(f"NOTE: {var}: fewer than two subjects in an arm ({len(a)} Copilot, {len(b)} Control); row left blank",
              file=sys.stderr)
        return dict(n_copilot=len(a), n_control=len(b), pooled=np.nan, mean_copilot=np.nan, mean_control=np.nan,
                    percent=np.nan, p=np.nan)
    return dict(n_copilot=len(a), n_control=len(b), pooled=r[var].mean(), mean_copilot=a.mean(),
                mean_control=b.mean(), percent=percent(a.mean(), b.mean()), p=pvalue(a, b, st))


def accuracy_table(t, st):
    out = []
    for sample, s in t[t.kept].groupby("sample"):
        out.append(dict(sample=sample, row="overall", **compare(s, "overall", st)))
        for task in MC_TASKS:
            rows = s[s["att_" + task].astype(bool)] if st["task_cell_sample"] == "attempted" else s
            out.append(dict(sample=sample, row=task, **compare(rows, task, st)))
        for v in ["content", "quality"]:
            out.append(dict(sample=sample, row="essay_" + v, **compare(s, v, st)))
    return pd.DataFrame(out)


def savings(cop, con, xcols):
    """Three steps of the paper: OLS of minutes on accuracy for Control; predict at Copilot accuracy; percent saved."""
    X = np.c_[np.ones(len(con)), con[xcols].to_numpy(float)]
    beta = np.linalg.lstsq(X, con.minutes.to_numpy(float), rcond=None)[0]
    pred = np.c_[np.ones(len(cop)), cop[xcols].to_numpy(float)] @ beta
    return 100.0 * (1.0 - cop.minutes.mean() / pred.mean())


def speed_table(t, d, st):
    dur = d["durations"].pivot(index="subject_id", columns="task", values="minutes")
    dur = dur.reindex(columns=ALL_TASKS)
    dur["overall"] = dur[ALL_TASKS].sum(axis=1, skipna=False)
    rng = np.random.default_rng(st["seed"])
    out = []
    kept = t[t.kept].set_index("subject_id")
    for sample, s in kept.groupby("sample"):
        for row in ["overall"] + ALL_TASKS:
            if row == "overall":
                xcols = ["overall"] if st["speed_overall_regressors"] == "accuracy" else ["overall", "content", "quality"]
            elif row == "incident_summarization":
                xcols = ["content"]
            else:
                xcols = [row]
            r = s[xcols + ["arm"]].join(dur[[row]].rename(columns={row: "minutes"})).dropna()
            cop, con = r[r.arm == "copilot"], r[r.arm == "control"]
            if len(cop) < 2 or len(con) < len(xcols) + 2:
                print(f"NOTE: speed {sample} {row}: too few subjects ({len(cop)} Copilot, {len(con)} Control); row left blank",
                      file=sys.stderr)
                out.append(dict(sample=sample, row=row, n_copilot=len(cop), n_control=len(con), savings_percent=np.nan,
                                p=np.nan))
                continue
            est = savings(cop, con, xcols)
            draws = np.empty(st["bootstrap_draws"])
            for i in range(st["bootstrap_draws"]):
                cb = cop.iloc[rng.integers(0, len(cop), len(cop))]
                kb = con.iloc[rng.integers(0, len(con), len(con))]
                draws[i] = savings(cb, kb, xcols)
            lo, hi = (draws <= 0).mean(), (draws >= 0).mean()
            p = min(1.0, 2 * min(lo, hi)) if st["bootstrap_p"] == "two_sided" else lo
            out.append(dict(sample=sample, row=row, n_copilot=len(cop), n_control=len(con), savings_percent=est, p=p))
    return pd.DataFrame(out)


def counts(t):
    out = []
    for sample, s in t.groupby("sample"):
        out.append(dict(sample=sample, enrolled=len(s), dropped_no_good_faith=int(s.no_good_faith.sum()),
                        dropped_below_chance=int((s.below_chance & ~s.no_good_faith).sum()), retained=int(s.kept.sum()),
                        retained_copilot=int((s.kept & (s.arm == "copilot")).sum()),
                        retained_control=int((s.kept & (s.arm == "control")).sum())))
    return pd.DataFrame(out)
