"""Unblinding, 2026-11-06: results plan figures from the committed final_* files, through the
repo's own functions. Writes the report body (no summary yet) to the path in argv[1]."""
import os, sys, warnings
warnings.filterwarnings("ignore")
ROOT = os.getcwd()
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]
import numpy as np, pandas as pd
from sklearn.metrics import balanced_accuracy_score as bas, f1_score
import evaluation as E
from bp import covariates as cv, fusion as fu, vitals as vt

P = os.path.join(ROOT, "reports", "predictions")
SEEDS = (13, 29, 47)
RUNS = E.RUNS
BASES = (vt.BASELINE_PRIMARY, vt.BASELINE_B23)
CONDS = ("own_three", "own_rated_binary", "own_binary")
RUN_NAME = {"primary": "Primary", "sensitivity": "Exercise sensitivity", "integrity_check": "`integrity_check`"}
BASE_NAME = {vt.BASELINE_PRIMARY: "B1–B2", vt.BASELINE_B23: "B2–B3"}
rd = lambda name: pd.read_csv(os.path.join(P, name))
chance = lambda c: 1 / len(E.CONDITIONS[c][3])


def excl(lo, hi, ref):
    return "yes, above" if lo > ref else "yes, below" if hi < ref else "no"


def md(rows, cols):
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    out += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    return "\n".join(out)


def pm(v):
    return f"{np.mean(v):.3f} ± {np.std(v):.3f}"


def task_row(c, model, base, tables):
    """tables: per seed (or one) task tables."""
    tot = [E.task_level_scores(t)[1] for t in tables]
    t0 = tables[0]
    lo, hi = E.bootstrap_ci(t0["rating"].to_numpy(), t0["pred"].to_numpy(), t0["subject"].to_numpy())
    many = len(tables) > 1
    return {"Model": model, "Baseline": base, "Rated tasks": tot[0]["n_tasks"],
            "Matched": " / ".join(str(x["matched"]) for x in tot),
            "Balanced accuracy": pm([x["balanced_accuracy"] for x in tot]) if many else f"{tot[0]['balanced_accuracy']:.3f}",
            "Macro-F1": pm([x["macro_f1"] for x in tot]) if many else f"{tot[0]['macro_f1']:.3f}",
            "95% CI (balanced accuracy)": f"{lo:.3f}–{hi:.3f}", "Chance": f"{chance(c):.3f}",
            "CI excludes chance": excl(lo, hi, chance(c)), "Exact ties": tot[0]["n_tied"]}


def task_tables(run, c):
    rows = []
    for key, name in (("a", "A (EEG band power)"), ("reve", "REVE probe"), ("eegnet", "EEGNet")):
        t = rd(f"final_task_{key}_{run}_{c}.csv")
        rows.append(task_row(c, name, "–", [t[t["seed"] == s] for s in SEEDS]))
    for base in BASES:
        rows.append(task_row(c, "B alone (heart rate)", BASE_NAME[base], [rd(f"final_task_b_{base}_{run}_{c}.csv")]))
    for base in BASES:
        rows.append(task_row(c, "C (EEG + heart rate)", BASE_NAME[base], [rd(f"final_task_c_{base}_{run}_{c}.csv")]))
    return rows


def win_row(c, model, base, y, preds, g, n_all):
    bal = [bas(y, p) for p in preds]
    mf1 = [f1_score(y, p, average="macro") for p in preds]
    lo, hi = E.bootstrap_ci(y, preds[0], g)
    many = len(preds) > 1
    return {"Model": model, "Baseline": base, "Windows": f"{len(y)}" if len(y) == n_all else f"{len(y)} of {n_all}",
            "Subjects": len(np.unique(g)),
            "Balanced accuracy": pm(bal) if many else f"{bal[0]:.3f} (one fit)",
            "Macro-F1": pm(mf1) if many else f"{mf1[0]:.3f} (one fit)",
            "95% CI (balanced accuracy)": f"{lo:.3f}–{hi:.3f}", "Chance": f"{chance(c):.3f}",
            "CI excludes chance": excl(lo, hi, chance(c))}


def win_tables(run, c):
    rows = []
    n = None
    for key, name in (("a", "A (EEG band power)"), ("reve", "REVE probe"), ("eegnet", "EEGNet")):
        f = rd(f"final_{key}_{run}_{c}.csv")
        n = len(f)
        rows.append(win_row(c, name, "–", f["y_true"].to_numpy(), [f[f"pred_{s}"].to_numpy() for s in SEEDS],
                            f["subject"].to_numpy(), n))
    for base in BASES:
        f = rd(f"final_b_{base}_{run}_{c}.csv")
        s = f[f["b_scored"]]
        rows.append(win_row(c, "B alone (heart rate)", BASE_NAME[base], s["y_true"].to_numpy(), [s["pred_B"].to_numpy()],
                            s["subject"].to_numpy(), n))
    for base in BASES:
        f = rd(f"final_bc_{base}_{run}_{c}.csv")
        rows.append(win_row(c, "C (EEG + heart rate)", BASE_NAME[base], f["y_true"].to_numpy(), [f["pred_C"].to_numpy()],
                            f["subject"].to_numpy(), n))
    return rows


