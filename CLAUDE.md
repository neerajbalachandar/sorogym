# SoRoGym: instructions for Claude Code

Put this file at the root of the `sorogym` repository. It describes the work to
do, the rules to keep, and the report to write at the end. The theory behind
every part is in the companion document "SoRoGym theory: tunable-stiffness fin",
`docs/theory/sorogym_theory_tunable_stiffness_fin.md`; follow its equations and sign conventions.

## 1. What SoRoGym is

SoRoGym is the solver and the reinforcement-learning environment in one
repository, used for control co-design of soft robots in water. The first robot
is a rigid fin that pitches passively about a torsional spring at a pivot a
distance x_p behind its leading edge (x_p = 0 is a leading-edge pivot) while its pivot is heaved by an actuator (after Zhong et al. 2021, Science
Robotics, doi:10.1126/scirobotics.abe4088). The spring stiffness is a design
variable, or a control input when it is tuned during a run.

The previous solver, VarFlExI, is kept whole in `backends/varflexi/`.

## 2. Rules

- Do only what this file asks. In particular, do not:
  - rerun the unchanged VarFlExI solver as a baseline;
  - add quasi-steady polar or drag-correction checks;
  - add reduced-order models, reachability or other co-design methods;
  - replace the lifting surface with an immersed boundary method.
- SoRoGym is built from VarFlExI step by step, not all at once. The copy in
  `backends/varflexi/` may be changed, one part at a time, after the user approves
  that change. Each change is logged in the update log and in
  `docs/CHANGES_REPORT.md` with the files touched and why. The separate VarFlExI
  repository is changed only when the user asks for it.
- Never describe a test or a result that has not been run. Every number in a
  report is copied from an output file that the run wrote.
- Write labels, column names and log messages in full words (for example
  "trailing edge", not "TE"; "generalized alpha", not "gen.-α").
- Configuration files are flat YAML, parsed strictly (unknown keys are an
  error), with a comment on each value saying where it comes from.
- Ask the user before any `git commit`, `git push`, or deletion of files.

## 3. Repository setup (only if not done yet)

If `backends/varflexi/` does not exist, ask the user for the path of their
`VarFlExI-solver` folder, then:

```bash
mkdir -p backends
cp -r <path to VarFlExI-solver> backends/varflexi
rm -rf backends/varflexi/.git
mkdir -p julia python/sorogym/envs configs verification studies/common tests docs
cp backends/varflexi/solid/utils/generalized_alpha_coefficients.py docs/generalized_alpha_coefficients_reference.py
cp backends/varflexi/verification/mms_2/convergence.py verification/convergence.py
cp backends/varflexi/.gitignore .gitignore
```

When committing later, `git add -f backends/varflexi/figures` is needed,
because VarFlExI's `.gitignore` lists `/figures/`.

## 4. Architecture

| Part | Language | Location |
| --- | --- | --- |
| Solver (fluid, fin, coupling, shedding, output) | Julia | `julia/SoRoGymSolver/` (a Julia package with its own `Project.toml`) |
| Wake particles | Julia, FLOWVPM from the FLOWUnsteady project | used as a dependency, not copied |
| Environment, rendering, training scripts | Python | `python/sorogym/` |
| Bridge | `juliacall` (PythonCall.jl), one process | `python/sorogym/bridge.py` |

There are no sockets and no JSON exchange: Python calls Julia in the same
process. FEniCS is not used by this fin case.

### 4.1 Julia package `SoRoGymSolver`

One file per module, each with unit tests in `julia/SoRoGymSolver/test/`:

1. `Geometry.jl` — rectangular (later tapered) fin planform; lattice of N_c
   chordwise by N_s spanwise panels; ring front segment at the quarter of each
   panel, control point at three quarters; placement of the lattice for a given
   heave h and pitch angle θ about the pivot at x_p (rigid rotation, exact for
   large angles); surface velocity of every control point.
2. `Lattice.jl` — unsteady vortex-lattice influence matrix of the rings
   (regularized Biot–Savart kernel), right-hand side from free stream, gust,
   wake and fin velocity, and solution of A Γ = r. Trailing-edge row shed into
   the wake each step with its end-of-step strength (Katz and Plotkin 2001).
