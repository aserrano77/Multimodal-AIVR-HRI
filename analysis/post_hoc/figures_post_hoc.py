"""Figures 5 (revised) and 6 of the article.

  fig5_mechanism  (revised) (a) robot share of boxes in C10 and C11, with participants who
                  reassigned at least one box by voice highlighted; (b) reasons for the
                  rejection of voice inputs.
  fig6_coordination (new, post hoc) (a) mean composition of a round: time until the
                  participant's last deposit and time from that deposit to the end of the
                  round; (b) time from the participant's last deposit to the end of the round, per participant.

Inputs: Final58_20261010_012536 (T1, T2) and the participant- or input-level outputs of the
post hoc analyses voice_activity.py (voice_activity_participants.csv), coge_commands.py
(coge_voice_routes_C11.csv) and coordination_proxies.py (coordination_rounds.csv), read from --posthoc. These inputs are participant-level and are not public.

Usage: python figures_post_hoc.py --analysis <analysis folder> --posthoc <folder with the post hoc outputs> --out <folder>
"""
import argparse, os
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ap = argparse.ArgumentParser(); ap.add_argument('--analysis', required=True); ap.add_argument('--posthoc', required=True); ap.add_argument('--out', required=True)
a = ap.parse_args(); os.makedirs(a.out, exist_ok=True); OUT = a.out.rstrip('/\\') + os.sep
A = a.analysis; F = os.path.join(A, 'Final58_20261010_012536')
COL = {'C00': '#2a78d6', 'C10': '#eb6834', 'C11': '#1baf7a'}
LAB = {'C10': 'Robot\n(C10)', 'C11': 'Robot + voice\n(C11)'}
INK, INK2, GRID, LIGHT, HL = '#0b0b0b', '#52514e', '#e4e3df', '#c9c8c2', '#3d3a8c'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8, 'axes.edgecolor': INK2, 'axes.labelcolor': INK,
                     'xtick.color': INK2, 'ytick.color': INK2, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.linewidth': 0.6, 'xtick.major.width': 0.6, 'ytick.major.width': 0.6, 'savefig.dpi': 300})
rng = np.random.default_rng(7)
log = []

T1 = pd.read_csv(os.path.join(F, 'T1_trials.csv'), encoding='utf-8-sig')
T2 = pd.read_csv(os.path.join(F, 'T2_participant_condition.csv'), encoding='utf-8-sig')
T2 = T2[T2.n_valid_trials == 2]
P21 = pd.read_csv(os.path.join(a.posthoc, 'voice_activity_participants.csv'), encoding='utf-8')
P21 = P21.rename(columns={P21.columns[0]: 'questionnaire_code'}).set_index('questionnaire_code')
V = pd.read_csv(os.path.join(a.posthoc, 'coge_voice_routes_C11.csv'), encoding='utf-8')
R = pd.read_csv(os.path.join(a.posthoc, 'coordination_rounds.csv'), encoding='utf-8')

# ---------------- Figure 5 (revised) ----------------
fig, axs = plt.subplots(1, 2, figsize=(6.6, 3.0), gridspec_kw=dict(width_ratios=[1.1, 1.7]))
ax = axs[0]
X = T2.pivot(index='questionnaire_code', columns='condition', values='robot_route_share')[['C10', 'C11']].dropna() * 100
re = P21.reindex(X.index).box_realloc.fillna(0) > 0
J = rng.uniform(-0.09, 0.09, size=(len(X), 2))
for k, q in enumerate(X.index):
    hl = bool(re[q])
    ax.plot([0 + J[k, 0], 1 + J[k, 1]], X.loc[q, ['C10', 'C11']].values, color=HL if hl else LIGHT,
            lw=0.8 if hl else 0.5, alpha=0.9 if hl else 0.6, zorder=3 if hl else 1)
for i, c in enumerate(['C10', 'C11']):
    v = X[c].values
    ax.scatter(i + J[:, i], v, s=9, color=COL[c], edgecolor='white', linewidth=0.4, zorder=4)
    ax.boxplot(v, positions=[i], widths=0.42, showfliers=False, patch_artist=True, zorder=2,
               medianprops=dict(color=INK, lw=1.4), boxprops=dict(facecolor='none', edgecolor=INK2, lw=0.8),
               whiskerprops=dict(color=INK2, lw=0.8), capprops=dict(color=INK2, lw=0.8))
