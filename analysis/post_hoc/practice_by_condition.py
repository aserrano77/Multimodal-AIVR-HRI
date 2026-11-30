"""Post hoc analysis: practice and condition, condition x position interaction (Section 5.6).

Reproduces the round-level mixed model of log execution time used in the
article (condition + position of the condition in the order + round within the
condition, random intercept per participant) and adds the condition x position
interaction, to test whether the practice effect differed between conditions,
in particular for participants who experienced C11 first.

Exploratory (post hoc) analysis, not planned before data collection.
Usage: python practice_by_condition.py --final58 <Final58 folder> --out <folder>
"""
import argparse, os
import numpy as np, pandas as pd
import statsmodels.formula.api as smf
from scipy.stats import chi2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--final58", required=True)
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    t = pd.read_csv(os.path.join(a.final58, "T1_trials.csv"), encoding="utf-8-sig")
    t = t[t.valid_for_analysis == True].copy()
    t["log_time"] = np.log(t.trial_duration_s)
    t["position"] = t.position_of_condition_in_order.astype(int).astype(str)
    t["round"] = t.round_index.astype(int).astype(str)
    L = [f"Valid rounds: {len(t)}; participants: {t.questionnaire_code.nunique()}"]
    base_f = "log_time ~ C(condition, Treatment('C00')) + C(position) + C(round)"
    int_f = "log_time ~ C(condition, Treatment('C00')) * C(position) + C(round)"
    m0 = smf.mixedlm(base_f, t, groups=t.questionnaire_code).fit(reml=True)
    L.append("Main-effects model (REML), time ratios:")
    for k, v in m0.params.items():
        if k not in ("Intercept", "Group Var"):
            L.append(f"  {k}: ratio {np.exp(v):.2f}, p = {m0.pvalues[k]:.3g}")
    m0ml = smf.mixedlm(base_f, t, groups=t.questionnaire_code).fit(reml=False)
    m1ml = smf.mixedlm(int_f, t, groups=t.questionnaire_code).fit(reml=False)
    lr = 2 * (m1ml.llf - m0ml.llf)
    dfd = len(m1ml.fe_params) - len(m0ml.fe_params)
    L.append(f"Condition x position interaction, likelihood-ratio test (ML): chi2({dfd}) = {lr:.2f}, p = {chi2.sf(lr, dfd):.3f}")
    # C11 / C10 time ratio by position of the conditions (descriptive, from the interaction model)
    m1 = smf.mixedlm("log_time ~ C(condition) * C(position) + C(round)", t, groups=t.questionnaire_code).fit(reml=True)
    grid = pd.DataFrame([(c, p, "1") for c in ("C00", "C10", "C11") for p in ("1", "2", "3")], columns=["condition", "position", "round"])
    grid["pred"] = m1.predict(grid)
    pv = grid.pivot(index="position", columns="condition", values="pred")
    L.append("Predicted round time (s, first round of the condition) by condition and position:")
    for p in ("1", "2", "3"):
        L.append(f"  Position {p}: C00 {np.exp(pv.loc[p, 'C00']):.1f}, C10 {np.exp(pv.loc[p, 'C10']):.1f}, C11 {np.exp(pv.loc[p, 'C11']):.1f}")
    for p in ("1", "2", "3"):
        L.append(f"  Position {p}: predicted time ratio C11/C10 = {np.exp(pv.loc[p, 'C11'] - pv.loc[p, 'C10']):.2f}, "
                 f"C10/C00 = {np.exp(pv.loc[p, 'C10'] - pv.loc[p, 'C00']):.2f}")
    # Participants who experienced C11 first: C11 - C10 per participant
    first = t.groupby("questionnaire_code").assigned_permutation.first().str.split(">").str[0]
    w = t.groupby(["questionnaire_code", "condition"]).trial_duration_s.mean().unstack()
    full = t.groupby(["questionnaire_code", "condition"]).size().unstack()
    w = w[(full == 2).all(axis=1)]
    d = (w.C11 - w.C10)
    for f in ("C00", "C10", "C11"):
        dd = d[first.reindex(d.index) == f]
        L.append(f"C11 - C10 time (participants with two valid rounds in every condition), first condition {f}: "
                 f"median {dd.median():+.1f} s, n = {len(dd)}")
    open(os.path.join(a.out, "practice_by_condition_results.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
