"""Post hoc analysis: commands beginning with "coge" and nearest-box requests in C11 (Sections 3.3 and 5.6).

Exploratory (post hoc) analysis, not planned before data collection.

For every processed voice input (voice_route_result) in the valid C11 rounds of
Final58_20261010_012536 (T1), it recovers the raw transcript (last preceding
voice_command_normalized), the routing reason and the spoken robot feedback
(voice_feedback_spoken at the same Unity timestamp), and reports:
  - inputs whose transcript begins with "coge" (or a close variant) and their outcome;
  - inputs classified as pick-only (unsupported_operational_intent_Pick), how many
    named a destination, and the robot feedback they received;
  - inputs mentioning "mas cercana" and their outcome;
  - the rejection rate without the "coge" inputs;
  - exploratory association between pick-only inputs and the C11 - C10 time cost.

Outputs (--out):
  coge_commands_results.txt          aggregated results (public)
  coge_voice_routes_C11.csv one row per voice input with transcript (PRIVATE: participant-level)

Usage:
  python coge_commands.py --analysis <...>\\analysis --raw-root <folder with P47E_RAW_* dumps> --out <folder>
Reuses session_files from voice_activity.py (same folder).
"""
import argparse, json, os, sys
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from voice_activity import session_files, ACCEPTED  # noqa: E402

