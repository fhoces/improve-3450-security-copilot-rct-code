"""One command for the whole chain.

    python3 code/run_all.py <inputs folder> [<output folder>]

The inputs folder holds subjects.csv, answers.csv, key.csv, essays.csv and durations.csv (layout in code/columns.tsv).
The output folder defaults to out/ beside code/. Settings: code/settings.json.
"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chain


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    inputs = argv[1]
    out = argv[2] if len(argv) > 2 else os.path.join(os.path.dirname(HERE), "out")
    if not os.path.isdir(inputs):
        chain.stop(f"no inputs folder {inputs}")
    os.makedirs(out, exist_ok=True)
    st = json.load(open(os.path.join(HERE, "settings.json")))
    d = chain.load(inputs, os.path.join(HERE, "columns.tsv"))
    t = chain.subject_table(d, st)
    c = chain.counts(t)
    acc = chain.accuracy_table(t, st)
    spd = chain.speed_table(t, d, st)
    c.to_csv(os.path.join(out, "counts.tsv"), sep="\t", index=False)
    acc.to_csv(os.path.join(out, "accuracy.tsv"), sep="\t", index=False, float_format="%.6f")
    spd.to_csv(os.path.join(out, "speed.tsv"), sep="\t", index=False, float_format="%.6f")
    lines = ["Main number of the chain: Overall accuracy (15 points), Copilot against Control, by sample.",
             "Computed from the inputs given. On made-up files these numbers are not the study's."]
    for _, r in acc[acc.row == "overall"].iterrows():
        lines.append(f"{r['sample']}: Copilot {r.mean_copilot:.2f} (n {r.n_copilot}), Control {r.mean_control:.2f} "
                     f"(n {r.n_control}), pooled {r.pooled:.2f}, {r.percent:.0f} percent more accurate, p {r.p:.2f}")
    for _, r in spd[spd.row == "overall"].iterrows():
        lines.append(f"{r['sample']}: holding accuracy constant, {r.savings_percent:.1f} percent faster overall, "
                     f"bootstrap p {r.p:.2f}")
    open(os.path.join(out, "main.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv)