3. `Wake.jl` — conversion of shed segments into rVPM particles and their
   advance with FLOWVPM (rVPM formulation, fast multipole method, viscous core
   spreading). Before writing it, read how `backends/varflexi/fluid/src/` and the
   installed FLOWUnsteady/FLOWVPM packages add particles and evaluate the
   particle-induced velocity at the control points, and reuse those calls. Do
   not assume FLOWVPM function names; check them in the installed source.
4. `Shedding.jl` — an abstract type `SheddingCriterion` with one function
   `shed_condition(criterion, strip_state) -> (active::Bool, a0_target::Float64)`.
   The strip state holds the chordwise panel strengths, the local free-stream
   speed, the chord and the time step. Implement `LESPCriterion(critical_value)`:
   estimate A_0 for each spanwise strip by a least-squares fit of the panel
   bound-vortex strengths g_k = Γ_k − Γ_{k−1} to the integrated thin-airfoil series
   (theory document `docs/theory/sorogym_theory_tunable_stiffness_fin.md`, section "Leading-edge shedding"), using fewer Fourier
   coefficients than chordwise panels. When |A_0| exceeds the critical value,
   the strip is active and its target is the critical value with the sign of
   A_0. The user will later add another criterion; nothing outside this file may
   depend on LESP specifically.
5. `Loads.jl` — Kutta–Joukowski force on every bound segment with the velocity
   relative to the fin (without self-induced velocity), plus the unsteady panel
   force ρ A_k (dΓ_k/dt) n_k with dΓ/dt by the second-order backward difference
   at the new time level; total force, moment about the pivot (positive nose
   up), and the force across the stream. The sign and size of the unsteady term
   are fixed by the Theodorsen test (section 6); VarFlExI's version had the
   wrong sign and about 2.5 times the correct size, so do not copy it.
6. `Fin.jl` — rigid fin, one free coordinate θ:
   I_p θ̈ + c θ̇ + k(t) θ = M_p + S_p ḧ cos θ, with h(t) prescribed (sinusoid with
   a ramp). The heave actuator force is
   F_h = m ḧ − S_p (θ̈ cos θ − θ̇² sin θ) − F_z. Time integration by the
   generalized-alpha method; port the coefficients and update equations from
   `docs/generalized_alpha_coefficients_reference.py` (Chung–Hulbert, old-state
   weights) exactly.
7. `Coupling.jl` — one monolithic solve per time step (theory document
   `docs/theory/sorogym_theory_tunable_stiffness_fin.md`, section "Coupled step"): predict θ; for a trial θ, place the fin, evaluate the
   wake velocity at the control points (particles frozen), solve the lattice
   with the LESP constraints of the active strips (shed strength as an extra
   unknown per active strip; iterate the active set until it stops changing),
   compute loads and the fin residual; Newton on θ with the derivative from one
   extra fluid solve; then release trailing- and leading-edge particles and
   advance the wake once. No strip added mass anywhere: the added mass comes
   from the unsteady term.
8. `Disturbance.jl` — port of `backends/varflexi/fluid/src/freestream.jl`
   (mean flow, linear shear, travelling sinusoidal gust).
9. `Diagnostics.jl` — per-step energy balance (actuator work against change in
   kinetic and spring energy, joint dissipation and work on the fluid; include
   the tendon work ½ (dk/dt) θ² when k changes), and total circulation of fin
   plus wake. Written to CSV every step.
10. `Output.jl` — VTK writer for the lattice, the particles and the fin every N
    steps, for ParaView, plus a function returning the fin outline and particle
    positions as arrays for the Python renderer.

### 4.2 Python package `sorogym`

- `bridge.py` — loads the Julia package through `juliacall` and exposes
  `create_simulation(config)`, `run_cycle(action)`, `state_arrays()`.