KEEP = ('"voice_command_normalized"', '"voice_route_result"', '"voice_feedback_spoken"')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analysis", required=True)
    ap.add_argument("--raw-root", required=True)
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    F = os.path.join(a.analysis, "Final58_20261010_012536")
    t1 = pd.read_csv(os.path.join(F, "T1_trials.csv"), encoding="utf-8-sig")
    files = session_files(a.analysis, a.raw_root)
    cache, rows = {}, []
    for _, r in t1[t1.condition == "C11"].iterrows():
        tid = r.trial_id.split("_dup")[0]
        for f in files[r.questionnaire_code]:
            if f not in cache:
                cache[f] = [json.loads(l.lstrip("﻿")) for l in open(f, encoding="utf-8", errors="replace")
                            if any(k in l for k in KEEP)]
            ev, last = cache[f], None
            for i, e in enumerate(ev):
                p = e["payload"]
                if e["event_type"] == "voice_command_normalized":
                    last = p
                    continue
                if e["event_type"] != "voice_route_result" or p.get("trial_id") != tid:
                    continue
                fb = next((x["payload"] for x in ev[max(0, i - 4):i + 4] if x["event_type"] == "voice_feedback_spoken"
                           and abs(x["timestamp_unity"] - e["timestamp_unity"]) < 0.5), {})
                rows.append(dict(questionnaire_code=r.questionnaire_code, trial_id=r.trial_id,
                                 timestamp_unity=e["timestamp_unity"], raw_transcript=(last or {}).get("raw_transcript", ""),
                                 normalized_text=p.get("normalized_text", ""), intent_kind=p.get("intent_kind"),
                                 reason=p.get("reason"), accepted=p.get("reason") in ACCEPTED,
                                 feedback_kind=fb.get("feedback_kind"), feedback_text=fb.get("feedback_text")))
    v = pd.DataFrame(rows)
    raw = v.raw_transcript.fillna("").str.lower().str.strip(" ¿¡.,")
    v["coge"] = raw.str.match(r"^(coge|cógeme|cogeme|recoge|coja)") | v.normalized_text.fillna("").str.startswith("coge")
    v["pick_only"] = v.reason.eq("unsupported_operational_intent_Pick")
    v["names_destination"] = raw.str.contains("zona|llév|llev|deposit|sitio")
    v["nearest"] = raw.str.contains("cercan")
    v.to_csv(os.path.join(a.out, "coge_voice_routes_C11.csv"), index=False, encoding="utf-8")

    L = []
    L.append(f"Processed voice inputs in valid C11 rounds: {len(v)}; accepted: {int(v.accepted.sum())}; rejected: {int((~v.accepted).sum())}")
    c = v[v.coge]
    L.append(f"Inputs beginning with 'coge': {len(c)} ({len(c)/len(v):.1%}); participants: {c.questionnaire_code.nunique()}; executed: {int(c.accepted.sum())}")
    L.append("  by routing reason: " + json.dumps(c.reason.value_counts().to_dict()))
    po = v[v.pick_only]
    L.append(f"Pick-only (unsupported_operational_intent_Pick): {len(po)}; naming a destination: {int(po.names_destination.sum())} "
             f"({po[po.names_destination].questionnaire_code.nunique()} participants); all begin with 'coge': {bool(po.coge.all())}")
    L.append("  robot feedback received: " + json.dumps(po.feedback_text.value_counts(dropna=False).to_dict(), ensure_ascii=False))
    n = v[v.nearest]
    L.append(f"Inputs mentioning 'mas cercana': {len(n)}; participants: {n.questionnaire_code.nunique()}; executed: {int(n.accepted.sum())}")
    with_comp = n.raw_transcript.str.lower().str.contains(r"cercana a (?:m[ií]|ti)\b", regex=True)
    L.append(f"  with 'a mi'/'a ti': {int(with_comp.sum())}; feedback: " + json.dumps(n[with_comp].feedback_text.value_counts().to_dict(), ensure_ascii=False))
    L.append("  by routing reason: " + json.dumps(n.reason.value_counts().to_dict()))
    L.append("  feedback received: " + json.dumps(n.feedback_text.value_counts().to_dict(), ensure_ascii=False))
    nc = v[~v.coge]
    L.append(f"Rejection rate without 'coge' inputs: {int((~nc.accepted).sum())}/{len(nc)} = {(~nc.accepted).mean():.1%}")
    both = set(c.questionnaire_code) & set(v[raw.str.startswith("lleva") & v.reason.eq("submitted_pick_and_place")].questionnaire_code)
    L.append(f"Participants who used 'coge' and also had at least one executed 'lleva' command: {len(both)} of {c.questionnaire_code.nunique()}")

    # exploratory: pick-only inputs ("Comando recibido" without action) vs C11 - C10 time cost (N = 50 set of the article)
    T2 = pd.read_csv(os.path.join(F, "T2_participant_condition.csv"), encoding="utf-8-sig")
    T2 = T2[T2.n_valid_trials == 2]
    tm = T2.pivot(index="questionnaire_code", columns="condition", values="trial_duration_s").dropna()
    used = T2[T2.condition == "C11"].set_index("questionnaire_code").used_trial_ids.str.split(";")
    valid = {(q, t) for q, ts in used.items() for t in ts}
    vv = v[[(q, t) in valid for q, t in zip(v.questionnaire_code, v.trial_id)]]
    k = vv.groupby("questionnaire_code").agg(pick_only=("pick_only", "sum"), coge=("coge", "sum"), inputs=("reason", "size"))
    D = pd.DataFrame({"d_time": tm.C11 - tm.C10}).join(k).fillna(0)
    for col in ("pick_only", "coge"):
        rho, p = spearmanr(D[col], D.d_time)
        L.append(f"Spearman, {col} inputs per participant vs C11 - C10 time cost: rho = {rho:.2f}, p = {p:.3f}, N = {len(D)}")
    sub = D[D.inputs > 0]
    rho, p = spearmanr(sub.pick_only / sub.inputs, sub.d_time)
    L.append(f"Spearman, share of pick-only inputs vs time cost (participants with voice input): rho = {rho:.2f}, p = {p:.3f}, N = {len(sub)}")
    D2 = D.assign(any_po=D.pick_only > 0)
    L.append("Median time cost by any pick-only input: " + json.dumps(D2.groupby("any_po").d_time.agg(["size", "median"]).round(1).to_dict()))
    out = "\n".join(L)
    print(out)
    open(os.path.join(a.out, "coge_commands_results.txt"), "w", encoding="utf-8").write(out + "\n")


if __name__ == "__main__":
    main()