ax.set_xticks([0, 1]); ax.set_xticklabels([LAB['C10'], LAB['C11']]); ax.set_xlim(-0.5, 1.5); ax.set_ylim(-4, 104)
ax.set_ylabel('Boxes deposited by the robot, %'); ax.yaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True)
n_re, n_no = int(re.sum()), int((~re).sum())
ax.legend(handles=[Line2D([], [], color=HL, lw=0.9, label=f'Reassigned ≥ 1 box (n = {n_re})'),
                   Line2D([], [], color=LIGHT, lw=0.9, label=f'No reassignment (n = {n_no})')],
          loc='lower center', fontsize=6.3, frameon=False, handlelength=1.2, borderaxespad=0.2)
ax.set_title(f'(a) Work split, N = {len(X)}', fontsize=8, loc='left', color=INK)
log.append(f'Fig5a: N = {len(X)}; reassigned {n_re}; none {n_no}; median change reassigned '
           f'{(X.C11 - X.C10)[re].median():.1f} pp, none {(X.C11 - X.C10)[~re].median():.1f} pp')

ax = axs[1]
c11 = T1[(T1.condition == 'C11') & (T1.valid_for_analysis.astype(str).str.lower().isin(['true', '1']))]
tot = {c.replace('voice_reason__', ''): c11[c].sum() for c in c11.columns if c.startswith('voice_reason__')}
po = V[V.pick_only]
po_dest = int(po.names_destination.sum()); po_nodest = int(len(po) - po_dest)
assert len(po) == tot['unsupported_operational_intent_Pick'], (len(po), tot['unsupported_operational_intent_Pick'])
groups = [('Speech not recognized', tot['normalization_not_executable_Unrecognized']),
          ('"Pick up" request (verb not supported)', len(po)),
          ('No valid deposit slot', tot['no_valid_deposit_slot']),
          ('Nothing to resume', tot['no_stopped_task_to_resume']),
          ('Ambiguous utterance', tot['normalization_not_executable_Ambiguous'])]
used = {'normalization_not_executable_Unrecognized', 'unsupported_operational_intent_Pick', 'no_valid_deposit_slot',
        'no_stopped_task_to_resume', 'normalization_not_executable_Ambiguous'}
other = {k: v for k, v in tot.items() if k not in used}
groups.append((f'Other reasons ({sum(1 for v in other.values() if v > 0)} types)', sum(other.values())))
total_rej = sum(v for _, v in groups); total_in = int(c11.voice_inputs.sum())
names = [n for n, _ in groups][::-1]; vals = [v for _, v in groups][::-1]
colors = [COL['C11'] for n in names]
ax.barh(names, vals, color=colors, height=0.62)
for i, x in enumerate(vals):
    ax.text(x + 3, i, f'{int(x)} ({x / total_rej * 100:.0f}%)', va='center', fontsize=7, color=INK)
ax.set_xlim(0, max(vals) * 1.32); ax.set_xlabel('Rejected voice inputs')
ax.xaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True)
ax.spines['left'].set_visible(False); ax.tick_params(axis='y', length=0)
ax.set_title(f'(b) Rejection reasons, N = {int(total_rej)} inputs', fontsize=8, loc='left', color=INK)
fig.tight_layout(); fig.savefig(OUT + 'fig5_mechanism.pdf'); fig.savefig(OUT + 'fig5_mechanism.png'); plt.close(fig)
log.append(f'Fig5b: rejected {int(total_rej)} of {total_in}; pick-only {len(po)} (zone {po_dest}, no zone {po_nodest}); groups ' +
           '; '.join(f'{n} {int(v)}' for n, v in groups))