- `envs/fin_env.py` — `FinEnv(gymnasium.Env)`. One environment step is one
  flapping cycle. Action: heave amplitude, frequency and spring stiffness for
  the next cycle, within configured bounds. Observation: pitch amplitude, its
  phase behind the heave, cycle-mean thrust, input power and pivot moment.
  Disturbance: the gust model. Reward: efficiency or thrust, chosen in the
  configuration. `render_mode` `"rgb_array"`: a matplotlib side view of the fin
  outline and the particles coloured by strength, with small traces of thrust
  and pitch; it must work with `gymnasium.wrappers.RecordVideo`. Rendering is
  off by default and costs nothing when off. A configuration switch writes VTK
  files during evaluation episodes.
- `configs/fin_base.yaml` — all physical and numerical parameters. Leave the
  fin geometry, mass, spring range and LESP critical value as explicit inputs
  with a comment `# to be set from Zhong 2021 / the section's data`; do not
  invent values for them.

## 5. Order of work

Build and test one module at a time in this order: Geometry, Lattice, Loads
(steady), Wake, Loads (unsteady), Fin, Coupling, Shedding, Disturbance,
Diagnostics, Output, Python bridge, environment, rendering. Do not start a
module before the tests of the previous one pass.

## 6. Verification (run each, report the actual numbers)

Use `verification/convergence.py` for observed orders. Put each study in
`verification/<name>/` with its script and output.

1. Flat plate at a steady angle α: A_0 → α and higher coefficients → 0 as N_c
   grows.
2. Steady rectangular plate: lift slope tends to 2π per radian as the aspect
   ratio grows.
3. Impulsive start, high aspect ratio: lift history against Wagner's function.
4. Small harmonic heave and pitch, high aspect ratio: lift and moment amplitude
   and phase against Theodorsen's solution, including the non-circulatory part.
   This fixes the unsteady term.
5. Total circulation of fin plus wake constant to round-off.
6. Energy balance per step and cumulative; mismatch must fall with refinement.
7. Fin mass from 0.1 to 10 times its added mass at a fixed time step: the
   coupled step converges for every ratio.
8. Refinement in N_c, N_s and the time step.
9. Manufactured solution with a negative control, following the design in
   `backends/varflexi/verification/mms_2/README.md`: converges with the fin
   velocity in the boundary condition, stalls without it.

If a check fails, stop, report it in the changes report, and do not tune
parameters to make it pass without saying so.

Validation against Zhong 2021 (trend of best stiffness with frequency, pitch
lag near 90° at resonance) is done only after the user sets the fin parameters
from the paper.

## 7. Changes report

At the end, and after every work session, update `docs/CHANGES_REPORT.md` with:

- every file added or changed, one line each on what it does and why;
- every test and verification study run, with the command, the output file and
  the numbers copied from it;
- every check that failed or was not run, and why;
- every deviation from this file or from the theory document
  (`docs/theory/sorogym_theory_tunable_stiffness_fin.md`), and why;
- open issues and decisions the user must make.

The report contains only what was actually done and run.

## 8. Standing instructions from the user (added in conversation)

- **Claude does not make git commits or pushes. The user makes them.**
- Ask the user before implementing or testing anything big.
- Never delete code that a later step may need, even if an instruction says to.
  Solver output (results, logs, caches) may be deleted, since it can be regenerated.
- SoRoGym is built from VarFlExI step by step, not all at once. The copy in
  `backends/varflexi/` may be changed, one part at a time, after the user approves
  that change. Each change is logged in the update log and in
  `docs/CHANGES_REPORT.md` with the files touched and why. The separate VarFlExI
  repository is changed only when the user asks for it.
- Read this file before every task and update it after every change. New
  entries go at the **top** of the update log below. Old entries are never
  removed; they move down.

---

## Update log (newest first; never remove old entries)

### 2026-12-24 (4): Task 08, evaluation runner and comparison videos

