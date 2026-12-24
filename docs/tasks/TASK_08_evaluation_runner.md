# Task 08: evaluation runner and comparison videos

Put this file in `docs/tasks/` and tell Claude Code:
"Read CLAUDE.md, then do docs/tasks/TASK_08_evaluation_runner.md."
All rules of CLAUDE.md hold. Do this only after Task 07 is reported.

## Purpose

One command that takes a design and a controller, runs evaluation episodes, and
saves everything needed to look at the result: video, VTK series, and tables.
Also a side-by-side video for comparing designs or controllers. Built and checked
with the test backend. Nothing here interprets results physically.

## Part 1: `scripts/evaluate.py`

```bash
python scripts/evaluate.py --config <yaml> --controller constant|sine|ppo \
    [--checkpoint <path>] [--design <yaml or json>] --episodes 1 --output-directory <dir> \
    [--video] [--vtk]
```

It writes to the output directory:

- `cycles.csv`: one row per cycle with the action (heave amplitude, frequency,
  stiffness) and every `CycleResult` field;
- `substeps.csv`: one row per snapshot with time, heave, pitch angle and the three
  loads (only when snapshots are recorded);
- the video and the VTK series from Task 07, if asked;
- `run_manifest.yaml`: git commit, dirty flag, configuration, design, controller,
  backend name, and the label "test backend, not physics" when the backend is a
  test one. Follow the manifest pattern of VarFlExI's `studies/common/run_case.py`.

The `ppo` controller loads a stable-baselines3 checkpoint saved by
`algorithms/ppo_train.py`. If that script does not save checkpoints yet, add
that, with the path recorded in its manifest.

## Part 2: side-by-side comparison

`python/sorogym/visualize/compare.py` and the script
`scripts/compare_episodes.py --runs <dir1> <dir2> [<dir3>] --output <name>.mp4`
put two or three evaluation runs in one video, side by side. The runs share axes
limits, colour scale and time. Each panel is titled with its design and
controller, and the watermark applies as in Task 07.

## Part 3: one demonstration with the test backend

1. A stiffness comparison: three evaluation runs in oscillator mode, at the low,
   middle and high stiffness of `configs/fin_test_animation.yaml`, each with a
   constant action for 8 cycles. Combine them into
   `docs/media/test_stiffness_comparison.mp4`.
2. A pipeline check of training and evaluation together: a short PPO run (a few
   thousand cycles at most, with the test values) saving a checkpoint, then
   `evaluate.py --controller ppo` on it with video. This only checks that a
   trained policy can be loaded, run and filmed. Do not report what the policy
   learned.

## Part 4: tests

1. `evaluate.py` with the stub and the test backend writes every file listed in
   Part 1, and `cycles.csv` has one row per cycle.
2. The manifest records the backend name and the label.
3. A PPO checkpoint saved by `ppo_train.py` loads in `evaluate.py`, and the
   episode runs.
4. The comparison video has the frame count of the longest run, and all panels
   use the same colour scale.

## Part 5: report

Update `docs/CHANGES_REPORT.md` and the CLAUDE.md update log, and save the test
output to `docs/test_logs/task08_evaluation_runner.txt`. Then stop. The next task
returns to the physics, with the particle wake (`Wake.jl`) and Wagner's check.
