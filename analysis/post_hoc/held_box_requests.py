"""Post hoc analysis: voice requests for the box the robot was already carrying (Sections 5.4 and 5.6).

Characterises the 32 grasp-state rejections in C11 in which the box selected
was held by the robot itself, and runs a sensitivity analysis of the
C11 - C10 execution-time contrast without the participants who had them.

Exploratory (post hoc) analysis, not planned before data collection.

Inputs
  --final58  folder with the Final58 consolidation (T1_perception_association_evidence.csv,
             T2_participant_condition.csv)
  --raw-root folder that contains the raw headset dumps (P47E_RAW_<headset>_<date>),
             as copied from the Meta Quest 3 devices
Outputs (in --out)
  held_box_requests.csv   one row per event, with the voice command that preceded it
  held_box_requests_results.txt          Wilcoxon contrast with and without affected participants
"""
import argparse, collections, csv, json, os
import numpy as np, pandas as pd
from scipy.stats import wilcoxon, spearmanr

DEFERRAL = "voice_current_assigned_held_target_allowed_for_p40b_deferral"


def local_path(source_file, raw_root):
    # Source paths were recorded on the analysis machine as
    # <drive>:\P47E_<BACKUP|RAW>_<headset>_<date>\...; the dumps now live in
    # <raw_root>\P47E_RAW_<headset>_<date>\...
    parts = source_file.replace("/", "\\").split("\\")
    suffix = parts[1].split("_", 2)[2]
    return os.path.join(raw_root, "P47E_RAW_" + suffix, *parts[2:])


_cache = {}


def load_jsonl(path):
    if path not in _cache:
        with open(path, encoding="utf-8", errors="replace") as fh:
            _cache[path] = [json.loads(l.lstrip("﻿")) if l.strip() else {} for l in fh]
    return _cache[path]


def matched_rank_biserial(d):
    d = d[d != 0]
    r = pd.Series(np.abs(d)).rank().values
    return (r[d > 0].sum() - r[d < 0].sum()) / r.sum()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--final58", required=True)
    ap.add_argument("--raw-root", required=True)
    ap.add_argument("--out", default=".")
    a = ap.parse_args()

    ev = [x for x in csv.DictReader(open(os.path.join(a.final58, "T1_perception_association_evidence.csv"), encoding="utf-8-sig"))
          if x["candidate_is_held"] == "True"]

    rows = []
    for x in ev:
        L = load_jsonl(local_path(x["source_file"], a.raw_root))
        i = int(x["source_line"]) - 1
        t0 = float(L[i]["timestamp_unity"])
        before = L[max(0, i - 60):i]
        after = L[i + 1:i + 15]
        voice = None
        for e in reversed(before):
            if e.get("event_type") == "voice_command_received_diagnostic":
                voice = e
                break
        deferral = next((e for e in after if e.get("event_type") == DEFERRAL), None)
        resolved = any(e.get("event_type") == "multimodal_intent_resolved" for e in after)
        rejected = any(e.get("event_type") == "voice_command_rejected" for e in after)
        dep = None
        for e in L[i + 1:i + 4000]:
            if e.get("event_type") == "round_correct_deposit_registered" and x["box_id"] in json.dumps(e.get("payload", {})):
                dep = float(e["timestamp_unity"]) - t0
                break
        rows.append({
            "questionnaire_code": x["questionnaire_code"],
            "trial_id": x["trial_id"],
            "condition": x["condition"],
            "box_id": x["box_id"],
            "timestamp_unity": t0,
            "voice_transcript": voice["payload"].get("raw_transcript", "") if voice else "",
            "voice_same_unity_timestamp": bool(voice) and float(voice["timestamp_unity"]) == t0,
            "deferral_rule_applied": deferral is not None,
            "requested_equals_held": bool(deferral) and deferral["payload"].get("requested_target_id") == deferral["payload"].get("held_object_id"),
            "intent_resolved": resolved,
            "voice_command_rejected": rejected,
            "box_deposited_after_s": round(dep, 2) if dep is not None else "",
            "source_file": x["source_file"],
            "source_line": x["source_line"],
        })
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "held_box_requests.csv"), index=False, encoding="utf-8")

    T = pd.read_csv(os.path.join(a.final58, "T2_participant_condition.csv"), encoding="utf-8-sig")
    T = T[T.n_valid_trials == 2]
    w = T.pivot(index="questionnaire_code", columns="condition", values="trial_duration_s").dropna()
    cnt = collections.Counter(r["questionnaire_code"] for r in rows)
    lines = []

    def report(label, w):
        d = (w["C11"] - w["C10"]).values
        s = wilcoxon(w["C11"], w["C10"])
        lines.append(f"{label}: N={len(w)}, median C11-C10 = {np.median(d):+.1f} s, "
                     f"Wilcoxon W = {s.statistic:.1f}, p = {s.pvalue:.2g}, r = {matched_rank_biserial(d):.2f}")

    report("All participants with two valid rounds per condition", w)
    affected = [c for c in w.index if cnt.get(c, 0) > 0]
    lines.append(f"Affected participants in that set: {len(affected)} ({sum(cnt[c] for c in affected)} events)")
    report("Excluding affected participants", w.drop(affected))
    k = pd.Series({c: cnt.get(c, 0) for c in w.index})
    rho = spearmanr(k, w["C11"] - w["C10"])
    lines.append(f"Spearman, events per participant vs C11-C10 time cost: rho = {rho.statistic:.2f}, p = {rho.pvalue:.2f}")
    df = pd.DataFrame(rows)
    lines.append(f"Events: {len(df)}; preceded by a voice command at the same Unity timestamp: {int(df.voice_same_unity_timestamp.sum())}; "
                 f"deferral rule applied: {int(df.deferral_rule_applied.sum())}; requested box = held box: {int(df.requested_equals_held.sum())}; "
                 f"intent resolved: {int(df.intent_resolved.sum())}; voice command rejected: {int(df.voice_command_rejected.sum())}; "
                 f"box deposited afterwards: {int((df.box_deposited_after_s != '').sum())}")
    dep = pd.to_numeric(df.box_deposited_after_s, errors="coerce")
    lines.append(f"Time from event to deposit: median {dep.median():.1f} s (range {dep.min():.1f}-{dep.max():.1f} s)")
    open(os.path.join(a.out, "held_box_requests_results.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