- **Added:**
  - `scripts/evaluate.py`: `cycles.csv`, `substeps.csv`, `snapshots_episode_NNNN.npz`, video, VTK and `run_manifest.yaml`;
    controllers constant, sine and ppo;
  - `python/sorogym/manifest.py` (after VarFlExI's `run_case.py`);
  - `python/sorogym/controllers/schedules.py`;
  - `python/sorogym/visualize/episode_io.py` and `compare.py`, and `scripts/compare_episodes.py`;
  - `tests/test_evaluation.py`.
- **Changed:** `ppo_train.py` (`run_manifest.yaml` with the checkpoint; stable-baselines3 imported after Julia
  starts), `bridge.py` (`start_before_torch`), `animate_episode.py` (shared controllers).
- **Tests:** Julia 259 of 259; Python 46 of 46 (`docs/test_logs/task08_evaluation_runner.txt`).
- **Demonstrations** (`docs/test_logs/task08_demonstrations.txt`):
  - `docs/media/test_stiffness_comparison.mp4`: 320 frames, 1,156,609 bytes, one colour scale in all panels;
  - the PPO pipeline check (train 2048 steps, evaluate with video, 240 frames) under `studies/test_backend_task08/`.
    What the policy learned is not reported.
- **Stopped here, as Task 08 says.** Next: `Wake.jl` and Wagner's check. Open: what to commit
  (`studies/test_backend_task08/` 7.3 MB, `docs/media/`).

### 2026-12-24 (3): Task 07, animations and ParaView output

- **Added:**
  - `FinEnv(record_snapshots=False)`;
  - `python/sorogym/visualize/frames.py` (fixed limits and colour scale, watermark when the label says "not physics")
    and `animate.py` (MP4 with imageio-ffmpeg, optional GIF);
  - `julia/SoRoGymSolver/src/Output.jl` (hand-written legacy VTK, `.vtk.series`, README, side-view outline);
  - VTK output in the test backend (evaluation episodes only, `set_vtk_directory`);
  - `scripts/animate_episode.py`, `verification/paraview_reads_vtk/check_series.py`, `tests/test_animation.py`.
- **Tests:** Julia 259 of 259; Python 42 of 42 (`docs/test_logs/task07_animation.txt`). The first Julia run had 2 failures
  from a literal in the new test (0.075 against 0.1 − 0.025); the test was corrected, not the code.
- **Media** (`docs/test_logs/task07_media.txt`):
  - `test_prescribed_pitch.mp4` 1,344,129 bytes, `test_oscillator_stiffness.mp4` 1,925,376 bytes and `test_gust.mp4`
    1,341,270 bytes;
  - the VTK series `docs/media/vtk_test_prescribed_pitch/`: 483 files, 20,121,100 bytes, no file above 5 MB;
  - ParaView 6.0 `pvpython` reads all 240 time steps. The system `pvpython` 5.13.1 fails on import.
- **Open:** whether to commit the 20 MB VTK folder.

### 2026-12-24 (2): Task 06, Julia bridge and kinematic test backend

- **Part 0 (section 5):** the user moved the Python bridge forward from the end of section 5 to Task 06, for
  the test backend only. The real fin backend (`julia_fin`) still waits for the coupled step.
- **Julia for juliacall:** juliacall needs Julia 1.10.3 or later, and the system Julia is 1.10.2.
  - On the user's decision, juliapkg installed a separate Julia 1.10.14 in `.venv/julia_env`, kept within
    1.10.x by `python/sorogym/juliapkg.json`.
  - The system Julia and the FLOWUnsteady environment are unchanged.
  - First-time setup: `JULIA_DEPOT_PATH=$HOME/.julia:/tmp/$USER/.julia .venv/bin/python -c 'import juliapkg; juliapkg.resolve()'`.
- **Added:**
  - `python/sorogym/bridge.py` (`load_solver`, no stub fallback);
  - `julia/SoRoGymSolver/src/TestKinematics.jl` ("Test backend, not physics.");
  - `python/sorogym/backends/julia_test.py` (`JuliaTestBackend`, registered as `julia_test`, with `snapshots()`);
  - `configs/fin_test_animation.yaml` (every value a test value, not from data);
  - the tests, and `scripts/measure_test_backend_wall_time.py`.
- **Changed:** `config.py` and `fin_base.yaml` (new keys; physical values still null), `fin_env.py` (NaN in
  `info` given as None), `common.py`, `conftest.py` (juliacall before torch), the pins in `requirements.txt` and
  `pyproject.toml`.
- **Tests:**
  - Julia 232 of 232; Python 32 of 32 (`docs/test_logs/task06_bridge_test_backend.txt`).
  - Oscillator energy error observed order 2.030363, 2.061935, 2.042925.
  - Kelvin bookkeeping kept to about 5e-16.
  - About 10 millisecond per cycle (median) for the test values (`docs/test_logs/task06_wall_time.txt`).
- **Open:** `.gitignore` ignores every `output/` folder, so the Task 05 verification outputs are not committed (user to decide).
- **Run the Python tests** with `.venv/bin/python -m pytest -v -rP`. The Julia tests are run as before.

### 2026-12-24 (1): Task 05 closed with condition (c′)

- (c′) was defined by Claude and approved by the user: the lattice lift slope of check 2 against Prandtl's
  lifting line for the same rectangular wing (Glauert, 400 odd terms). It passes if the relative difference
  falls monotonically with aspect ratio.
- **PASS:** −8.40 %, −4.31 %, −2.12 %, −1.04 %, −0.52 % at aspect ratios 4, 8, 16, 32, 64
  (`verification/steady_lift_slope/output/lifting_line_log.txt`). Condition (c) stays recorded as failed.
- Script: `verification/steady_lift_slope/run_lifting_line.jl`.

### 2026-12-23 (5): Task 05, lattice and steady loads; check 2 FAILED, stopped

- **Part 0:** section 1 reworded to "at a pivot a distance x_p behind its leading edge (x_p = 0 is
  a leading-edge pivot)". `julia/SoRoGymSolver/Manifest.toml` stays committed (it is tracked and not ignored).