def contribution(run, c, base):
    f = rd(f"final_bc_{base}_{run}_{c}.csv")
    rows = []
    for g, part in f.groupby("subject"):
        y = part["y_true"].to_numpy()
        rows.append({"subject": g, **fu._scores(y, part["pred_A"].to_numpy(), "A"), **fu._scores(y, part["pred_C"].to_numpy(), "C")})
    per = pd.DataFrame(rows).merge(rd(f"final_bc_{base}_{run}_{c}_folds.csv"), on="subject")
    per["delta_CA"] = per["bal_acc_C"] - per["bal_acc_A"]
    per["delta_CA_macro_f1"] = per["macro_f1_C"] - per["macro_f1_A"]
    return cv.set_provenance(per, cv.REAL)


def contribution_rows(run):
    rows, notes = [], []
    for c in CONDS:
        for base in BASES:
            per = contribution(run, c, base)
            for col, name in (("delta_CA", "Balanced accuracy"), ("delta_CA_macro_f1", "Macro-F1")):
                ci = fu.paired_bootstrap_ci(per, col=col)
                rows.append({"Condition": f"`{c}`", "Baseline": BASE_NAME[base], "Metric": name,
                             "Mean C − A": f"{ci['mean']:+.3f}", "95% CI": f"{ci['ci_low']:+.3f} to {ci['ci_high']:+.3f}",
                             "CI excludes 0": excl(ci["ci_low"], ci["ci_high"], 0.0), "Subjects": ci["n_subjects"],
                             "Better / same / worse": f"{int((per[col] > 0).sum())} / {int((per[col] == 0).sum())} / {int((per[col] < 0).sum())}",
                             "Folds with α = 1 (EEG only)": f"{int((per['alpha_eeg'] == 1.0).sum())} of {len(per)}"})
            notes.append(f"- `{c}`, {BASE_NAME[base]}: {fu.replication_note(per)}")
    return rows, notes


def per_subject(run, c):
    """Window balanced accuracy per subject (seed 13 where there are seeds)."""
    cols = {}
    for key, name in (("a", "A"), ("reve", "REVE"), ("eegnet", "EEGNet")):
        f = rd(f"final_{key}_{run}_{c}.csv")
        cols[name] = {g: bas(p["y_true"], p["pred_13"]) for g, p in f.groupby("subject")}
    for base in BASES:
        f = rd(f"final_bc_{base}_{run}_{c}.csv")
        cols[f"C {BASE_NAME[base]}"] = {g: bas(p["y_true"], p["pred_C"]) for g, p in f.groupby("subject")}
        b = cv.set_provenance(rd(f"final_b_{base}_{run}_{c}.csv"), cv.REAL)
        s = fu.score_b(b).set_index("subject")
        cols[f"B {BASE_NAME[base]}"] = {g: s.loc[g].get("bal_acc_B", np.nan) for g in s.index}
    subs = sorted(next(iter(cols.values())))
    names = E.CONDITIONS[c][3]
    tasks = {}
    if c != "own_binary":
        src = {"A": f"final_task_a_{run}_{c}.csv", "REVE": f"final_task_reve_{run}_{c}.csv", "EEGNet": f"final_task_eegnet_{run}_{c}.csv"}
        for base in BASES:
            src[f"C {BASE_NAME[base]}"] = f"final_task_c_{base}_{run}_{c}.csv"
            src[f"B {BASE_NAME[base]}"] = f"final_task_b_{base}_{run}_{c}.csv"
        for name, fn in src.items():
            t = rd(fn)
            if "seed" in t and t["seed"].notna().any():
                t = t[t["seed"] == 13]
            tasks[name] = t.set_index(["subject", "task"])
    rows = []
    for s in subs:
        r = {"Subject": f"S{int(s):02d}"}
        for name, v in cols.items():
            x = v.get(s, np.nan)
            r[name] = "–" if pd.isna(x) else f"{x:.2f}"
        rows.append(r)
    head = ["Subject", *cols]
    out = md(rows, head)
    if tasks:
        rows = []
        any_t = tasks["A"]
        for (s, t) in any_t.index:
            r = {"Subject": f"S{int(s):02d}", "Task": t.replace("task_", ""), "Rating": names[int(any_t.loc[(s, t), "rating"])]}
            for name, tab in tasks.items():
                r[name] = ("–" if (s, t) not in tab.index else
                           ("yes" if tab.loc[(s, t), "pred"] == tab.loc[(s, t), "rating"] else f"no ({names[int(tab.loc[(s, t), 'pred'])]})"))
            rows.append(r)
        out += "\n\nTask matched (seed 13 where there are seeds; if not, the predicted class):\n\n" + md(rows, ["Subject", "Task", "Rating", *tasks])
    return out