# ---------------- Figure 6 (new, post hoc) ----------------
M = R.groupby(['questionnaire_code', 'condition'])[['duration_s', 'human_last_dep_s', 'final_wait_s']].mean().unstack()
M = M.dropna()
fig, axs = plt.subplots(1, 2, figsize=(6.6, 2.9), gridspec_kw=dict(width_ratios=[1.6, 1]))
ax = axs[0]
for i, c in enumerate(['C10', 'C11']):
    h = M[('human_last_dep_s', c)].mean(); w = M[('final_wait_s', c)].mean(); d = M[('duration_s', c)].mean()
    y = 1 - i
    ax.barh(y, h, color=COL[c], height=0.5, alpha=0.45)
    ax.barh(y, w, left=h, color=COL[c], height=0.5)
    ax.text(h / 2, y, f'{h:.1f} s', ha='center', va='center', fontsize=7, color=INK)
    ax.text(h + w / 2, y, f'{w:.1f} s', ha='center', va='center', fontsize=7, color='white' if w > 12 else INK)
    ax.text(d + 1.5, y, f'{d:.1f} s', ha='left', va='center', fontsize=7, color=INK2)
    log.append(f'Fig6a {c}: mean participant part {h:.1f} s, robot alone {w:.1f} s, round {d:.1f} s')
ax.set_yticks([1, 0]); ax.set_yticklabels(['Robot (C10)', 'Robot + voice (C11)'])
ax.set_xlabel('Time from the start of the round, s (mean)'); ax.set_ylim(-0.6, 1.6)
ax.set_xlim(0, max(M[('duration_s', 'C10')].mean(), M[('duration_s', 'C11')].mean()) * 1.18)
ax.xaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True); ax.tick_params(axis='y', length=0)
ax.spines['left'].set_visible(False)
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=INK2, alpha=0.35, label="Until the participant's last deposit"),
                   plt.Rectangle((0, 0), 1, 1, color=INK2, label='Robot finishing alone')],
          loc='upper center', bbox_to_anchor=(0.45, -0.25), ncol=2, fontsize=6.5, frameon=False)
ax.set_title(f'(a) Composition of a round, N = {len(M)}', fontsize=8, loc='left', color=INK)

ax = axs[1]
W = pd.DataFrame({c: M[('final_wait_s', c)] for c in ['C10', 'C11']})
J = rng.uniform(-0.09, 0.09, size=(len(W), 2))
for k in range(len(W)):
    ax.plot([0 + J[k, 0], 1 + J[k, 1]], W.iloc[k].values, color=LIGHT, lw=0.5, alpha=0.6, zorder=1)
for i, c in enumerate(['C10', 'C11']):
    v = W[c].values
    ax.scatter(i + J[:, i], v, s=9, color=COL[c], edgecolor='white', linewidth=0.4, zorder=3)
    ax.boxplot(v, positions=[i], widths=0.42, showfliers=False, patch_artist=True, zorder=2,
               medianprops=dict(color=INK, lw=1.4), boxprops=dict(facecolor='none', edgecolor=INK2, lw=0.8),
               whiskerprops=dict(color=INK2, lw=0.8), capprops=dict(color=INK2, lw=0.8))
ax.set_xticks([0, 1]); ax.set_xticklabels([LAB['C10'], LAB['C11']]); ax.set_xlim(-0.5, 1.5)
ax.set_ylabel('Time per round, s'); ax.yaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True)
ax.set_title(f'(b) Robot finishing alone, N = {len(W)}', fontsize=8, loc='left', color=INK)
dw = W.C11 - W.C10
dh = M[('human_last_dep_s', 'C11')] - M[('human_last_dep_s', 'C10')]
dt = M[('duration_s', 'C11')] - M[('duration_s', 'C10')]
log.append(f'Fig6b: N = {len(W)}; medians C10 {W.C10.median():.1f} s, C11 {W.C11.median():.1f} s; '
           f'mean changes: participant part {dh.mean():+.1f} s, robot alone {dw.mean():+.1f} s, round {dt.mean():+.1f} s')
fig.tight_layout(); fig.savefig(OUT + 'fig6_coordination.pdf'); fig.savefig(OUT + 'fig6_coordination.png'); plt.close(fig)
open(OUT + 'figures_post_hoc_log.txt', 'w', encoding='utf-8').write('\n'.join(log) + '\n')
print('\n'.join(log))