- **Added:** `src/Lattice.jl` (module `VortexLattice`: regularized kernel, cutoff 1e-8 m by default,
  rings, steady test wake, influence matrix, right-hand side, dense solve); `src/Loads.jl` (steady
  Kutta–Joukowski loads only); `Geometry.body_point_velocity`; tests `test_lattice.jl`,
  `test_loads_steady.jl`, helper `steady_plate.jl`; studies in `verification/steady_lift_slope/`.
- **Unit tests:** 177 passed of 177 (`docs/test_logs/task05_lattice_steady.txt`).
- **Check 2 (lift slope) FAILED condition (c).** The slope rises with aspect ratio and stays below the
  elliptic value. Extrapolated to infinite aspect ratio (fit to AR 16, 32, 64) it is 6.2175 per
  radian, −1.05 % from 2π, against Claude's 1 % limit. Stopped without tuning.
- **Refinement study, run on the user's decision** (aspect ratio 16, `verification/steady_lift_slope/output/`):
  - spanwise refinement converges at an observed order rising to 0.95, chordwise at about 2;
  - spanwise refinement *lowers* the lift slope (5.4261 → 5.2814 per radian from 16 to 256 spanwise
    panels), so finer spanwise panels do not explain the shortfall from 2π.

  Check 2 is still FAILED, waiting for the user's decision.
- **Not started:** `Wake.jl`.

### 2026-12-23 (4): Task 04, Julia package skeleton and `Geometry.jl`

- **User decisions (Task 03 questions):**
  - The theory document was replaced by the new version, which has the frame paragraph and a
    pivot at x_p behind the leading edge.
  - The gust axis mapping is intended (divergence-free); the question is closed. `Disturbance.jl`
    gets a zero-divergence test.
  - The physical values stay `null` until Zhong 2021's supplementary materials arrive.
  - The Julia project is approved.
- **Added:** `julia/SoRoGymSolver/` (`Project.toml`, `src/SoRoGymSolver.jl`, `src/Geometry.jl`,
  `test/runtests.jl`, `test/test_geometry.jl`; `Manifest.toml` written by `Pkg.test()`).
  - Julia 1.10.2 (the FLOWUnsteady version).
  - Dependencies: `LinearAlgebra` only, plus `Test` for the tests.
- **Run the Julia tests** from the repository root:
  `julia --project=julia/SoRoGymSolver -e 'using Pkg; Pkg.test()'`.
- **Tests:** 81 passed of 81 (`docs/test_logs/task04_julia_geometry.txt`). The surface velocity
  against a central difference shows observed order 1.99998.
