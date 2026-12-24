# SoRoGym changes report

Kept as CLAUDE.md section 7 asks. Newest session first. Only what was actually done and
run is reported, and every number is copied from the output file named next to it.

---

## Session 2026-12-24 (4): Task 08, evaluation runner and comparison videos (`docs/tasks/TASK_08_evaluation_runner.md`)

Built and checked with the stub and the Julia test backend. **Nothing here interprets a result physically.** Every number
below checks files, frame counts and the pipeline. All tests pass: Julia 259 of 259, Python 46 of 46.
As the task says, work stops here. The next task (the particle wake `Wake.jl` and Wagner's check) was not started.

### Files added or changed

| File | What and why |
| --- | --- |
| `scripts/evaluate.py` | The task's command line, plus `--set` and `--action`. It runs evaluation episodes and writes: <ul><li>`cycles.csv`: episode, cycle, the action, every `CycleResult` field, the reward;</li><li>`substeps.csv`: time, heave, pitch angle, force across the stream, streamwise force, moment about the pivot; only when snapshots are recorded;</li><li>`snapshots_episode_NNNN.npz` (see deviation 1);</li><li>`episode_NNNN.mp4` with `--video` and `vtk_episode_NNNN/` with `--vtk` (Task 07);</li><li>`run_manifest.yaml`.</li></ul>Controllers: <ul><li>`constant`;</li><li>`sine` (the stiffness schedule of Task 07);</li><li>`ppo`: loads the stable-baselines3 checkpoint, deterministic actions; the checkpoint's md5 goes in the manifest.</li></ul>`--design` takes a YAML or JSON file of design keys only. Episode seeds are configuration seed + 1000 + episode, as for the baselines. With the stub, `--video` and `--vtk` stop with "records no snapshots". |
| `python/sorogym/manifest.py` | New: `git_state`, `new_manifest`, `write_manifest`, `finish_manifest`. After `backends/varflexi/studies/common/run_case.py`: <ul><li>run identifier (uuid), `created_utc` and `completed_utc`;</li><li>command and run folder;</li><li>git commit and `dirty_worktree` (`git status --porcelain --untracked-files=no`);</li><li>status "running", then "completed" or "failed" (with the error).</li></ul>The evaluation manifest also records the backend name, the label ("test backend, not physics" or "stub backend, not physics"), `not_physics`, the configuration, the design, the controller, the seeds, the units of the CSV columns, the files written and a summary per episode. |
| `python/sorogym/algorithms/ppo_train.py` | Already saved `ppo_model.zip` and its path in `ppo_train_result.json`. It now also writes `run_manifest.yaml` with the checkpoint path. stable-baselines3 is imported inside `train_ppo`, after `bridge.start_before_torch`, so a Julia backend starts before torch. `main` takes `argv`, for the tests. |
| `python/sorogym/bridge.py` | `start_before_torch(backend_name)`. |
| `python/sorogym/controllers/schedules.py` | New: `ConstantController` and `stiffness_sine_controller`, shared by `animate_episode.py` (changed to use them) and `evaluate.py`. |
| `python/sorogym/visualize/episode_io.py` | New: `save_episode_snapshots` and `load_episode_snapshots` (compressed `.npz`). |
| `python/sorogym/visualize/compare.py` | New: `ComparisonRenderer` for two or three runs, one column each: side view, pitch angle and force across the stream. <ul><li>Shared axis limits and colour scale, from all snapshots of all runs.</li><li>Shared time: each frame shows every run's last snapshot at or before the clock of the longest run, so the video has the longest run's frame count.</li><li>A title per column; one colour bar; the Task 07 watermark.</li></ul> |
| `scripts/compare_episodes.py` | The task's command line, plus `--episode`. Panel titles (run folder, controller with its action, design) come from each run's manifest and `cycles.csv`, wrapped to short lines. It reads the video back and prints a summary. |
| `tests/test_evaluation.py` | Tests 1 to 4 (below). |
| `docs/media/test_stiffness_comparison.mp4`, `studies/test_backend_task08/` | The demonstrations (below). |
| `docs/test_logs/task08_evaluation_runner.txt`, `task08_demonstrations.txt` | Test log and demonstration log. |

### Tests run

Log: `docs/test_logs/task08_evaluation_runner.txt`.
- **Julia:** "SoRoGymSolver | 259 259", exit status 0.
- **Python:** `.venv/bin/python -m pytest -v -rP` gives "46 passed, 16 warnings", exit status 0: 42 earlier tests and 4 new ones.
  The small test runs use 8 sub-steps per cycle and 320 × 192 pixels.

| Test | Result (copied from the log) |
| --- | --- |
| 1 and 2, test backend: `evaluate.py --controller sine --episodes 2 --video --vtk`, 3 cycles | Every file of Part 1 present for both episodes. "cycles.csv rows 6 (expected 6), substeps.csv rows 48 (expected 48)". Video read back with 24 frames; 24 fin files in `vtk_episode_0001`. Manifest: backend `julia_test`, label "test backend, not physics", `not_physics` true, status completed, git commit and dirty flag present. |
| 1 and 2, stub: `--controller constant --design design.json`, 4 cycles | Files exactly `cycles.csv` and `run_manifest.yaml`, as Part 1 says when no snapshots are recorded. `cycles.csv` has 4 rows. Manifest: backend `stub`, label "stub backend, not physics", the design value from the file (joint damping 0.002). `--video` with the stub stops with "records no snapshots". |
| 3: a checkpoint from `ppo_train.main` (64 steps) loads in `evaluate.py --controller ppo --video`, 4 cycles | Training manifest status completed, with the checkpoint `ppo_model.zip`. The evaluation completes: 4 rows in `cycles.csv`, 32 video frames read back. |
| 4: comparison of runs of 2, 3 and 2 cycles | "frames 24, read back 24, longest run 24". All three colour scales are [−0.02705084141408052, 0.02705084141408052]; watermark True. The scales are the same after drawing the last frame, and equal the largest \|strength\| of all runs. A single run is refused. |

`scripts/animate_episode.py` was run again after its controllers moved (section 3 of the log): 16 frames written and
16 read back, exit status 0.

### Demonstrations with the test backend (`docs/test_logs/task08_demonstrations.txt`)

**1. Stiffness comparison.** Three `evaluate.py` runs:
- setup: `--set test_pitch_mode=oscillator cycles_per_episode=8`, constant action `0 0 −1`, `0 0 0` and `0 0 1`;
- that is heave amplitude 0.0125 m, frequency 1.25 Hz, and stiffness 0.002, 0.016 and 0.03 N m per radian, the low,
  middle and high stiffness of `configs/fin_test_animation.yaml`;
- run folders: `studies/test_backend_task08/stiffness_{low,middle,high}`.

Then `compare_episodes.py` made `docs/media/test_stiffness_comparison.mp4`:
- 320 frames written and 320 read back, the longest run 320;
- one colour scale ±0.005736482003605446 in all three panels; watermark True;
- 1,156,609 bytes.

The video was made twice. In the first version (1,129,953 bytes) the long panel titles ran into each other, so they were
wrapped and the video was made again from the same runs. Both are in the log.

**2. PPO pipeline check.**
- **Training:** `.venv/bin/python -m sorogym.algorithms.ppo_train --config configs/fin_test_animation.yaml --output-directory
  studies/test_backend_task08/ppo_training`, with the configuration's 2048 steps (cycles), 256 per update. Exit status 0,
  39.25 seconds. The manifest has status completed, checkpoint `studies/test_backend_task08/ppo_training/ppo_model.zip` and
  2048 total steps.
- **Evaluation:** `scripts/evaluate.py --controller ppo --checkpoint …/ppo_model.zip --episodes 1 --video` into
  `studies/test_backend_task08/ppo_evaluation`. Exit status 0: 6 cycles, 240 video frames written and read back.
- This only checks that a trained policy can be loaded, run and filmed. As the task says, what the policy learned is not
  reported; the return lines were filtered out of the log.

**Sizes.**
- `docs/media/test_stiffness_comparison.mp4`: 1,156,609 bytes.
- `studies/test_backend_task08/`: stiffness runs 1,634,212, 1,640,870 and 1,636,310 bytes; ppo_training 155,246 bytes;
  ppo_evaluation 2,223,977 bytes (`du -sb`). The largest single file is a 1.6 MB `.npz`.
- No file is larger than 5 MB.

### Deviations

1. **`evaluate.py` also writes `snapshots_episode_NNNN.npz`** when snapshots are recorded. The comparison of Part 2 needs
   the particles and the panel corners of finished runs, and `substeps.csv` does not hold them.
2. **The stub backend writes only `cycles.csv` and `run_manifest.yaml`.** It records no snapshots, so it can give no
   `substeps.csv`, video or VTK files (Part 1: "only when snapshots are recorded"). Test 1 checks that for the stub.
3. **The manifest label is the backend's own label.** For the stub it is "stub backend, not physics", not "test
   backend, not physics"; `not_physics` is true for both.
4. **The manifest follows the pattern of `run_case.py`, not the code.** That file prepares VarFlExI's three-file
   configurations, which SoRoGym does not have. `sorogym/manifest.py` keeps its fields: run identifier, times, git
   commit and dirty flag, status.
5. **Run folders are under `studies/test_backend_task08/`, not in a folder named `output`,** because `.gitignore` ignores
   every folder named `output` (Task 06, open issue 1).

### Open issues and decisions for the user

1. Whether to commit `studies/test_backend_task08/` (7.3 MB of test-backend runs) and the media files. No single file is
   above 5 MB; the Task 07 VTK folder is 20 MB in total.
2. The open issues of Tasks 06 and 07 still stand: `.gitignore` and `output/`, the shared depot registry, and the system
   `pvpython`.
3. Next task, not started: the particle wake (`Wake.jl`) and Wagner's check.

---

## Session 2026-12-24 (3): Task 07, animations and ParaView output (`docs/tasks/TASK_07_animation.md`)

Built and checked with the Julia test backend. **Every frame and file is from the test backend, not physics**, and
carries the label. All tests pass: Julia 259 of 259, Python 42 of 42.

### Files added or changed

| File | What and why |
| --- | --- |
| `python/sorogym/envs/fin_env.py` | Constructor argument `record_snapshots=False`. <ul><li>When on, each `step` appends the backend's `snapshots()` to `env.episode_snapshots`, which `reset` clears.</li><li>A backend without `snapshots()` raises "has no snapshots() method" at construction.</li><li>When off, `snapshots()` is never called (test 5).</li><li>`render()` and `RecordVideo` are unchanged (one frame per cycle).</li><li>The Gymnasium factory passes the argument through.</li></ul> |
| `python/sorogym/visualize/__init__.py`, `frames.py` | `EpisodeRenderer`. <ul><li>A first pass over all snapshots fixes the limits and the colour scale.</li><li>Layout: side view (fin as a thick line, pivot marker, faint heave path, particles on `RdBu_r`, red positive), a colour bar, the top view (fin outline and particles), traces of heave, pitch angle, force across the stream and streamwise force with a moving marker, and the title line (time, cycle, heave amplitude, frequency, stiffness).</li><li>A watermark with the label whenever it contains "not physics".</li><li>Matplotlib `Figure` on the Agg canvas; the artists are built once and updated.</li></ul> |
| `python/sorogym/visualize/animate.py` | `write_mp4` (imageio with imageio-ffmpeg, H.264, yuv420p), `write_gif` (reduced by `animation_gif_scale`), `write_episode_video`, and `count_video_frames`, which reads a video back with imageio. Frame rate and size come from the configuration. |
| `julia/SoRoGymSolver/src/Output.jl` | New, CLAUDE.md section 4.1 item 10. Hand-written legacy VTK, ASCII, no new Julia dependency: <ul><li>`write_fin_vtk`: POLYDATA quads, cell data `ring_strength`;</li><li>`write_particles_vtk`: points with one vertex each, point data `strength` and `release_time`;</li><li>`vtk_file_name` (`fin_0000.vtk`, …);</li><li>`write_vtk_series` (ParaView `.vtk.series` with times in seconds) and `write_vtk_readme`;</li><li>`side_view_outline`, the arrays for the Python renderer, now also used by `TestKinematics`.</li></ul> |
| `julia/SoRoGymSolver/src/TestKinematics.jl` | `write_test_cycle_vtk(directory, snapshots, first_index)` writes the files of one cycle; the outline now comes from `Output.side_view_outline`. |
| `julia/SoRoGymSolver/src/SoRoGymSolver.jl` | Includes and exports `Output`, before `TestKinematics`. |
| `julia/SoRoGymSolver/test/test_output.jl`, `test/runtests.jl` | Round-trip tests of the VTK writers with a small reader: counts, exact values, the quad corner order, an empty particle file, the series and the README. Plus the side-view outline. |
| `python/sorogym/backends/julia_test.py` | VTK output. <ul><li>When the configuration it receives has `write_vtk_during_evaluation` true (the environment sets it only in evaluation episodes), every cycle writes its files through `Output.jl` into `vtk_directory` (`set_vtk_directory`), continuing the numbering; then the two `.vtk.series` files and `README.txt`.</li><li>The numbering restarts after `reset`.</li><li>With VTK on and no folder set, `create` raises a clear error.</li><li>`run_cycle` now reads the snapshots through a private `_snapshot_arrays`, so that the environment's calls of `snapshots()` can be counted.</li></ul> |
| `scripts/animate_episode.py` | The task's command line, plus `--set`, `--action` and `--seed`. <ul><li>`constant`: the normalized action, default 0 0 0, the middle of the bounds.</li><li>`sine`: SoftZoo's `PureSinWaveOpenLoop` on the stiffness only, one period over the episode.</li></ul>It runs one evaluation episode with recording on and writes the MP4, and if asked the GIF (`<name>.gif`) and the VTK series (`<folder>/vtk_<name>/`). It reads the video back and prints a summary in YAML. |
| `verification/paraview_reads_vtk/check_series.py` | New: opens a series in ParaView (`pvpython`) and prints the time steps, counts and array ranges that ParaView reads. An extra check, not asked for by the task. |
| `tests/test_animation.py` | Tests 1 to 5 (below), plus two error cases. |
| `docs/media/test_prescribed_pitch.mp4`, `test_oscillator_stiffness.mp4`, `test_gust.mp4`, `vtk_test_prescribed_pitch/` | The media (below). |
| `docs/test_logs/task07_animation.txt`, `task07_media.txt`, `task07_julia_run1_test_literal_error.txt` | Test log, media log and a failed first Julia run (see "Tests run"). |

`requirements.txt` and `pyproject.toml` already pin imageio 2.38.0 and imageio-ffmpeg 0.8.2 (done in Task 06).

### Tests run

Log: `docs/test_logs/task07_animation.txt`.

**Julia.** Command: `julia --project=julia/SoRoGymSolver -e 'using Pkg; Pkg.test()'`. Result: "SoRoGymSolver | 259 259",
exit status 0. `Manifest.toml` md5 is unchanged (22e8d6dafd147af58ff4b744cde84dc2).
- **First run: 257 passed, 2 failed** (log `docs/test_logs/task07_julia_run1_test_literal_error.txt`).
- Both failures were in the new outline test. It wrote the trailing edge as the literal 0.075, while the code computes
  c − x_p = 0.1 − 0.025, so the two differed in the last bit (0.07335231860431113 against 0.07335231860431111).
- The expected value in the test was changed to 0.1 − 0.025; the code was not changed.

**Python.** Command: `.venv/bin/python -m pytest -v -rP`. Result: "42 passed, 16 warnings", exit status 0. That is
32 earlier tests and 10 new ones (`tests/test_animation.py`). Episodes: 8 sub-steps per cycle, 320 × 192 pixels.

| Test | Result (copied from the log) |
| --- | --- |
| 1. One frame size; the video has the expected number of frames | "frame sizes {(192, 320, 3)}, frames 24 (expected 24)"; "frames read back with imageio 24"; GIF 24 frames, 160 × 96 |
| 2. Limits and colour scale the same in the first and last frame | equal. Side view x (−0.04364028497750161, 0.3436402739061129), z (−0.05754494719361615, 0.05754494719361615); colour ±0.037481347421511754. Every panel corner and particle of the episode is inside the limits, and the colour limit is the largest \|strength\|. |
| 3. Watermark | test backend: "watermark True", 0.1046 of the pixels changed by it. Stub label: "watermark True", 0.1030. Fake backend ("fake backend for the watermark test"): "watermark False". |
| 3b. Recording with the stub backend | error "has no snapshots", as specified |
| 4. Each VTK file parses, the counts match the snapshot, and the numbering is continuous | "16 fin files, 16 particle files, expected 16 each". <ul><li>The header, the point, cell and particle counts, the values (exactly) and the names `fin_0000.vtk` to `fin_0015.vtk` match.</li><li>The series has 16 entries; the README has the label.</li></ul> |
| 4b. No VTK files outside evaluation episodes | passed |
| 5. With recording off, `step` does not call `snapshots()` | "recording False: snapshots() called 0 times, 0 cycles kept"; "recording True: snapshots() called 3 times, 3 cycles kept" |

**ParaView check (extra).** The system `pvpython` (`/usr/bin/pvpython`, ParaView 5.13.1) failed in `import paraview.simple`
with "String token collision vtkDGEdge and vtkDGEdge" and hung; Claude stopped those runs. This is a problem of that
installation, not of the files. The check was run with `pvpython` of
`/home/dysco/FLOWUnsteady/ParaView-6.0.0-RC1-MPI-Linux-Python3.12-x86_64`, which `/usr/local/bin/paraview` points to:
- **Fin series:** "240 time steps, first 0.02 second, last 4.8 second", 45 points and 32 cells per step, cell array `ring_strength`.
- **Particle series:** 8 points at the first step and 1408 at the last, point arrays `strength` and `release_time`.
- Log: `docs/test_logs/task07_media.txt`, section 4.

### Media made with the test backend (`docs/test_logs/task07_media.txt`)

All three use `configs/fin_test_animation.yaml`: 1280 × 800 pixels at 20 frames per second, a constant action at the middle
of the bounds (0.0125 m, 1.25 Hz, 0.016 N m per radian) unless stated otherwise, and seed 0.

| File | How | Frames (written / read back) | Size |
| --- | --- | --- | --- |
| `docs/media/test_prescribed_pitch.mp4` | prescribed pitch, constant action, 6 cycles, `--vtk` | 240 / 240 | 1,344,129 bytes |
| `docs/media/test_oscillator_stiffness.mp4` | `--set test_pitch_mode=oscillator`, sine controller on the stiffness, 8 cycles. Stiffness per cycle: 0.016, 0.025899494767189023, 0.03, 0.025899494767189023, 0.016, 0.006100505232810974, 0.002, 0.006100505232810974 N m per radian | 320 / 320 | 1,925,376 bytes |
| `docs/media/test_gust.mp4` | as the first, with a gust: amplitude (0, 0, 0.03) m/s, 0.8 Hz, wavenumber (−25.132741228718345, 0, 0) per metre (−2πf/U∞, so the gust travels downstream with the free stream), phase drawn from the seed 5.735012432197602 radian | 240 / 240 | 1,341,270 bytes |
| `docs/media/vtk_test_prescribed_pitch/` | VTK series of the first case | 240 fin files, 240 particle files, 2 series files, README.txt (483 files) | 20,121,100 bytes in total (the script's sum); `du -sb` 20141580 |

- **No file is larger than 5 MB.** The largest are the MP4 files; a VTK file is at most about 85 kB. The VTK folder
  is 20 MB in total, so the user may not want to commit it.
- No GIF was put in `docs/media`: a 3-cycle GIF at 640 × 400 was 4,349,550 bytes in a trial in the scratchpad, against
  534,255 bytes for the MP4. The GIF path is tested in test 1.
- Wall time: 64.98, 84.82 and 60.55 seconds (rendering at about 0.1 second per frame plus the episode; the first
  includes the VTK files).

### Deviations

1. **The watermark text is the backend's label**, "test backend, not physics" for `julia_test` and "stub backend,
   not physics" for the stub, not always "test backend, not physics". It is shown whenever the label contains
   "not physics", as test 3 asks.
2. **The stub case of test 3 uses test-backend snapshots with the stub's label.** The stub has no `snapshots()`, and Part 1
   says such a backend must raise when recording is on, so stub episodes cannot be recorded.
3. **`.vtk.series` files and a pvpython check were added.** The task asked only for numbered files, which ParaView
   also groups; the series files give ParaView the times in seconds.
4. **Equal scale is computed by hand.** The side and top views use the same metre per pixel along both axes, computed
   from each panel's box. Matplotlib's `adjustable="datalim"` moved the fixed limits and cut the fin out of the side view
   in the first trial frame, so it is not used.
5. **VTK numbering restarts after every `reset`.** A run of several episodes must give each episode its own folder
   (`set_vtk_directory`); Task 08's runner does that.

### Open issues and decisions for the user

1. Commit the 20 MB VTK folder `docs/media/vtk_test_prescribed_pitch/` or not (no single file is above 5 MB).
2. The system ParaView 5.13.1 `pvpython` fails on import (above); the ParaView 6.0 copy works.

---

## Session 2026-12-24 (2): Task 06, Julia bridge and kinematic test backend (`docs/tasks/TASK_06_bridge_test_backend.md`)

**Everything the test backend produces is a test result, not physics.** Every output carries the label
"test backend, not physics". All tests pass: Julia 232 of 232, Python 32 of 32.

### Part 0: CLAUDE.md

The update log records that the user moved the Python bridge forward from the end of section 5 to this
task, for the test backend only. The real fin backend (`julia_fin`) still waits for the coupled step.

### Installation (asked first; the user chose "Separate Julia in .venv")

- **Why a second Julia:**
  - juliacall 0.9.37 needs Julia 1.10.3 or later.
  - Every juliacall release from 0.9.19 on excludes Julia 1.10.1 and 1.10.2.
  - The system Julia (1.10.2, shared with the FLOWUnsteady projects) was not changed.
  - `juliapkg` installed its own Julia 1.10.14 into `.venv/julia_env/pyjuliapkg/install`.
  - `python/sorogym/juliapkg.json` (`{"julia": "~1.10.3"}`) keeps that Julia within 1.10.x.
- **Python packages installed in `.venv`:** juliacall 0.9.37, juliapkg 0.1.27, semver 3.2.1 and tomlkit 0.15.3.
  - pip moved filelock from 4.1.0 to 3.32.7 for juliapkg. `pip check`: "No broken requirements found."
  - imageio 2.38.0 and imageio-ffmpeg 0.8.2 were already installed (through moviepy).
- **One-time Julia setup:**
  - Command: `JULIA_DEPOT_PATH=/home/dysco/.julia:/tmp/dysco/.julia .venv/bin/python -c 'import juliapkg; juliapkg.resolve()'`.
    The home depot is put first, so the packages persist; `/tmp` is cleared at reboot.
  - It updated the General registry in `~/.julia/registries`.
  - It installed PythonCall 0.9.37, CondaPkg 0.2.38, MicroMamba 0.1.15, UnsafePointers 1.0.0, OpenSSL_jll 3.0.20 and their
    dependencies into `~/.julia/packages`.
  - Log: `docs/test_logs/task06_juliacall_setup.txt` (exit status 0). `.venv/julia_env` is 607 MB.
- **Checked afterwards:**
  - `/home/dysco/FLOWUnsteady/Project.toml` and `Manifest.toml` have the same md5 sums as before
    (060882dda9748e1db3519d2cd9ad6997, 59b8093d08d98dd3f8b6288b5a6f8708).
  - `julia --version` is still 1.10.2.
  - `julia/SoRoGymSolver/Manifest.toml` is unchanged by the runs below (md5 22e8d6dafd147af58ff4b744cde84dc2, before and after).
- **Re-install:** `pip install --no-deps -e .` was run again, so that the new package-data entry for
  `juliapkg.json` is registered.

### Files added or changed

| File | What and why |
| --- | --- |
| `CLAUDE.md` | Update-log entries (Part 0 and this task). |
| `python/sorogym/bridge.py` | New. `load_solver()`: <ul><li>starts Julia once per process through juliacall;</li><li>activates `julia/SoRoGymSolver`, found from `REPOSITORY_ROOT` as `configs/` is;</li><li>runs `using SoRoGymSolver` and returns the module.</li></ul>A second call returns the same module. `JuliaBridgeError` names the reason when the project, juliacall or the package cannot be loaded; there is no stub fallback. Also: `to_numpy` (a no-copy view), `start_count`, `load_seconds`, `julia_version`, `active_project`. |
| `julia/SoRoGymSolver/src/TestKinematics.jl` | New. Docstring starts "Test backend, not physics." One call of `run_test_cycle!` advances one cycle in `steps_per_cycle` sub-steps and returns `CycleSnapshots`. Per sub-step: <ul><li>heave h = r h₀ sin ψ, with a smootherstep ramp over `ramp_cycles`;</li><li>pitch prescribed, θ = r θ₀ sin(ψ − φ), or the oscillator I_p θ̈ + c θ̇ + k θ = S_p ḧ cos θ by generalized alpha (Chung–Hulbert, old-state weights, ported from the reference; Newton on θ);</li><li>`Geometry.place`, the steady lattice of Task 05 with the steady test wake and the fin velocity, and `Loads.steady_loads`;</li><li>one particle per strip at its trailing-edge midpoint, strength −ΔΓ of the strip's trailing-edge ring, moved with U∞ only, dropped beyond `test_wake_length_chords` behind the pivot.</li></ul>The snapshots also hold the Kelvin bookkeeping. The disturbance is a test-only copy of the disturbance part of VarFlExI's `freestream.jl` (boundary condition and loads only). |
| `julia/SoRoGymSolver/src/SoRoGymSolver.jl` | Includes and exports `TestKinematics`, marked in the docstring as the test backend, which nothing else depends on. |
| `julia/SoRoGymSolver/test/test_test_kinematics.jl`, `test/runtests.jl` | New Julia tests (below), added to the test run. They print with `println`, so the test target still has only `Test`. |
| `python/sorogym/backends/julia_test.py` | New. `JuliaTestBackend` follows the `SolverBackend` protocol. <ul><li>`run_cycle` returns the cycle summary.</li><li>`snapshots()` returns the last cycle as NumPy views, sub-step first.</li><li>`state_arrays()` returns the last snapshot in the renderer's format, with the label.</li><li>`place()` is for the tests; `cycle_wall_seconds` records the wall time of each cycle.</li></ul>`cycle_result_from_snapshots` computes: <ul><li>thrust = −mean streamwise force;</li><li>input power = mean F_h ḣ, with F_h = m ḧ − S_p(θ̈ cos θ − θ̇² sin θ) − F_z;</li><li>pitch amplitude and lag from the first discrete Fourier harmonic;</li><li>mean pivot moment;</li><li>energy residual NaN;</li><li>unstable if a value is not finite or \|θ\| ≥ π/2.</li></ul>`write_vtk_during_evaluation` only logs a warning (VTK comes in Task 07). |
| `python/sorogym/backends/__init__.py` | `make_backend("julia_test")`. |
| `python/sorogym/algorithms/common.py` | `backend_label` and `warn_if_stub` also know `julia_test` ("test backend, not physics"). |
| `python/sorogym/envs/fin_env.py` | `info["cycle_result"]` gives a not-a-number value as None (`_info_values`). See deviation 6. |
| `python/sorogym/config.py` | Backend `julia_test`. New keys (nullable): `fluid_density`, `lattice_chordwise_panels`, `lattice_spanwise_panels`, `steps_per_cycle`, `ramp_cycles`, `generalized_alpha_spectral_radius`, `test_pitch_mode`, `test_pitch_amplitude`, `test_pitch_phase_lag`, `test_wake_length_chords`. Animation keys (Task 07): `animation_frames_per_second`, `animation_width_pixels`, `animation_height_pixels`, `animation_gif_scale`. Plus `JULIA_TEST_KEYS`. The loader stays strict. |
| `configs/fin_base.yaml` | The new keys appended. The numerical and test-only values are null; the animation values are 20 frames per second, 1280 × 800 pixels, GIF scale 0.5 ("SoRoGym choice"). Its physical values stay null (see deviation 1). |
| `configs/fin_test_animation.yaml` | New. Every key, every value marked `# test value for animations, not from data`: <ul><li>backend `julia_test`;</li><li>chord 0.1 m, span 0.3 m, pivot at the leading edge, mass 0.05 kg, S_p = m c/2, I_p = m c²/3;</li><li>joint damping 1e-3 N m s per radian, stiffness 0.002 to 0.03 N m per radian;</li><li>U∞ 0.2 m/s, ρ 1000 kg/m³, heave 0.005 to 0.02 m, frequency 0.5 to 2 Hz;</li><li>N_c 4, N_s 8, 40 sub-steps per cycle, 2 ramp cycles;</li><li>prescribed pitch θ₀ 0.3 rad, φ π/2;</li><li>test wake 8 chords, ρ∞ 0.9;</li><li>gust off.</li></ul>The damping and the heave maximum were chosen so the oscillator mode stays below about 1 radian at resonance (with 1e-4, a hand estimate gave about 10 radians). |
| `python/sorogym/juliapkg.json` | New: the Julia version limit for juliacall. |
| `pyproject.toml`, `requirements.txt` | Pinned juliacall 0.9.37, juliapkg 0.1.27, imageio 2.38.0 and imageio-ffmpeg 0.8.2. `juliapkg.json` is declared as package data. `requirements.txt` gives the setup command. |
| `tests/test_julia_test_backend.py` | New Python tests (below). |
| `tests/conftest.py` | Imports juliacall before anything imports torch. juliacall had warned that "torch was imported before juliacall. This may cause a segfault." The warning is gone in the final run. |
| `scripts/measure_test_backend_wall_time.py` | New. Measures the wall time per cycle of the backend alone. |
| `docs/tasks/TASK_06_bridge_test_backend.md`, `TASK_07_animation.md`, `TASK_08_evaluation_runner.md` | The task files, copied unchanged. |
| `docs/test_logs/task06_bridge_test_backend.txt`, `task06_wall_time.txt`, `task06_juliacall_setup.txt` | Test log, wall time and setup log. |

### Tests run

Log: `docs/test_logs/task06_bridge_test_backend.txt`. Every threshold was set before the first run.

**Julia.** Command: `julia --project=julia/SoRoGymSolver -e 'using Pkg; Pkg.test()'` (system Julia 1.10.2).
Result: "SoRoGymSolver | 232 232", exit status 0. The new file adds these checks:

| Check | Threshold | Result (copied from the log) |
| --- | --- | --- |
| Ramp and kinematics against central differences | relative 1e-6 | 5.894732e-8 |
| Test 2: snapshot panel corners against `Geometry.place` | exact | 0.0 metre in both modes |
| Test 3: Kelvin bookkeeping, 5 cycles with a gust and a 2-chord test wake (so particles are dropped) | 1e-12 relative to the released strength | prescribed 5.393777e-16, dropped strength −0.2940537; oscillator 4.910624e-16, dropped strength −0.2601658 |
| Particles released at the trailing-edge midpoint, moved by U∞ Δt along x only | 1e-15 | passed |
| Test 4: prescribed pitch after the 2-cycle ramp, largest sample, at least θ₀ cos(π/S) | — | 16 steps per cycle: 0.2989067, bound 0.2942356; 64 steps: 0.2997797, bound 0.2996386; 40 steps (φ = π/2): 0.3 |
| Test 4: phase of the sampled peaks | within 2π/S | 0.08539816 (bound 0.3926991); −0.03832982 (bound 0.09817477); 0.0 (bound 0.1570796) |
| Test 4: first discrete Fourier harmonic | 1e-9 | amplitude errors ±5.6e-17, phase errors at most 8.9e-16 |
| Test 5: oscillator, c = 0, heave off, θ(0) = 0.1, ρ∞ = 0.9 | observed order ≥ 1.8 between the two finest pairs | see the table below |
| Test 5: the same with ρ∞ = 1 | relative 1e-10 | 3.388132e-16 |

Test 5 energy errors (k = 0.016 N m per radian, f = 1 Hz, relative energy error after 4 cycles):

| Steps per cycle | ω Δt | Relative energy error | Observed order |
| --- | --- | --- | --- |
| 20 | 0.489893 | 0.0009875187 | — |
| 40 | 0.2449465 | 0.0003124437 | 1.660212 |
| 80 | 0.1224733 | 7.648417e-5 | 2.030363 |
| 160 | 0.06123663 | 1.831755e-5 | 2.061935 |
| 320 | 0.03061832 | 4.445144e-6 | 2.042925 |

The energy error falls as the time step squared.

**Python.** Command: `.venv/bin/python -m pytest -v -rP`. Result: "32 passed, 16 warnings", exit status 0.
That is the 19 earlier tests and 13 new ones. The 16 warnings are the earlier ones: Gymnasium on the
unbounded observation space, and the stub's VTK message.

| Test | Result (copied from the log) |
| --- | --- |
| Test 1: the bridge loads, and a second call reuses it | Julia 1.10.14, active project `julia/SoRoGymSolver/Project.toml`; "first load 0.161 second, second call 0.000000 second, loads in this process 1". The first load is short because conftest had already started Julia. |
| Clear error without the package (in a new process) | "JuliaBridgeError: the Julia project of the solver was not found: /nonexistent/SoRoGymSolver/Project.toml does not exist" |
| Backend registered and labelled | passed |
| Test 2: placement through the bridge | 0.0 metre in both modes |
| Test 3: Kelvin, recomputed in Python from the ring strengths and the particle arrays | prescribed 1.802e-16, oscillator 1.219e-16 (relative); dropped strengths −2.940537e-01 and −2.601658e-01 |
| Test 4: through `CycleResult` (`cycle_result_from_snapshots`) | cycles 3 and 4: pitch amplitude 0.300000000000, phase lag 1.570796326795 (φ = π/2) and 0.700000000000 (φ = 0.7) |
| Test 6: `FinEnv` with `julia_test`, Gymnasium `check_env` (render off and `rgb_array`) and stable-baselines3 `check_env`, both pitch modes | 4 of 4 passed (after the change of deviation 6) |

**First Python run:** 4 failed, 9 passed. All four failures were "Deterministic step info are not equivalent for the
same seed and action". The cause was the NaN energy residual in `info` (NaN ≠ NaN), fixed by deviation 6.

### Wall time per cycle (test 6 values)

Command: `.venv/bin/python scripts/measure_test_backend_wall_time.py --config configs/fin_test_animation.yaml --cycles 30 --output docs/test_logs/task06_wall_time.txt`.

Setup: the backend alone, 4 × 8 panels, 40 sub-steps per cycle, the middle action (0.0125 m, 1.25 Hz,
0.016 N m per radian). Machine: x86_64, 12 logical processors.

- Start of Julia: 1.155 second. Activation and `using SoRoGymSolver`: 0.182 second.
- **Prescribed:**
  - first cycle (with compilation): 2003.51 millisecond;
  - cycles 2 to 30: mean 15.89, median 10.04, smallest 8.15, largest 82.92 millisecond per cycle.
- **Oscillator:**
  - first cycle: 7.30 millisecond, because it was already compiled by the prescribed run;
  - cycles 2 to 30: mean 14.91, median 9.79, smallest 8.12, largest 81.05 millisecond per cycle.
- 1408 particles in the last snapshot.

### Deviations

1. **`configs/fin_base.yaml` gained the new keys.** The task says to leave it as it is. But the loader is strict
   (every key in every file), so the new keys had to be added there. Its physical values are still null. The new
   numerical and test-only values are null too. Only the four animation values are set ("SoRoGym choice").
2. **The heave phase restarts every cycle,** ψ = 2πf(t − t₀). For a constant frequency this equals the task's
   h₀ sin(2πft). When the action changes the frequency, it keeps h continuous at the cycle boundary; ḣ and ḧ jump there.
3. **Oscillator mode recomputes θ̈ at the start of every cycle** from the fin equation, because the stiffness and the heave
   may change between cycles. The forcing S_p ḧ cos θ is evaluated at the α_f-stage time and angle.
4. **No tendon work in the input power.** It is the mean of F_h ḣ only, as the task says; the tendon work ½ Δk θ² of
   a stiffness change between cycles is not added. The phase lag is reported as 0 when the heave or the pitch is
   zero, where it is undefined.
5. **The three functions that CLAUDE.md section 4.2 lists for `bridge.py`** (`create_simulation`, `run_cycle`,
   `state_arrays`) are the `create`, `run_cycle` and `state_arrays` methods of each backend, as Task 02 set up.
   `bridge.py` only loads Julia and converts arrays.
6. **`FinEnv` (Task 02 code) changed.** `info["cycle_result"]` now gives NaN as None.
   - Why: the task wants both `energy_residual = NaN` and a passing `check_env`, and Gymnasium's determinism check
     compares `info`, where NaN ≠ NaN. None also writes as valid JSON.
   - `CycleResult.energy_residual` itself stays NaN.
7. **Where the tests are:**
   - Test 5 is a Julia test only.
   - Tests 2 to 4 are in both Julia and Python.
   - The Julia tests run on the system Julia 1.10.2; the Python tests run on juliacall's Julia 1.10.14.
8. **conftest imports juliacall,** so Julia starts once in every pytest session, including runs that only use the stub.

### Open issues and decisions for the user

1. **`.gitignore` line 25 (`output`) ignores every folder named `output`.** So
   `verification/steady_lift_slope/output/` (Task 05's results) is not in the commits; `git check-ignore -v`
   shows it. To keep the verification outputs, use `git add -f`, or add an exception such as `!verification/**/output/`.
   The user decides.
2. **The registry update in `~/.julia` applies to the whole shared depot.** No existing Manifest changed (checked above). But
   a later `Pkg.add` or `Pkg.update` in another project will now see newer package versions.
3. **The compile caches are in `/tmp/dysco/.julia`, the first depot.** They go at reboot, and the first start after a
   reboot recompiles; that time was not measured.
4. **Scripts that use `julia_test` together with stable-baselines3** must import juliacall before torch, as
   conftest does. This will be done in the Task 08 scripts.

---

## Session 2026-12-24 (1): Task 05 closed with condition (c′), the lifting-line comparison

Task 06 asks for Task 05 to be closed first, by "the lifting-line comparison, condition (c′)". No file
defined (c′), so Claude asked. The user chose "Claude defines (c′)". Condition (c) stays recorded as **failed**.

**Definition (set before the run):** at each aspect ratio of check 2 (4, 8, 16, 32, 64, the same lattices
and the values in `output/lift_slope.csv`), compare the lattice lift slope with Prandtl's lifting-line
lift slope of the same flat rectangular wing.
- The lifting line is solved by Glauert's method: odd sine terms, collocation at φ_k = kπ/(2N), 2-D lift slope 2π.
- (c′) passes if the magnitude of the relative difference falls monotonically as the aspect ratio grows,
  because lifting-line theory is the high-aspect-ratio limit of the lifting surface.

| File | What and why |
| --- | --- |
| `verification/steady_lift_slope/run_lifting_line.jl` | New: the lifting-line solution (50, 100, 200 and 400 terms) and the comparison. |
| `verification/steady_lift_slope/output/lifting_line_comparison.csv`, `lifting_line_summary.txt`, `lifting_line_log.txt` | Its output. |

Command: `julia --project=julia/SoRoGymSolver verification/steady_lift_slope/run_lifting_line.jl`.
Numbers copied from `output/lifting_line_log.txt`:

| Aspect ratio | Lattice lift slope | Lifting line, 400 terms | Relative difference |
| --- | --- | --- | --- |
| 4 | 3.6900024538 | 4.0283867306 | −8.399995e-02 |
| 8 | 4.6290241141 | 4.8377040113 | −4.313614e-02 |
| 16 | 5.2929110950 | 5.4074236102 | −2.117691e-02 |
| 32 | 5.7118344940 | 5.7718601558 | −1.039971e-02 |
| 64 | 5.9607315942 | 5.9918846242 | −5.199204e-03 |

- The magnitude falls monotonically with aspect ratio: **true. Verdict: PASS.** The difference roughly
  halves each time the aspect ratio doubles.
- The largest relative change of the lifting-line value from 200 to 400 terms is 8.035879316073063e-10,
  so the reference is converged far below the differences.
- The lattice values are below the lifting line at every aspect ratio.

Task 05 is closed: (c′) passed, and (c) remains failed as reported in the session below.

---

## Session 2026-12-23 (4): Task 05, vortex lattice and steady loads (`docs/tasks/TASK_05_lattice_steady.md`)

**Verification check 2 (lift slope) FAILED its third pass condition. Work stopped there,
as the task says, without tuning.** Then the user chose "run the refinement study first", and
it was run (test 3, below). Neither check 2's limit nor its lattice was changed.
`Wake.jl` was not started.

### Part 0: answers to the questions of Task 04 (user's decisions)

1. **CLAUDE.md section 1** reworded as given: "at a pivot a distance x_p behind its leading
   edge (x_p = 0 is a leading-edge pivot)".
2. **`julia/SoRoGymSolver/Manifest.toml` stays committed.** Checked: it is tracked (`git ls-files`)
   and not ignored (`git check-ignore` finds no rule). Nothing else was needed.

### Files added or changed

| File | What and why |
| --- | --- |
| `CLAUDE.md` | Section 1 reworded (Part 0); update-log entry. |
| `julia/SoRoGymSolver/src/Lattice.jl` | New, module `VortexLattice`. (`Geometry` already exports a type `Lattice`, hence the module name.) Contents: <ul><li>the regularized segment kernel `segment_velocity` (Katz and Plotkin eq. 10.115, with \|r1 × r2\|² → \|r1 × r2\|² + δ²\|r0\|²; `cutoff_radius` δ defaults to `DEFAULT_CUTOFF_RADIUS` = 1e-8 m; sign convention documented);</li><li>`ring_velocity`, `induced_velocity` and `ring_corner_array`;</li><li>`SteadyTestWake` and `wake_ring_nodes`: one ring per strip from the last ring row, 1000 chords along +x, marked as the steady test wake that the Wake task replaces;</li><li>`SegmentSystem`, `segment_system` and `net_segment_strengths`: the distinct segments with the rings that share them;</li><li>`segments_velocity`;</li><li>`influence_matrix` (built segment by segment, with the steady wake tied to the last row);</li><li>`right_hand_side` r = −(u∞ + u_given − v_fin)·n, and `solve_ring_strengths` (dense LU).</li></ul> |
| `julia/SoRoGymSolver/src/Loads.jl` | New, module `Loads`, steady part only: `steady_loads` computes the Kutta–Joukowski force ρ g (u_rel × l) on every bound segment. u_rel is the free stream, plus a given velocity, plus all segments except the segment itself, minus the fin velocity at the midpoint. It returns the total force, the moment about the pivot line (y component, positive nose up) and the force across the stream (z). No unsteady term. |
| `julia/SoRoGymSolver/src/Geometry.jl` | Added `body_point_velocity` (the rigid-body velocity of any body point), so the loads can take the fin velocity at segment midpoints. `surface_velocity` now calls it, with the same formula. All 81 Geometry checks pass again in the run below. |
| `julia/SoRoGymSolver/src/SoRoGymSolver.jl` | Includes and exports the two new modules. |
| `julia/SoRoGymSolver/test/test_lattice.jl` | Lattice unit tests: <ul><li>kernel sign and size against the exact finite segment and the infinite line;</li><li>points on the line, at an end point, and one cutoff radius away;</li><li>a square ring against its exact centre velocity;</li><li>`induced_velocity` against the sum of `ring_velocity`;</li><li>wake geometry and net segment strengths;</li><li>the influence matrix against a ring-by-ring sum;</li><li>the right-hand side, and the solved no-through-flow condition on a moving fin.</li></ul> |
| `julia/SoRoGymSolver/test/test_loads_steady.jl` | Task 05 tests 1, 4, 5 and 6, a sign test, and a coarse version of test 2. |
| `julia/SoRoGymSolver/test/steady_plate.jl` | Helper used by the tests and the studies. `steady_flat_plate` solves the steady plate. `centre_of_pressure_fraction` gives s' = −M/(F·n) from the pivot. `pressure_normal_force` sums ρ U (Γ_ij − Γ_(i−1)j) Δy_j. |
| `julia/SoRoGymSolver/test/runtests.jl` | Adds the two new test files. |
| `verification/steady_lift_slope/run_lift_slope.jl` | Check 2 study (run, see below). |
| `verification/steady_lift_slope/run_refinement.jl`, `analyze_refinement.py` | Test 3 study, using `verification/convergence.py` for the orders. Run after the user's decision (see below). |
| `verification/steady_lift_slope/output/lift_slope.csv`, `lift_slope_summary.txt` | Output of the check 2 study. |
| `verification/steady_lift_slope/output/refinement.csv`, `refinement_log.txt`, `refinement_orders.csv`, `refinement_orders.txt`, `refinement_{both,chordwise,spanwise}.png/.pdf` | Output of the test 3 study. The dashed line in the plots is a reference slope of 1, not an expected order. |
| `docs/tasks/TASK_05_lattice_steady.md` | The task file, copied unchanged. |
| `docs/test_logs/task05_lattice_steady.txt` | Final unit-test run. Earlier runs are kept in `task05_lattice_steady_run1_test_indexing_error.txt` and `task05_lattice_steady_run2_before_test6_change.txt`. |

### Unit tests run

Command: `julia --project=julia/SoRoGymSolver -e 'using Pkg; Pkg.test()'`. The pass thresholds were set before the first run.

| Run | Log | Result |
| --- | --- | --- |
| 1 | `task05_lattice_steady_run1_test_indexing_error.txt` | 175 passed, 1 errored. The error was in the test code: it indexed the 3 × N_c × N_s array `given` with one column index (`BoundsError`). The fix was `reshape(given, 3, :)[:, k]`; no solver code changed. |
| 2 | `task05_lattice_steady_run2_before_test6_change.txt` | 177 passed of 177. |
| 3 (final) | `task05_lattice_steady.txt` | **177 passed of 177, 20.9 s**, exit status 0. |

Between runs 2 and 3, test 6 was changed to compare the Kutta–Joukowski lift with the pressure-jump
normal force itself, as the task words it. Run 2 had compared it with that force times cos(angle of attack),
a factor Claude had added. The threshold (1 %) is the same, and both versions passed. Both numbers are printed now.

Numbers copied from `docs/test_logs/task05_lattice_steady.txt`:

| Test | Result |
| --- | --- |
| Kernel | velocity behind a +y segment −0.9098282519565513, exact −0.909828251956552, relative error 8.541789239522559e-16; at one cutoff radius (1e-8 m) from the segment: 7.957747154594765e6 m/s (finite) |
| Square ring | centre velocity −2.250790790392759, exact −2.2507907903927653 |
| Influence matrix | largest difference from the ring-by-ring sum, relative to the largest entry: 1.2278831620135504e-16 |
| No-through-flow (moving fin) | largest normal velocity relative to the fin at a control point: 6.106226635438361e-16 m/s |
| 1. Symmetry, linearity (aspect ratio 8, 6 × 32) | lift coefficient at 0°: 0.0 (all ring strengths 0.0). At 2°: spanwise asymmetry of the ring strengths 5.954551344391279e-16, of the strip loads 4.466123712203929e-16. Lift coefficient 0.08153837540738278 at 1°, 0.16305220948662594 at 2°, ratio 1.999699021129413 (threshold: within 1 % of 2) |
| 2 (coarse, N_c = 4, N_s = 4 AR) | lift slope 3.7643160219112484 / 4.670273643514785 / 5.314473262987547 per radian at aspect ratio 4 / 8 / 16; elliptic 4.1887902047863905 / 5.026548245743669 / 5.585053606381854 |
| 4. Cutoff | cutoff divided by 10: relative change of the lift 2.383151138167663e-15 (threshold 1e-6) |
| 5. Centre of pressure (aspect ratio 32, 8 × 128, 2°) | 0.2483547383376234 of the chord (threshold: within 0.02 of 0.25) |
| 6. Kutta–Joukowski against pressure jumps (aspect ratio 16, 2°) | 4 × 32: lift 1.4956041480912996 N, normal force 1.4956517072425568 N, relative difference 3.1798279657558595e-5. 8 × 64: 1.4842458494182609 N, 1.4842950933247578 N, 3.317662823142596e-5 (threshold 1 %). Against the normal force times cos(angle): 0.0005777266367041225 and 0.0005763474479657921 |

The test 6 difference does not fall from 4 × 32 to 8 × 64 (3.18e-5 to 3.32e-5). It stays far
below the threshold, but "falls with refinement" was not shown.

### Verification check 2: lift slope, FAILED condition (c)

Command: `julia --project=julia/SoRoGymSolver verification/steady_lift_slope/run_lift_slope.jl`.
Set before the run:
- Flat plate at 2°, 8 uniform chordwise panels and 8 × AR spanwise panels (square panels).
- Pass conditions (a), (b) and (c) as in the script header.
- For (c), 1/(lift slope) = a + b/AR is fitted by least squares to aspect ratios 16, 32 and 64,
  and the result must be within 1 % of 2π.

Copied from `verification/steady_lift_slope/output/lift_slope.csv` and `lift_slope_summary.txt`:

| Aspect ratio | Panels | Lift coefficient | Lift slope (per radian) | Elliptic wing 2π AR/(AR+2) | Ratio |
| --- | --- | --- | --- | --- | --- |
| 4 | 8 × 32 | 1.288053844511e-01 | 3.690002453804 | 4.188790204786 | 0.8809231958163 |
| 8 | 8 × 64 | 1.615834238905e-01 | 4.629024114099 | 5.026548245744 | 0.9209150868131 |
| 16 | 8 × 128 | 1.847574512467e-01 | 5.292911095015 | 5.585053606382 | 0.9476920846322 |
| 32 | 8 × 256 | 1.993806364992e-01 | 5.711834494019 | 5.913586171463 | 0.9658833622113 |
| 64 | 8 × 512 | 2.080687842936e-01 | 5.960731594220 | 6.092785752417 | 0.9783261444661 |

- (a) the lift slope increases with aspect ratio: **true**.
- (b) it is below the elliptic-wing value at every aspect ratio: **true**.
- (c) fit to aspect ratios 16, 32 and 64: a = 0.16083621844519566, b = 0.4504048864798417. Lift slope at
  infinite aspect ratio **6.21750504747627 per radian**, against 2π = 6.283185307179586: relative
  error **−0.010453337995342189** (−1.05 %). Within 1 %: **false**. The fit to all five aspect ratios,
  for comparison only, gives 6.203284630327121 (−0.012716587677457994).
- **Verdict: FAIL**, by 0.05 percentage points beyond the 1 % limit Claude set. The extrapolated value is
  below 2π. The task asks that the slope "tends to 2π"; the 1 % limit is Claude's choice, made before the run.

Possible causes. Only the first was examined (by the refinement study, after the user's decision).
1. Spanwise resolution: the panels are uniform, so the tips are not refined. Test 3 shows that at aspect
   ratio 16 spanwise refinement *lowers* the lift slope, so this does not explain a value below 2π.
   Its effect on the extrapolation across aspect ratios was not measured.
2. The lifting-line form 1/a = 1/a₀ + (1 + τ)/(π AR) assumes a constant τ, but τ of a rectangular
   wing changes with aspect ratio. The fit to all five points lands further from 2π than the fit to the
   three largest, which suggests the extrapolation form matters.
3. The finite length of the steady test wake (1000 chords).

### Test 3: lattice refinement at aspect ratio 16 (run after the user's decision)

The user answered "Run refinement first" when asked after check 2 failed. Commands:

```bash
julia --project=julia/SoRoGymSolver verification/steady_lift_slope/run_refinement.jl
.venv/bin/python verification/steady_lift_slope/analyze_refinement.py
```

Flat plate at 2°, aspect ratio 16, uniform panels, steady test wake. The error measure is the change
of the lift slope to the next finer level, because the finite plate has no exact value. Orders come from
`convergence.observed_orders`. Copied from `output/refinement_log.txt` and `output/refinement_orders.txt`:

| Series | Panels (N_c × N_s) | Lift slope (per radian) | Centre of pressure (fraction of chord) |
| --- | --- | --- | --- |
| both | 2 × 16 / 4 × 32 / 8 × 64 / 16 × 128 / 32 × 256 | 5.424666955129 / 5.355737844243 / 5.315063933217 / 5.293076905834 / 5.281666316506 | 0.2479165026 / 0.2469086592 / 0.2465322147 / 0.2464125287 / 0.2463760181 |
| chordwise (N_s = 128) | N_c = 2 / 4 / 8 / 16 / 32 | 5.289438709702 / 5.292222802026 / 5.292911095015 / 5.293076905834 / 5.293124823110 | 0.2473631147 / 0.2466432302 / 0.2464571820 / 0.2464125287 / 0.2464026915 |
| spanwise (N_c = 8) | N_s = 16 / 32 / 64 / 128 / 256 | 5.426137774939 / 5.356183014468 / 5.315063933217 / 5.292911095015 / 5.281439673522 | 0.2473172162 / 0.2467640187 / 0.2465322147 / 0.2464571820 / 0.2464353293 |

| Series | Lift slope: changes to the next level | Pairwise orders | Least-squares slope | Centre of pressure: pairwise orders |
| --- | --- | --- | --- | --- |
| both | 6.8929e-02, 4.0674e-02, 2.1987e-02, 1.1411e-02 | 0.761, 0.887, 0.946 | 0.867 | 1.421, 1.653, 1.713 |
| chordwise | 2.7841e-03, 6.8829e-04, 1.6581e-04, 4.7917e-05 | 2.016, 2.053, 1.791 | 1.964 | 1.952, 2.059, 2.182 |
| spanwise | 6.9955e-02, 4.1119e-02, 2.2153e-02, 1.1471e-02 | 0.767, 0.892, 0.949 | 0.872 | 1.255, 1.627, 1.780 |

What this shows:
- In N_s the lift slope converges at an order that rises towards 1, and in N_c at about 2. The
  spanwise error dominates: the "both" series follows the "spanwise" series.
- **Spanwise refinement lowers the lift slope** (5.4261 → 5.2814 per radian from N_s = 16 to 256).
  The check 2 lattice at aspect ratio 16 (8 × 128) is not converged in N_s. Its lift slope there,
  5.292911095015, is the "spanwise" series' 8 × 128 value. Refining it lowers the value.
- So a finer spanwise lattice alone would not bring the check 2 extrapolation up towards 2π, at least
  not at aspect ratio 16. How the spanwise error changes with aspect ratio was **not measured**, so its
  effect on the extrapolated value is not known.
- The centre of pressure converges to about 0.2464 of the chord at aspect ratio 16, within 0.004 of the quarter chord.

### Checks not run, and why

- Check 2 was not repeated with another lattice, other aspect ratios or another extrapolation form.
  That waits for the user's decision.
- The Python suite was not rerun, because no Python file changed.

### Deviations from Task 05 or CLAUDE.md, and why

1. **Module name `VortexLattice`** in `Lattice.jl` (the name `Lattice` is the Geometry type).
2. **`Geometry.jl` gained `body_point_velocity`.** The loads need the fin velocity at segment
   midpoints, and `surface_velocity` gives it only at the control points.
3. **Pass thresholds are Claude's** where the task gives none:
   - linearity: within 1 % of 2;
   - cutoff: 1e-6;
   - centre of pressure: within 0.02 of 0.25;
   - test 6: 1 %;
   - check 2 (c): 1 %.

   All were set before the first run.
4. **The influence matrix is built segment by segment**, not ring by ring: each distinct segment
   is evaluated once per control point. The test checks it against the ring-by-ring sum (relative
   difference 1.2e-16).
5. A coarse version of check 2 is also in the unit tests.

### Open issues and decisions for the user

1. **Check 2 failed condition (c), at −1.05 % against a 1 % limit**, and the refinement study is now
   done. Remaining options, none of them taken yet:
   - repeat check 2 at the same panel size with larger aspect ratios (for example up to 256), so the
     extrapolation is shorter;
   - repeat it with a finer spanwise lattice at every aspect ratio, to see how the spanwise error
     enters the extrapolated value;
   - try another extrapolation form;
   - accept the result and change the limit.

   Each changes the study after the failure, so the report would record it as your decision. Claude will
   not change the limit or the lattice without that decision.
2. Physical values: still `null`.

---

## Session 2026-12-23 (3): Task 04, Julia package and the geometry module (`docs/tasks/TASK_04_julia_geometry.md`)

Only the package skeleton and `Geometry.jl` with its tests were written. `Lattice.jl` was not started.

### Part 0: answers to the open questions of Task 03 (user's decisions)

1. **Theory document updated** by the user. Checked: `docs/theory/sorogym_theory_tunable_stiffness_fin.md`
   now has the paragraph starting "All parts of the solver use one frame" (line 23), and 193 lines
   instead of 189. Its git diff shows the five changes the task lists:
   - the pivot is at a distance x_p behind the leading edge;
   - the frame paragraph;
   - "negative for points ahead of it" in "Fin dynamics";
   - the gust-model paragraph;
   - the Zhong 2021 validation row and paragraph.

   At the first check the file was still the old version. Claude asked, and the user replaced it.
   Claude did not edit it.
2. **Gust axis mapping: intended, kept.** Each component varies along an axis across itself,
   which keeps the gust divergence-free. The open question is **closed**. When `Disturbance.jl`
   is written, one test that the divergence of the gust is zero is to be added, besides the
   comparison against the Julia original (Task 03).
3. **Physical values stay `null`** until the user has Zhong 2021's supplementary materials.
   Tasks 04 to 09 use their own test geometries.
4. **Julia project approved.**

### Files added

| File | What and why |
| --- | --- |
| `julia/SoRoGymSolver/Project.toml` | Package `SoRoGymSolver`, uuid `440c4627-120e-42d5-bdcc-86cd3eeafd69`, version 0.1.0. `[compat] julia = "1.10.2"` (the installed version). Dependency `LinearAlgebra` only; `Test` as the test target. FLOWVPM is added in the Wake task. |
| `julia/SoRoGymSolver/src/SoRoGymSolver.jl` | Module file: includes `Geometry.jl` and re-exports its names. |
| `julia/SoRoGymSolver/src/Geometry.jl` | Module `Geometry`. `FinPlanform(chord, span, pivot_position)` (rectangular; checks chord > 0, span > 0, 0 ≤ pivot_position ≤ chord, all finite); `chordwise_positions` (`:uniform`, or `:cosine`: s_k = (c/2)(1 − cos(π k/N_c))); `Lattice(planform, n_chordwise, n_spanwise; chordwise_spacing = :uniform)` with panel corners, ring corners, control points, normals and areas in the body frame; `pitch_rotation(θ)` (rotation by θ about +y); `body_to_world`; `place(lattice, h, θ) -> PlacedLattice`; `surface_velocity(lattice, h, θ, ḣ, θ̇)`; `ring_corners(nodes, i, j)`. |
| `julia/SoRoGymSolver/test/runtests.jl` | Runs `test_geometry.jl`. |
| `julia/SoRoGymSolver/test/test_geometry.jl` | The 7 tests of Task 04 Part 3. Each prints the numbers it checks. Test geometry: chord 0.08 m, span 0.2 m, pivot 0.024 m (test values, not Zhong 2021). |
| `julia/SoRoGymSolver/Manifest.toml` | Written by `Pkg.test()` (standard libraries only). Not written by hand. |
| `docs/tasks/TASK_04_julia_geometry.md` | The task file, copied unchanged from the file the user sent. |
| `docs/test_logs/task04_julia_geometry.txt` | Output of the test run below. |

Choices in `Geometry.jl` that the task leaves open:
- Body-frame points are stored by x = s − x_p (distance behind the pivot) with z = 0, so the
  body-frame lattice is the placed lattice at θ = 0, h = 0 (test 1). The chordwise coordinate s
  is kept in `panel_chordwise_positions` and `ring_chordwise_positions`.
- Arrays are 3 × N_c(+1) × N_s(+1), with i = 1 the leading-edge row. The ring corners are shared
  between neighbouring rings: row i + 1 of `ring_nodes` is the back segment of ring i and the front of ring i + 1.
- Ring corner order in `ring_corners`: front at y_j, front at y_{j+1}, back at y_{j+1}, back at y_j.
  The front segment runs along +y in the body frame. The sign convention for Γ is left to `Lattice.jl`.
- Spanwise spacing is uniform; only the chordwise spacing is selectable.

### Julia version and how to run the tests

- Julia **1.10.2** (`/usr/local/bin/julia`), the version recorded in `/home/dysco/FLOWUnsteady/Manifest.toml`
  (`julia_version = "1.10.2"`). `JULIA_DEPOT_PATH=/tmp/dysco/.julia:/home/dysco/.julia`.
- From the repository root:

  ```bash
  julia --project=julia/SoRoGymSolver -e 'using Pkg; Pkg.test()'
  ```

### Tests run

Command as above, output file `docs/test_logs/task04_julia_geometry.txt`. Result copied from it:
**81 passed of 81, in 7.3 s**, "Testing SoRoGymSolver tests passed", exit status 0. The numbers
printed by the tests, copied from the same file:

| Task 04 test | Result |
| --- | --- |
| 1. θ = 0, h = 0 equals the body-frame lattice | equal (exact `==`), both spacings |
| 2. rigid motion at θ = 0.1, 0.6, 1.2 rad (h = 0.013 m, cosine spacing, 4 × 3 panels) | largest change of a pairwise distance 2.7755575615628914e-17 m over 1326 pairs, at each angle (tolerance 1e-14 m) |
| 3. sign convention | leading edge above h and trailing edge below h at θ = 0.05, 0.6, 1.2 rad, with Z equal to h + x_p sin θ and h − (c − x_p) sin θ; with x_p = 0 the leading edge stays at h |
| 4. three quarters and a quarter (7 × 3 panels) | uniform: control-point fraction 0.7499999999999996 to 0.7500000000000006, front-segment fraction 0.2499999999999994 to 0.25, last back segment 0.2499999999999994 of the last panel behind the trailing edge. Cosine: 0.7499999999999997 to 0.7500000000000003, 0.2499999999999999 to 0.25000000000000033, 0.25. Control points at mid-span; cosine panels smaller at both edges than in the middle |
| 5. areas and normals (9 × 5 panels) | sum of areas minus chord × span: −1.0408340855860843e-17 m² (uniform), 0.0 m² (cosine). Normals unit, equal to (sin θ, 0, cos θ), perpendicular to the placed chord and span at θ = 0, 0.6, 1.2 |
| 6. surface velocity against a central difference of `place` | h(t) = 0.03 sin(ωt), θ(t) = 1.1 sin(ωt + 0.4), ω = 2π·1.5 rad/s, at t = 0.21 s: pitch angle 0.7597164460169462 rad, pitch rate −7.497474084335544 rad/s. Largest error 1.6847968806965596e-5 m/s at increment 1e-3 s, 4.212048326845963e-6 m/s at 5e-4 s; **observed order 1.9999807761110004** (expected 2) |
| 7. invalid input | `ArgumentError` for chord −0.08 and 0, span −0.2, pivot −0.01 and 0.09 (chord 0.08), chord NaN, 0 chordwise or 0 spanwise panels, spacing `:sine`; pivot 0 and pivot = chord accepted |

Before the first run, the test file was corrected twice:
- a line in test 4 that compared an array with itself was removed;
- the rigid-motion tolerance was set to 1e-14 m.

There was only one run, and nothing was changed after it.

### Checks not run, and why

- The Python test suite was not rerun, because no Python file changed.
- No lattice, loads, wake or coupling check, since those modules are not written (Task 04 stops at `Geometry.jl`).
- Test 6 uses a pitch angle of 0.76 rad at the test time (amplitude 1.1 rad). No other angle was tried.

### Deviations from Task 04 or CLAUDE.md, and why

1. **Extra exported functions** not named in the task: `chordwise_positions`, `pitch_rotation`,
   `body_to_world` and `ring_corners`. `place` is built from them, and `Lattice.jl` and `Output.jl` will need them.
2. **`place` also returns the panel corners**, besides the ring corners, control points and normals.
   The fin outline for the renderer and VTK output comes from them.
3. **Test 7 also checks invalid lattices** (0 panels, unknown spacing), not only invalid planforms.

### Open issues and decisions for the user

1. **CLAUDE.md section 1 and the new theory document disagree.** Section 1 says the fin
   "pitches passively about a torsional spring at its leading edge", while the theory document
   now puts the pivot a distance x_p behind the leading edge. Should section 1 be reworded to
   match? It is your text, so Claude has not changed it.
2. **`julia/SoRoGymSolver/Manifest.toml`:** commit it or add it to `.gitignore`? It holds only standard
   libraries now. It will pin FLOWVPM once the Wake task adds it.
3. **Physical values:** still `null`, waiting for Zhong 2021's supplementary materials.
4. **Git:** nothing is committed by Claude. New and changed files:
   - new: `julia/` and `docs/tasks/TASK_04_julia_geometry.md`;
   - new: `docs/test_logs/task04_julia_geometry.txt`;
   - changed: `docs/theory/sorogym_theory_tunable_stiffness_fin.md` (your new version);
   - changed: `CLAUDE.md` and this report.

---

## Session 2026-12-23 (2): Task 03, housekeeping (`docs/tasks/TASK_03_housekeeping.md`)

No solver code was written. Test results again come from the **stub backend, not physics**.

### Decisions the user made in this session

- **Theory document:** the user added it to `docs/theory/` themself (Claude did not write or edit it).
- **`Box2D`, `pygame-ce`, `swig`:** the user's code outside SoRoGym needs them, so the three
  lines stay in `requirements.txt`.
- From the task file: observation bounds stay unbounded for now. The VarFlExI gust model is
  ported exactly as it is when `Disturbance.jl` is written. The axis mapping is an open question (below).

### Files added or changed

| File | What and why |
| --- | --- |
| `CLAUDE.md` | The four references to "the theory document" (sections 1, 4.1 items 4 and 7, and 7) now give the path `docs/theory/sorogym_theory_tunable_stiffness_fin.md` (Task 03 section 1). The mention in the 2026-12-22 (2) log entry is history and was left as it was. New update-log entry. |
| `docs/theory/sorogym_theory_tunable_stiffness_fin.md` | Added by the user, not by Claude. Checked only: present, 189 lines, with the sections Scope, Fluid model, Leading-edge shedding, Loads and added mass, Fin dynamics, Coupled step, Performance and environment, Verification targets, References. The two sections CLAUDE.md names ("Leading-edge shedding", "Coupled step") exist. |
| `docs/tasks/TASK_03_housekeeping.md` | The task file, written as Markdown from the PDF the user sent, since it was not in `docs/tasks/`. |
| `pyproject.toml` | New, minimal (Task 03, issue 5): setuptools build, package found in `python/` (`sorogym*`), runtime dependencies listed with the same pins as `requirements.txt`, `pytest` as the `test` extra. `Box2D`, `pygame-ce` and `swig` are not listed, because SoRoGym does not import them. There is no `[tool.pytest]` section, so `pytest.ini` still holds the pytest settings. |
| `tests/test_sine_controller.py` | The path already came from `SOFTZOO_PATH` (default `/home/dysco/Neeraj/softzoo`) since Task 02. The skip message now says which variable to set: "SoftZoo clone not found at …; set the environment variable SOFTZOO_PATH to the folder of a SoftZoo clone to run the comparison". |
| `docs/test_logs/task03_pytest.txt`, `task03_softzoo_skip.txt`, `task03_editable_install.txt` | Output files of the runs below. |
| `.venv/` | `sorogym 0.1.0` installed editable (`pip install -e .`). `pip freeze` before and after differ only by that line; no other package changed. `pip check`: "No broken requirements found." |
| `requirements.txt` | Not changed (user's decision above). |

### Tests and checks run

1. Editable install: `.venv/bin/pip install -e .` → "Successfully installed sorogym-0.1.0".
2. Import without `PYTHONPATH`, from a folder outside the repository (output file
   `docs/test_logs/task03_editable_install.txt`): `sorogym` loads from
   `python/sorogym/__init__.py`, the base configuration `configs/fin_base.yaml` is found
   (`True`), and `sorogym/FinEfficiency-v0` and `sorogym/FinThrust-v0` are registered.
3. Full suite, run through the installed package with `PYTHONPATH` unset:

   ```bash
   env -u PYTHONPATH .venv/bin/python -m pytest -v -rs
   ```

   Output file `docs/test_logs/task03_pytest.txt`, with `configfile: pytest.ini`, so
   `pytest.ini` is still used. Result copied from it: **19 passed, 6 warnings in 3.96s**,
   exit status 0, none skipped. The 6 warnings are the same as in Task 02: 4 unbounded
   observation box, 1 "no spec", 1 overwriting video.
4. Skip message, with a SoftZoo path that does not exist:

   ```bash
   SOFTZOO_PATH=/nonexistent/softzoo .venv/bin/python -m pytest tests/test_sine_controller.py -rs
   ```

   Output file `docs/test_logs/task03_softzoo_skip.txt`: **2 skipped in 0.69s**, both
   with the message above.

### Checks not run, and why

- Nothing physical: the Julia solver does not exist yet.
- A non-editable `pip install .` was not tried. `config.py` finds `configs/fin_base.yaml`
  relative to the repository root, so only the editable install is supported. The comment
  at the top of `pyproject.toml` says so.
- The gust-port comparison test (Task 03, issue 7) waits until `Disturbance.jl` is written.

### Deviations from Task 03 or CLAUDE.md, and why

1. **Task file transcribed:** `docs/tasks/TASK_03_housekeeping.md` was made from the PDF,
   because the task file was not in `docs/tasks/`.
2. **Dependencies listed, not read from `requirements.txt`:** the task allows either. Reading
   `requirements.txt` would have pulled in `Box2D`, `pygame-ce` and `swig`, which are kept only for
   the user's other code.
3. **Section 3 (fixed path):** no new code was needed beyond the message, because the test already
   read `SOFTZOO_PATH` with that default.

### Open issues and decisions for the user

1. **Physical values:** still `null` in `configs/fin_base.yaml` (unchanged from Task 02).
2. **Julia project setup:** `julia/SoRoGymSolver/` with its own `Project.toml`, depending
   only on FLOWVPM, pinned to FLOWVPM 4.0.3 from `/home/dysco/FLOWUnsteady/Manifest.toml`.
   This waits for your approval.
3. **Axis mapping of the VarFlExI gust model** (Task 03, issue 7). In
   `backends/varflexi/fluid/src/freestream.jl` the travelling sinusoid is
   `gust = amplitudes .* sin.(phase .+ [ky * y, kz * z, kx * x])`, with
   `phase = 2pi * frequency_hz * t + phase_rad` and `x, y, z = X .- reference` (lines 12–15). The x component
   travels along y, the y component along z, and the z component along x. `Disturbance.jl`
   will copy this exactly, with a test against the Julia original. Is this mapping what you
   intend, or should it change later (with your approval)?
4. **Observation bounds:** unbounded until the physical values are set (decided). The 4
   Gymnasium warnings stay until then.
5. **Git:** nothing is committed by Claude. New untracked files: `pyproject.toml`,
   `docs/theory/`, `docs/tasks/TASK_03_housekeeping.md`, and the `docs/test_logs/task03_*.txt` files.
   `python/sorogym.egg-info/` from the install is git-ignored.

---

## Session 2026-12-23: Task 02, environment layer (`docs/tasks/TASK_02_environment_layer.md`)

Every result in this session comes from the **stub backend, not physics**. The tests
check that the code runs and fits together. They measure nothing physical.

### Decisions the user made in this session

- The package moved to `python/sorogym/` (CLAUDE.md section 3 layout).
- The Python environment is a new `.venv` at the repository root with CPU PyTorch.
- The SoftZoo and EvoGym clones inside the repository (`softzoo/`, `evogym/`) were deleted.
  The identical clones in `/home/dysco/Neeraj/` are used as read-only references
  (SoftZoo commit `97919c4`, EvoGym commit `f63c649`, both with no local changes).
- Claude's local commit `15e5436` was undone (`git reset --soft cc37171`, then everything
  was unstaged with `git reset`). No commit or push was made by Claude.

### Files added or changed

Part 0 and housekeeping:

| File | What and why |
| --- | --- |
| `CLAUDE.md` | Two rules replaced word for word (section 2, and section 8): the `backends/varflexi/` copy may now be changed one part at a time with the user's approval. Update-log entries added. |
| `docs/tasks/TASK_02_environment_layer.md` | The task file, saved as the task asks. |
| `docs/generalized_alpha_coefficients_reference.py` | Moved from `sorogym/integrators/generalized_alpha.py` (CLAUDE.md section 3 name). Content unchanged, a copy of `backends/varflexi/solid/utils/generalized_alpha_coefficients.py`. |
| `sorogym/` (old package folder) | Removed after the move. It held only empty `__init__.py` files that Claude made on 2026-12-22, plus the file moved above. |
| `julia/` | Empty folder for the Julia solver (CLAUDE.md section 3). Git does not track it until a file lands in it. |

Configuration:

| File | What and why |
| --- | --- |
| `configs/fin_base.yaml` | Flat YAML with a comment on every value. The fin design, free-stream speed and action bounds are `null`, marked `# to be set from Zhong 2021 / the section's data`. The design-space bounds are `null`, marked `# to be set by the user (co-design search range)`. The gust keys use VarFlExI's `freestream.jl` names, and all are zero, as in VarFlExI's default configuration. Numerical settings are marked "SoRoGym choice, not tuned". |
| `python/sorogym/config.py` | Strict loader (CLAUDE.md section 2): unknown keys, missing keys, wrong types and nesting are errors. `require()` stops with an error naming every value that is still `null`. |

Package `python/sorogym/` (Task 02, Part 2):

| File | What and why | Adapted from |
| --- | --- | --- |
| `__init__.py` | Importing `sorogym` registers the environments. | — |
| `backends/base.py` | `CycleResult` dataclass and `SolverBackend` protocol, exactly as in Task 02 section 2.1. | — |
| `backends/stub.py` | Test-only backend with a closed-form, driven-damped-oscillator-shaped response. Labelled "stub backend, not physics" in its docstring, its log messages and every rendered frame. | — |
| `backends/julia_fin.py` | Placeholder; every method raises `NotImplementedError`. | — |
| `backends/__init__.py` | `make_backend(name)` for the `backend` configuration key. | — |
| `design/base.py` | `DesignSpace`: named box of parameters with `sample(rng)`, `clip()`, `normalize()`, `denormalize()`. | Idea only, from SoftZoo `softzoo/envs/design_space/`; no code taken, so no notice. |
| `design/fin.py` | `FinDesign` (the 10 fields of Task 02 section 2.3, with consistency checks) and `FinDesignSpace` (`to_vector`, `from_vector`, `clip`, `sample`, bounds from the configuration). | — |
| `tasks/base.py` | `Task`: `reset`, `get_obs`, `get_reward`, `get_done`, `observation_size`. | SoftZoo `softzoo/envs/objectives/base.py`. MIT notice kept. Changed: takes a `CycleResult` instead of the simulator state, `reset` returns the initial observation, `obs_shape` became `observation_size`, and the end-of-episode rule on instability was added. |
| `tasks/efficiency.py` | `EfficiencyTask`: thrust × free-stream speed / input power; zero if thrust ≤ 0, power ≤ 0, or unstable. | — |
| `tasks/thrust.py` | `ThrustTask`: mean thrust; zero if unstable. | — |
| `tasks/__init__.py` | `make_task(name, config)`. | — |
| `envs/fin_env.py` | `FinEnv(design, task, config, backend, render_mode, evaluation)`. One step is one cycle, the action is a `Box` in [-1, 1] mapped to the bounds, the gust is drawn per episode with `self.np_random`, plus the factories used by the registry. | EvoGym `evogym/envs/base.py`, `walk.py`. MIT notice kept. Pattern only (design passed to the constructor, spaces built from the design, `render_mode` in `metadata`); no EvoGym code. |
| `envs/__init__.py` | Registers `sorogym/FinEfficiency-v0` and `sorogym/FinThrust-v0`, with `max_episode_steps` = `cycles_per_episode` from `configs/fin_base.yaml`. | EvoGym `evogym/envs/__init__.py`. MIT notice kept. Changed: SoRoGym ids, `max_episode_steps` read from the configuration, and registration skipped if an id already exists. |
| `envs/render.py` | `FinRenderer`: side view of the fin outline and particles coloured by strength, with thrust and pitch traces, as a 480 × 640 × 3 RGB array. Uses the Agg canvas directly; imported only when rendering is on. | — |
| `controllers/sine.py` | `PureSinWaveOpenLoop` and `SinWaveOpenLoop` in NumPy, with flat parameter vectors for CMA-ES, plus `make_sine_controller(config)`. | SoftZoo `algorithms/controllers/sinwave.py`. MIT notice kept. Changed: NumPy instead of PyTorch; `update(grad)`, the optimizer, the device and the recording are removed; parameters are a flat vector; the formulas of `forward()` are unchanged. |
| `controllers/random.py` | `RandomController`: samples the action space. | SoftZoo `algorithms/controllers/random.py`. MIT notice kept. Changed: no PyTorch base class, no `update`. |
| `controllers/__init__.py` | Exports. | — |
| `algorithms/common.py` | Shared helpers: environment construction, open-loop episode rollout, `--set key=value` overrides, configuration snapshot, JSON output, "stub backend, not physics" warning. | — |
| `algorithms/ppo_train.py` | stable-baselines3 PPO on `FinEnv` for one design; scored by `evaluate_policy` on a separate evaluation environment. | — |
| `algorithms/cmaes_control.py` | CMA-ES (`cma`) over the sine controller's parameters for one design; the same episode seeds for every candidate. | — |
| `algorithms/codesign_loop.py` | Outer CMA-ES over the normalized `FinDesignSpace` vector; the inner loop (`cmaes` or `ppo`) is chosen in the configuration. Every design, its controller and its score go to `codesign_records.jsonl`, and the best to `codesign_best.json`. | EvoGym `examples/ga/run.py`, `examples/bo/run.py`. MIT notice kept. Structure only; GA and BO over voxels replaced by CMA-ES; no EvoGym code. |
| `algorithms/__init__.py` | Package docstring. | — |

Tests and tooling:

| File | What and why |
| --- | --- |
| `pytest.ini` | `pythonpath = python`, `testpaths = tests`, so the tests run without installing the package. |
| `tests/conftest.py` | Fixtures with **test values for the stub backend only, not physical and not from Zhong 2021**, applied as overrides; `configs/fin_base.yaml` stays `null`. |
| `tests/test_config_and_design.py` | Strict parsing (unknown key, missing key, wrong type, unset values) and the design-space round trip, clip and sample. |
| `tests/test_fin_env.py` | Part 3 tests 1–3, plus action-to-bounds mapping, the VTK switch, and rendering being off by default. |
| `tests/test_algorithms.py` | Part 3 test 4. |
| `tests/test_sine_controller.py` | Part 3 test 5: loads SoftZoo's original `algorithms/controllers/` from `/home/dysco/Neeraj/softzoo` (environment variable `SOFTZOO_PATH`) without Taichi, and compares outputs. |
| `requirements.txt` | Old lines kept as they were. Added pinned `stable-baselines3==2.9.2`, `cma==4.6.0`, `matplotlib==3.10.9`, `PyYAML==6.0.5`, `moviepy==2.2.1` (needed by `RecordVideo`), `pytest==9.2.0`, plus a comment on the CPU PyTorch install. |
| `docs/test_logs/task02_pytest.txt`, `task02_pip_freeze.txt`, `task02_cli_check.txt` | Output files of the runs below. |
| `.venv/` | Created with `python3 -m venv .venv` (Python 3.10.12); git-ignored. PyTorch installed first from the CPU index (`torch==2.14.1+cpu`), then the packages above. `cloudpickle` was set back to the pinned 3.1.2 after pip had pulled 3.1.3; `pip check`: "No broken requirements found." |

### Tests run

Command, from the repository root:

```bash
.venv/bin/python -m pytest -v -rs --durations=0 -p no:cacheprovider
```

Output file: `docs/test_logs/task02_pytest.txt` (package versions in
`docs/test_logs/task02_pip_freeze.txt`). Result copied from it:
**19 passed, 6 warnings in 3.66s**, none skipped.

| Task 02 test | Test functions | Result |
| --- | --- | --- |
| 1. `check_env` (Gymnasium and stable-baselines3) | `test_gymnasium_check_env[None]`, `[rgb_array]`, `test_stable_baselines3_check_env` | passed |
| 2. `gymnasium.make("sorogym/FinEfficiency-v0", ...)` | `test_gymnasium_make[sorogym/FinEfficiency-v0]`, `[sorogym/FinThrust-v0]`; and `test_gymnasium_make_without_set_values_stops` (with no arguments, `make` stops because the physical values are `null`) | passed |
| 3. `RecordVideo` writes a video | `test_record_video_writes_a_video` (one 10-cycle episode, `.mp4` written, frame `uint8`, 3 channels) | passed, 1.05 s |
| 4. PPO a few thousand steps; CMA-ES a few generations; co-design two designs | `test_ppo_runs_a_few_thousand_steps` (2048 steps), `test_cmaes_runs_a_few_generations` (3 generations of 4), `test_codesign_loop_runs_two_designs` (1 generation of 2 designs, inner CMA-ES 1 generation of 2) | passed; PPO 1.47 s, CMA-ES 0.01 s, co-design 0.01 s |
| 5. Sine controller equals SoftZoo's `PureSinWaveOpenLoop` | `test_pure_sine_matches_softzoo`, plus `test_sine_basis_matches_softzoo` for `SinWaveOpenLoop`; 6 times (0, 0.37, 1, 2.5, 7.25, 19), absolute tolerance 2e-6 (SoftZoo runs in float32) | passed |
| Extra | strict-configuration tests (3), design space (1), action mapping and the two tasks, VTK switch, render off by default | passed |

The 6 warnings, copied from the log:
- 2 × "A Box observation space minimum value is -infinity" and 2 × "... maximum value is
  infinity". The observation space is unbounded on purpose; see open issues.
- 1 × "Not able to test alternative render modes due to the environment not having a spec".
  `check_env` was given the environment directly, not through `gymnasium.make`.
- 1 × "Overwriting existing videos at /tmp/pytest-of-dysco/..." from `RecordVideo` in the
  pytest temporary folder.

The durations above are from that log. They are stub timings and say nothing about the cost of
the real solver.

Command-line check, output file `docs/test_logs/task02_cli_check.txt`:
`python -m sorogym.algorithms.cmaes_control` on `configs/fin_base.yaml` stops with exit
status 1 and names the 10 unset design values. With `--set chrod=1` it stops with exit
status 1: "unknown configuration keys ['chrod']".

### Checks not run, and why

- Nothing physical was run. The Julia solver (CLAUDE.md section 4) does not exist yet, so
  `julia_fin.py` raises `NotImplementedError`.
- The command lines of `ppo_train.py` and `codesign_loop.py` were not run; only their
  functions were (test 4). The `cmaes_control.py` command line was run only on its error
  paths, because the physical values are not set.
- No VTK file was written. The stub backend writes none; it logs a warning when asked.
  The tests check only that the switch reaches the backend in evaluation episodes and not otherwise.
- `RandomController` was not compared with SoftZoo's `Random` (a one-line
  `action_space.sample()`). Test 5 asks only for the sine controller.
- `Box2D`, `pygame-ce` and `swig` from the old `requirements.txt` are not installed in
  `.venv`. Nothing in Task 02 uses them.

### Deviations from Task 02 or CLAUDE.md, and why

1. **Extra files** not in the Task 02 tree: `config.py` (the strict parsing that
   CLAUDE.md section 2 requires needs a loader), `backends/__init__.py` and
   `tasks/__init__.py` (selection by configuration name), `algorithms/common.py`
   (shared code of the three algorithms), `pytest.ini`, `tests/conftest.py`, and
   `docs/test_logs/`.
2. **`FinEnv` has an extra argument `evaluation: bool = False`.** The VTK switch must act
   only during evaluation episodes, but the protocol has no way to say "this is an
   evaluation". The protocol was kept unchanged. Instead, the environment passes the
   backend a configuration copy whose `write_vtk_during_evaluation` is true only when
   the switch is on *and* `evaluation=True`. The backend writes VTK exactly when that key is true.
3. **`Task.reset()` returns the first observation**, zeros, because no cycle has run
   yet at reset. SoftZoo's `reset` returns nothing.
4. **Rewards are 0 in an unstable cycle**, for both tasks, because those outputs are not
   trusted. Efficiency is also 0 when input power ≤ 0, to avoid dividing by zero. Task 02 says
   only that both tasks end the episode when unstable.
5. **`FinEnv` also truncates the episode itself** at `cycles_per_episode`, besides the
   registry's `TimeLimit`. Otherwise an environment built directly, as in `check_env`,
   PPO and CMA-ES, would never end except by instability. The registered
   `max_episode_steps` is read from `configs/fin_base.yaml` at import time (20). A
   different configuration passed to `gymnasium.make` changes the environment's own
   truncation, not the registry's. Pass `max_episode_steps=` to `make` to match it.
6. **Meaning of the sine controller in the fin environment.** SoftZoo's controllers map
   time to actuator commands within a simulation. In SoRoGym the three "actuators" are
   the three normalized action entries, and the time is the cycle index. A sine
   controller is therefore a schedule over cycles of heave amplitude, frequency and
   stiffness, and a constant action is the special case omega = 0. For the same reason,
   SoftZoo's defaults (omega 30, omega multiplier 10, per simulation second) were not
   copied; `fin_base.yaml` uses 0.5 and 0.1 per cycle, marked as SoRoGym choices.
7. **Unset values beyond CLAUDE.md section 4.2's list.** `free_stream_speed`, the
   heave-amplitude and frequency bounds, and the 20 design-space bounds are also left
   `null`, because they are physical or search-range values that must not be invented.
8. **CMA-ES details:** `cma` treats seed 0 as "seed from the clock", so `seed + 1` is
   passed. The outer co-design CMA-ES starts at the centre of the normalized bounds
   (0.5). Designs that break `FinDesign`'s checks (for example, stiffness maximum not above
   minimum) are recorded as not valid, are not simulated, and get a penalty value of 1e12.
9. **`moviepy` and `pytest`** were added to `requirements.txt`. `RecordVideo` needs `moviepy`,
   and the tests need `pytest`.

### Open issues and decisions for the user

1. **Physical values:** set the `# to be set from Zhong 2021 / the section's data` values,
   and the co-design search ranges, in `configs/fin_base.yaml`. Until then, every script
   and the registered environments stop with an error that names them.
2. **Theory document** "SoRoGym theory: tunable-stiffness fin" is still not in the
   repository. It is needed before any Julia module is written.
3. **Julia project setup** (from the 2026-12-22 discussion, not done):
   `julia/SoRoGymSolver/` with its own `Project.toml`, depending on FLOWVPM only and
   pinned to the version in `/home/dysco/FLOWUnsteady/Manifest.toml` (FLOWVPM 4.0.3,
   repository master). This avoids loading PyCall, PyPlot and CUDA into the juliacall process.
4. **Old `requirements.txt` lines** `Box2D`, `pygame-ce`, `swig`: keep or remove?
5. **Installable package:** right now the code runs with `PYTHONPATH=python` (scripts) or
   `pytest.ini` (tests). A `pyproject.toml` would allow `pip install -e .`. Should one be added?
6. **Observation bounds:** the observation `Box` is unbounded, which gives the 4
   Gymnasium warnings. Bounds could come from the configuration once the physical scales
   are known, or observations could be normalized.
7. **VarFlExI gust model, for the later `Disturbance.jl` port:** in
   `backends/varflexi/fluid/src/freestream.jl` the gust is
   `amplitudes .* sin.(phase .+ [ky * y, kz * z, kx * x])`. The x component varies
   with y, the y component with z, and the z component with x. The port should either copy
   this exactly or change it with your approval. The environment only passes the parameters on.
8. **Git:** nothing is committed. When you commit, `git add -f backends/varflexi/figures`
   is needed, because VarFlExI's `.gitignore` lists `/figures/`.

---

## Session 2026-12-22: repository setup

From the CLAUDE.md update log of that day, in short:

- The VarFlExI folders that had been copied into the SoRoGym root (5,509 files, about 6.2 GB)
  were deleted after checking: the 325 tracked files were byte-for-byte identical to the
  VarFlExI repository, and the 5,188 others were solver output, caches and large untracked
  figures, with no code among them.
- `backends/varflexi/` was created with exactly VarFlExI's 325 tracked files at commit
  `76562a3` (branch `final`). It was checked again: 0 differences. The frozen MMS transfer
  baseline `studies/mms/results/transfer_regression_baseline_c0637089/` was copied in
  (local only, git-ignored), because it cannot be regenerated.
- `verification/convergence.py` was copied from `backends/varflexi/verification/mms_2/`.
- `.gitignore`: VarFlExI's patterns plus SoRoGym's `gym-env/`.
- A `run.sh` commit and tag `sorogym-base` made in the VarFlExI repository were undone the
  same day. VarFlExI is exactly at `76562a3`, and nothing was pushed.
