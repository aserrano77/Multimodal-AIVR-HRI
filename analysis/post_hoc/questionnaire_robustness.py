"""Post hoc analysis: robustness of the retrospective questionnaire comparisons (Section 5.6).
(retrospective questionnaire).

1. Reproduces the H3 equivalence test (TOST on the paired Raw NASA-TLX
   difference C11 - C10, bounds dz = +/-0.5, noncentral t).
2. Repeats it without the participants who reported that they did not try to
   give any voice command.
3. Recency and adjacency: whether the C11 - C10 difference in NASA-TLX and SEQ
   depends on which of the two conditions came later in the order, and on
   whether they were consecutive or separated by C00.

Exploratory (post hoc) analysis, not planned before data collection.
Usage: python questionnaire_robustness.py --final58 <Final58 folder> --out <folder>
"""
import argparse, os
import numpy as np, pandas as pd
from scipy.stats import nct, t as tdist, wilcoxon, mannwhitneyu

BOUND = 0.5


def tost_dz(d, bound=BOUND):
    d = np.asarray(d, float)
    n = len(d)
    m, sd = d.mean(), d.std(ddof=1)
    tval = m / (sd / np.sqrt(n))
    p_low = nct.sf(tval, n - 1, -bound * np.sqrt(n))   # H0: dz <= -bound
    p_up = nct.cdf(tval, n - 1, bound * np.sqrt(n))    # H0: dz >= +bound
    se = sd / np.sqrt(n)
    ci90 = (m - tdist.ppf(.95, n - 1) * se, m + tdist.ppf(.95, n - 1) * se)
    return dict(n=n, mean=m, sd=sd, dz=m / sd, raw_bound=bound * sd, ci90=ci90, p_low=p_low, p_up=p_up,
                equivalent=bool(p_low < .05 and p_up < .05))


def fmt(r):
    return (f"N = {r['n']}, mean diff = {r['mean']:+.2f} (SD {r['sd']:.2f}), dz = {r['dz']:.2f}, "
            f"bounds = +/-{r['raw_bound']:.2f} points, 90% CI [{r['ci90'][0]:.2f}, {r['ci90'][1]:.2f}], "
            f"p_lower = {r['p_low']:.3g}, p_upper = {r['p_up']:.3g}, equivalent = {r['equivalent']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--final58", required=True)
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    q = pd.read_csv(os.path.join(a.final58, "T3_questionnaire.csv"), encoding="utf-8-sig")
    q = q[q.questionnaire_selection_status == "selected"]
    tlx = q.pivot(index="questionnaire_code", columns="condition", values="Raw_TLX").dropna()
    seq = q.pivot(index="questionnaire_code", columns="condition", values="SEQ").dropna()
    perm = q.groupby("questionnaire_code").assigned_permutation.first()
    status = q[q.condition == "C11"].set_index("questionnaire_code").voice_correspondence_status
    L = [f"voice_correspondence_status in C11: {status.value_counts().to_dict()}"]

    d = tlx.C11 - tlx.C10
    L.append("H3 TOST, all participants: " + fmt(tost_dz(d)))
    tried = status[status == "observed"].index
    d_tried = d.loc[d.index.intersection(tried)]
    L.append("H3 TOST, only participants who tried voice: " + fmt(tost_dz(d_tried)))
    w = wilcoxon(tlx.C11.loc[d_tried.index], tlx.C10.loc[d_tried.index])
    L.append(f"  Wilcoxon C11 vs C10 (tried voice): W = {w.statistic:.1f}, p = {w.pvalue:.3f}")
    ds = seq.C11 - seq.C10
    ds_tried = ds.loc[ds.index.intersection(tried)]
    w = wilcoxon(seq.C11.loc[ds_tried.index], seq.C10.loc[ds_tried.index])
    L.append(f"SEQ C11 vs C10 (tried voice): median diff = {ds_tried.median():+.1f}, W = {w.statistic:.1f}, p = {w.pvalue:.3f}, N = {len(ds_tried)}")

    order = perm.str.split(">")
    later = order.apply(lambda o: "C11" if o.index("C11") > o.index("C10") else "C10")
    adjacent = order.apply(lambda o: abs(o.index("C11") - o.index("C10")) == 1)
    for name, dd in (("NASA-TLX", d), ("SEQ", ds)):
        g = pd.DataFrame({"d": dd, "later": later.reindex(dd.index), "adjacent": adjacent.reindex(dd.index)})
        for col, levels in (("later", ("C10", "C11")), ("adjacent", (True, False))):
            x, y = g[g[col] == levels[0]].d, g[g[col] == levels[1]].d
            mw = mannwhitneyu(x, y, alternative="two-sided")
            L.append(f"{name} C11 - C10 by {col}: {levels[0]} median {x.median():+.2f} (n = {len(x)}), "
                     f"{levels[1]} median {y.median():+.2f} (n = {len(y)}); Mann-Whitney U = {mw.statistic:.1f}, p = {mw.pvalue:.3f}")
    for lv in ("C10", "C11"):
        dd = d[later.reindex(d.index) == lv]
        L.append(f"H3 TOST when {lv} came later: " + fmt(tost_dz(dd)))
    open(os.path.join(a.out, "questionnaire_robustness_results.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