- **Not started:** `Lattice.jl` (next module, CLAUDE.md section 5).
- **Open:** section 1 of this file still says the spring is "at its leading edge", while the theory
  document now has a pivot at x_p (user to decide); commit or ignore `Manifest.toml`.

### 2026-12-23 (3): Task 03, housekeeping (no solver code)

- **Theory document** is now in the repository at `docs/theory/sorogym_theory_tunable_stiffness_fin.md`
  (added by the user; Claude does not edit it). The references in sections 1, 4.1 and 7 now give that path.
- **User decisions:** `Box2D`, `pygame-ce` and `swig` stay in `requirements.txt` (the user's other
  code needs them). The observation space stays unbounded until the physical values are set.
  `freestream.jl` will be ported exactly as it is, axis mapping included, with a test against
  the original. The axis mapping is an open question for the user.
- **`pyproject.toml`** added (setuptools, package in `python/`, same pins as `requirements.txt`
  without the three lines above). `sorogym` is installed editable in `.venv`, so scripts no
  longer need `PYTHONPATH`: `.venv/bin/python -m sorogym.algorithms.<name> --output-directory <dir>`.
  Only the editable install is supported, because `config.py` finds `configs/` from the repository root.
  `pytest.ini` still holds the test settings.
- **`tests/test_sine_controller.py`:** the skip message names `SOFTZOO_PATH`.
- **Tests:** 19 passed, 6 warnings (`docs/test_logs/task03_pytest.txt`), stub backend, not physics.
  Details in `docs/CHANGES_REPORT.md` (session 2026-12-23 (2)).

### 2026-12-23 (2): Task 02, environment layer, built and tested with the stub backend

- **User decisions:** move to `python/sorogym/`, a `.venv` with CPU PyTorch, delete the
  SoftZoo and EvoGym clones that were inside the repository, undo Claude's commit `15e5436`.
  All four were done. The repository has no Claude commit; nothing is staged.
- **Layout now:** `python/sorogym/{backends,design,tasks,envs,controllers,algorithms}/` plus
  `config.py`; `configs/fin_base.yaml`; `tests/` (5 files); `pytest.ini`;
  `docs/{CHANGES_REPORT.md, generalized_alpha_coefficients_reference.py, tasks/, test_logs/}`;
  `julia/` (empty); `verification/convergence.py`; `backends/varflexi/` (unchanged, identical to `76562a3`).
- **References (read only, outside the repository):** SoftZoo `/home/dysco/Neeraj/softzoo`
  (`97919c4`) and EvoGym `/home/dysco/Neeraj/evogym` (`f63c649`). Files adapted from them
  keep the MIT notice: `tasks/base.py`, `controllers/sine.py`, `controllers/random.py`
  (SoftZoo); `envs/fin_env.py`, `envs/__init__.py`, `algorithms/codesign_loop.py` (EvoGym).
- **Environment:** `.venv/` (Python 3.10.12). Run the tests with `.venv/bin/python -m pytest`,
  and scripts with `PYTHONPATH=python .venv/bin/python -m sorogym.algorithms.<name> --output-directory <dir>`.
- **Tests:** 19 passed, 6 warnings (`docs/test_logs/task02_pytest.txt`). Stub backend, not physics.
- Physical values in `configs/fin_base.yaml` are still `null`. Details, deviations and open
  decisions are in `docs/CHANGES_REPORT.md` (session 2026-12-23).

### 2026-12-23: Two rules corrected (Task 02, part 0)

- **Section 2** rule "`backends/varflexi/` is read-only ..." and **section 8** rule
  "Nothing in the VarFlExI repository ... is changed from SoRoGym" were both replaced,
  word for word, with the user's text: the copy in `backends/varflexi/` may be changed one
  part at a time after the user approves each change (logged here and in
  `docs/CHANGES_REPORT.md`); the separate VarFlExI repository is changed only when the
  user asks for it.
- **Why:** neither earlier rule was what the user said. The read-only rule came from the
  withdrawn "what to keep from VarFlExI" report, and the section 8 wording was Claude's
  over-reading of "nothing in varflexi should be affected". SoRoGym is built from VarFlExI
  step by step, so the copy has to be changeable.
