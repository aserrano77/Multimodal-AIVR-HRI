# Post hoc analyses

Exploratory analyses that were not planned before data collection. They are reported in Section 5.6 of the article (and, for the robot speed, in Section 3.2), involve many comparisons in moderate samples and are reported without correction for multiplicity, so they should be read as descriptive.

| Script | Article | Public output in [`results/post_hoc/`](../../results/post_hoc) |
|---|---|---|
| [`robot_speed.py`](robot_speed.py) | Configured robot and participant speeds and the robot's observed speed (Section 3.2) | `robot_speed_results.txt` |
| [`held_box_requests.py`](held_box_requests.py) | Voice requests for the box the robot was already carrying, and the time cost of voice without the participants who made them (Sections 5.4 and 5.6) | `held_box_requests_results.txt` |
| [`voice_activity.py`](voice_activity.py) | Voice use, accepted and rejected commands, reassignments, work split and time cost (Section 5.6, Figure 5a) | `voice_activity_results.txt` |
| [`coordination_proxies.py`](coordination_proxies.py) | Proxies of concurrent work and waiting (Section 5.6, Table 4, Figure 6) | `coordination_results.txt` |
| [`voice_interaction_duration.py`](voice_interaction_duration.py) | Duration of each voice interaction and of the robot's start after a reassignment (Section 5.6) | `voice_interaction_duration_results.txt` |
| [`coge_commands.py`](coge_commands.py) | Commands beginning with *coge* and nearest-box requests (Sections 3.3 and 5.6) | `coge_commands_results.txt` |
| [`practice_by_condition.py`](practice_by_condition.py) | Condition x position interaction in the round-level mixed model (Section 5.6) | `practice_by_condition_results.txt` |
| [`questionnaire_robustness.py`](questionnaire_robustness.py) | Order effects in the retrospective questionnaire and H3 equivalence test in subsamples (Section 5.6) | `questionnaire_robustness_results.txt` |
| [`figures_post_hoc.py`](figures_post_hoc.py) | Figures 5 and 6 | [`results/figures/`](../../results/figures), log in `figures_post_hoc_log.txt` |

## Inputs

Unlike the scripts in [`analysis/`](..), which read the participant-level tables, these scripts read the internal data consolidation from which those tables were derived (folder `Final58_20261010_012536`, with the round, participant x condition and questionnaire tables) and, for the analyses of voice inputs and robot tasks, the raw session logs of the headsets (event streams `*events.jsonl` and samples `*samples.csv`). `robot_speed.py` and `voice_interaction_duration.py` also read the Unity project (scene configuration and the robot's audio clips). None of these inputs is shared, for the reasons given in [`docs/data_access.md`](../../docs/data_access.md); the scripts are published so that the procedures can be inspected.

The scripts that write participant- or input-level tables (`held_box_requests.csv`, `voice_routes_C11.csv`, `voice_activity_participants.csv`, `coordination_rounds.csv`, `voice_interactions.csv`, `coge_voice_routes_C11.csv`) do so only in the output folder given with `--out`; those tables are not shared either.

## Running

`voice_activity.py` needs the output of `held_box_requests.py`, and `figures_post_hoc.py` needs the outputs of `voice_activity.py`, `coge_commands.py` and `coordination_proxies.py`. With `<analysis>` the folder of the consolidation, `<raw>` the folder that contains the headset dumps (`P47E_RAW_*`), `<project>` the Unity project and `<out>` an output folder:

```bash
pip install -r requirements.txt
python held_box_requests.py          --final58 <analysis>/Final58_20261010_012536 --raw-root <raw> --out <out>
python voice_activity.py             --analysis <analysis> --raw-root <raw> --held <out>/held_box_requests.csv --out <out>
python coordination_proxies.py       --analysis <analysis> --raw-root <raw> --out <out>
python voice_interaction_duration.py --analysis <analysis> --raw-root <raw> --project <project> --out <out>
python coge_commands.py              --analysis <analysis> --raw-root <raw> --out <out>
python practice_by_condition.py      --final58 <analysis>/Final58_20261010_012536 --out <out>
python questionnaire_robustness.py   --final58 <analysis>/Final58_20261010_012536 --out <out>
python robot_speed.py                --analysis <analysis> --raw-root <raw> --project <project> --out <out>
python figures_post_hoc.py           --analysis <analysis> --posthoc <out> --out <out>/figures
```

The published outputs were produced with Python 3.10 and the library versions in [`requirements.txt`](requirements.txt).