sections = []
add = sections.append
add("## 2a. Headline: `own_three`, task level (rule a)\n")
add("Rated tasks are stated in each row. Matched is out of those tasks. For A, REVE and EEGNet, Matched lists seeds 13 / 29 / 47, balanced accuracy and macro-F1 are mean ± std across those seeds, and the CI uses seed 13. B and C are one fit. The CI is the subject-level bootstrap (2000 resamples, seed 13) over tasks. Macro-F1 has no CI in the repo, so the chance comparison applies to balanced accuracy.\n")
for run in RUNS:
    add(f"### {RUN_NAME[run]}\n\n" + md(task_tables(run, "own_three"), ["Model", "Baseline", "Rated tasks", "Matched", "Balanced accuracy", "Macro-F1", "95% CI (balanced accuracy)", "Chance", "CI excludes chance", "Exact ties"]) + "\n")
add("## 2b. Secondary: `own_three`, window level\n")
add("For A, REVE and EEGNet, mean ± std across seeds 13, 29, 47; the CI uses seed 13. B and C are one fit. B acts only on windows that have `d_hr`.\n")
WC = ["Model", "Baseline", "Windows", "Subjects", "Balanced accuracy", "Macro-F1", "95% CI (balanced accuracy)", "Chance", "CI excludes chance"]
for run in RUNS:
    add(f"### {RUN_NAME[run]}\n\n" + md(win_tables(run, "own_three"), WC) + "\n")
add("## 2c. `own_rated_binary` (not stressed = low band; stressed = moderate or high band)\n\n### Task level\n")
for run in RUNS:
    add(f"#### {RUN_NAME[run]}\n\n" + md(task_tables(run, "own_rated_binary"), ["Model", "Baseline", "Rated tasks", "Matched", "Balanced accuracy", "Macro-F1", "95% CI (balanced accuracy)", "Chance", "CI excludes chance", "Exact ties"]) + "\n")
add("### Window level\n")
for run in RUNS:
    add(f"#### {RUN_NAME[run]}\n\n" + md(win_tables(run, "own_rated_binary"), WC) + "\n")
add("## 2d. `own_binary` (task vs rest), window level\n")
for run in RUNS:
    add(f"### {RUN_NAME[run]}\n\n" + md(win_tables(run, "own_binary"), WC) + "\n")
add("## 2e. Heart rate's contribution: C − A\n")
add("Per-subject window-level scores, averaged across subjects, with the paired subject bootstrap (`fusion.paired_bootstrap_ci`, 2000 resamples, seed 13). No window-level CI. α is the weight on EEG (α = 1 is EEG only).\n")
for run in RUNS:
    rows, notes = contribution_rows(run)
    add(f"### {RUN_NAME[run]}\n\n" + md(rows, ["Condition", "Baseline", "Metric", "Mean C − A", "95% CI", "CI excludes 0", "Subjects", "Better / same / worse", "Folds with α = 1 (EEG only)"]) + "\n\nReplication (`fusion.replication_note`):\n\n" + "\n".join(notes) + "\n")
add("## 2f. Per-subject tables\n")
add("Each score is that subject's window-level balanced accuracy when held out (seed 13 where there are seeds). A subject with one class in a condition has a balanced accuracy equal to its plain accuracy. Chance across a condition is 0.333 for `own_three` and 0.5 for the binary conditions, but a single subject's score carries no CI.\n")
for c in CONDS:
    add(f"### `{c}`\n")
    for run in RUNS:
        add(f"#### {RUN_NAME[run]}\n\n" + per_subject(run, c) + "\n")

# ---- physiology, from the reports already written
R = os.path.join(ROOT, "reports")
react = pd.read_csv(os.path.join(R, "own_reactivity_baselines.csv"))
bvr = pd.read_csv(os.path.join(R, "own_bp_vs_ratings.csv"))
spo = pd.read_csv(os.path.join(R, "own_spo2_rest_task.csv"))
add("## 3. Physiology (descriptive)\n")
add("BP4 and BP5 are taken in early recovery, after each task, so they measure post-task BP, not BP during the task. S10 and S12 have no BP4 or BP5 (unverified-fields rule). No correlation coefficient is given.\n")
add("### 3a. BP reactivity under both baselines (mmHg, reading minus baseline)\n")
rows = []
for s in sorted(react["subject"].unique()):
    r = {"Subject": s}
    for base in BASES:
        for rd_ in ("BP4", "BP5"):
            x = react[(react["subject"] == s) & (react["baseline"] == base) & (react["reading"] == rd_)]
            for col, lab in (("d_map", "ΔMAP"), ("d_pp", "ΔPP")):
                r[f"{rd_} {lab} {BASE_NAME[base]}"] = f"{x[col].iloc[0]:+.1f}" if len(x) else "–"
    rows.append(r)