- Fact kept from the removed section 8 text: `backends/varflexi/` is still a byte-for-byte
  copy of VarFlExI commit `76562a3` (branch `final`). No backend file has been changed.
- Task file saved as `docs/tasks/TASK_02_environment_layer.md`.

### 2026-12-22 (2): Instructions replaced; VarFlExI left untouched

- **CLAUDE.md** now holds the user's "SoRoGym: instructions for Claude Code" (sections 1–7,
  word for word), plus section 8 with the user's standing instructions. These replace both
  versions of the "what to keep from VarFlExI" report. The entries below are kept as history.
- **VarFlExI repository restored:** tag `sorogym-base` deleted, branch `final` reset from
  `8b3a7f6` to `76562a3` (`git reset --keep`, untracked results untouched). Neither was ever
  pushed. The `run.sh` edit is gone, and `origin/final` was `76562a3` throughout.
- **`backends/varflexi/run.sh`** restored to the VarFlExI original. The backend is now
  identical to `76562a3`: all 325 files compared, 0 differences. This line still differs from
  the local commit `15e5436`, so it shows as modified in `git status`.
- **Not done yet; waiting for the user** (deletes and moves need approval, section 2):
  - move to the section 3 layout: `sorogym/` package → `python/sorogym/`,
    `sorogym/integrators/generalized_alpha.py` → `docs/generalized_alpha_coefficients_reference.py`,
    remove the empty `sorogym/{boundary,integrators,disturbances,diagnostics}/`, add `julia/`;
  - whether to undo the local commit `15e5436` (made by Claude before the no-commit rule);
  - choice of Python environment and Julia project setup;
  - the theory document "SoRoGym theory: tunable-stiffness fin" is not in the repository yet.

### 2026-12-22: Steps 1–3 of the report (second version)

- **VarFlExI repo** (`../VarFLEXI-rVPM-Fenics`, branch `final`): `run.sh` line 83 now reads
  `PROJECT_DIR="${FLOWUNSTEADY_PROJECT:-$(cd "$ROOT_DIR/.." && pwd)}"`. Committed as
  `8b3a7f6` on top of `76562a3` and tagged `sorogym-base`. **Not pushed.**
- **Cleanup in SoRoGym:** the VarFlExI folders that had been copied into the SoRoGym root
  (`config coupling figures fluid review solid studies verification`, 5,509 files, ~6.2 GB)
  were deleted. First, all 325 tracked files were checked byte for byte against the VarFlExI
  repo (identical), and the 5,188 extra files were checked: all were solver output
  (`studies/*/results/`: vtu, h5, xmf, pvd, csv, json, logs), `__pycache__`, PNG check
  copies (`studies/paper/figures/*/.cache/`) and large untracked design figures and a video
  in `figures/`. No untracked code (`.py`/`.jl`/`.sh`) was among them. Every deleted file
  still exists in the VarFlExI repo.
- **`backends/varflexi/`** was created from `git archive sorogym-base`: exactly 325 files (37 MB).
  The frozen MMS transfer baseline was copied back in (local only, see caveats).
- **Package skeleton:** `sorogym/{envs,boundary,integrators,disturbances,diagnostics}/` with
  `__init__.py`. Also `configs/ verification/ studies/common/ tests/ docs/`.
  The report's command block still says `fluid,body`, but its layout (second version) says
  `boundary/`. The layout was followed.
- **Copied:** `generalized_alpha_coefficients.py` → `sorogym/integrators/generalized_alpha.py`;
  `verification/mms_2/convergence.py` → `verification/convergence.py`. Both import cleanly
  (stdlib + numpy/matplotlib only).
- **`.gitignore`:** VarFlExI's patterns, with SoRoGym's existing `gym-env/` kept at the end.
- SoRoGym's own `README.md` and `requirements.txt` (gymnasium deps) were kept as they were.
- Not done yet: report step 4 of "Commands" (a short coupled `bash run.sh` from
  `backends/varflexi/`), and the pushes of both repos. Both wait for the user's go-ahead.
