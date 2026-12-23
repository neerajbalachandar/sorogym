# SoRoGym changes report

Kept as CLAUDE.md section 7 asks. Newest session first. Only what was actually done and
run is reported, and every number is copied from the output file named next to it.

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