add(md(rows, list(rows[0])) + "\n")
rows = []
ex = {"primary": set(bvr.loc[~bvr["in_primary"], "subject"]), "sensitivity": set(), "integrity_check": set(bvr.loc[~bvr["in_integrity_check"], "subject"])}
for run in RUNS:
    for base in BASES:
        for rd_ in ("BP4", "BP5"):
            x = react[(react["baseline"] == base) & (react["reading"] == rd_) & ~react["subject"].isin(ex[run])]
            for col, lab in (("d_map", "ΔMAP"), ("d_pp", "ΔPP")):
                rows.append({"Set": RUN_NAME[run], "Baseline": BASE_NAME[base], "Reading": rd_, "Measure": lab, "Subjects": len(x),
                             "Median": f"{x[col].median():+.1f}", "Range": f"{x[col].min():+.1f} to {x[col].max():+.1f}",
                             "Above / at / below baseline": f"{int((x[col] > 0).sum())} / {int((x[col] == 0).sum())} / {int((x[col] < 0).sum())}"})
add(md(rows, list(rows[0])) + "\n")
add("### 3b. BP rise after each task against that task's rating\n")
rows = []
wide = bvr.pivot_table(index=["subject", "task", "reading", "rating_raw", "rating"], columns="baseline", values=["d_systolic", "d_map", "d_pp"]).reset_index()
for _, x in wide.iterrows():
    rows.append({"Subject": x[("subject", "")], "Task": x[("task", "")].replace("task_", ""), "Reading": x[("reading", "")],
                 "Rating": f"{int(x[('rating_raw', '')])} ({x[('rating', '')]})",
                 **{f"{lab} {BASE_NAME[b]}": f"{x[(col, b)]:+.1f}" for b in BASES for col, lab in (("d_systolic", "ΔSBP"), ("d_map", "ΔMAP"), ("d_pp", "ΔPP"))}})
add(md(rows, list(rows[0])) + "\n")
rows = []
for run in RUNS:
    for base in BASES:
        for cl in ("low", "moderate", "high"):
            x = bvr[(bvr["baseline"] == base) & (bvr["rating"] == cl) & ~bvr["subject"].isin(ex[run])]
            rows.append({"Set": RUN_NAME[run], "Baseline": BASE_NAME[base], "Rating band": cl, "Tasks": len(x), "Subjects": x["subject"].nunique(),
                         "Median ΔSBP": f"{x['d_systolic'].median():+.1f}", "Median ΔMAP": f"{x['d_map'].median():+.1f}", "Median ΔPP": f"{x['d_pp'].median():+.1f}"})
add(md(rows, list(rows[0])) + "\n")
add("### 3c. SpO₂ at rest against during tasks (%)\n")
rows = [{"Subject": x.subject, "Rest mean": f"{x.spo2_rest:.1f}", "Rest readings": x.n_rest, "Task mean": f"{x.spo2_task:.1f}", "Task readings": x.n_task, "Task − rest": f"{x.task_minus_rest:+.1f}"} for x in spo.itertuples()]
add(md(rows, list(rows[0])) + "\n")
rows = []
for run, m in (("primary", spo["in_primary"]), ("sensitivity", pd.Series(True, index=spo.index)), ("integrity_check", spo["in_integrity_check"])):
    x = spo[m]
    d = x["task_minus_rest"]
    rows.append({"Set": RUN_NAME[run], "Subjects": len(x), "Median rest": f"{x['spo2_rest'].median():.1f}", "Median task": f"{x['spo2_task'].median():.1f}",
                 "Median task − rest": f"{d.median():+.1f}", "Range": f"{d.min():+.1f} to {d.max():+.1f}", "Higher / same / lower in task": f"{int((d > 0).sum())} / {int((d == 0).sum())} / {int((d < 0).sum())}"})
add(md(rows, list(rows[0])) + "\n")

# consistency of A between its own run and the fusion run
same = []
for run in RUNS:
    for c in CONDS:
        a = rd(f"final_a_{run}_{c}.csv")["pred_13"].to_numpy()
        for base in BASES:
            same.append(np.array_equal(a, rd(f"final_bc_{base}_{run}_{c}.csv")["pred_A"].to_numpy()))
print("A (final_a, seed 13) equals A inside fusion in every file:", all(same), f"({sum(same)} of {len(same)})")
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(sections))
print("written", sys.argv[1], sum(len(s) for s in sections), "chars")
