# Task 06: Julia bridge and a kinematic test backend

Put this file in `docs/tasks/` and tell Claude Code:
"Read CLAUDE.md, then do docs/tasks/TASK_06_bridge_test_backend.md."
All rules of CLAUDE.md hold. Do this task only after Task 05 is closed (the
lifting-line comparison, condition (c′), is run and reported).

## Purpose

The physics solver is not finished: there is no particle wake, no unsteady term
and no coupled step yet. Animations, the environment and the training scripts can
still be tested end to end with a **test backend**. It uses the real Julia
geometry and steady lattice through the real bridge, but simplified everything
else. Nothing it produces is a physical result. Every output, frame and file it
makes carries the label `test backend, not physics`.

## Part 0: CLAUDE.md

Section 5 of CLAUDE.md puts the Python bridge last. Add to the update log that
the user moved the bridge forward to this task, for the test backend. The real
fin backend (`julia_fin`) still waits for the coupled step.

## Part 1: the bridge, `python/sorogym/bridge.py`

- Uses `juliacall`. Add `juliacall` to `requirements.txt` and `pyproject.toml`,
  pinned. Ask the user before installing.
- Starts Julia once per Python process, activates `julia/SoRoGymSolver`, and
  loads `SoRoGymSolver`. The Julia project path is found from the repository
  root, as `configs/` is.
- Passes arrays without copying where juliacall allows it, and converts results
  to NumPy arrays.
- Raises a clear error if Julia or the package cannot be loaded. Do not fall back
  to the stub silently.

## Part 2: Julia module `src/TestKinematics.jl`

A module for the test backend only. Its docstring starts with
"Test backend, not physics."

One call advances one flapping cycle in `steps_per_cycle` sub-steps and returns
one snapshot per sub-step.

1. **Heave** is prescribed: h(t) = r(t) h₀ sin(2πft). The ramp r(t) rises
   smoothly from 0 to 1 over the first `ramp_cycles` cycles.
2. **Pitch** comes from one of two modes, chosen in the configuration:
   - `prescribed`: θ(t) = r(t) θ₀ sin(2πft − φ), with θ₀ and φ from the configuration.
   - `oscillator`: the fin equation of the theory document with **no fluid
     moment**, I_p θ̈ + c θ̇ + k θ = S_p ḧ cos θ. Advance it with the
     generalized-alpha method (port of
     `docs/generalized_alpha_coefficients_reference.py`).
3. **Lattice at each sub-step:** place the fin (`Geometry.place`), take the
   surface velocity, and solve the steady lattice of Task 05 with the steady test
   wake and the fin velocity in the boundary condition. This gives the bound ring
   strengths and the loads (force across the stream, streamwise force, moment about
   the pivot). These loads are quasi-steady and are used only to fill the plots and
   the cycle summary.
4. **Test wake particles:**
   - At each sub-step, every spanwise strip releases one particle at its trailing
     edge, at the trailing edge's world position.
   - The particle's strength is minus the change of that strip's trailing-edge ring
     strength since the last sub-step (Kelvin bookkeeping).
   - Particles move with the free stream only, x += U∞ Δt. There is no induced
     velocity and no viscosity.
   - Particles farther than `test_wake_length_chords` behind the pivot are dropped.
   - Positions, strengths and release times are kept.
5. **Snapshot contents:** time, h, θ, ḣ, θ̇, panel corners in the world frame,
   ring strengths, the fin outline (side view: leading edge, pivot, trailing edge),
   particle positions and strengths, and the three loads.

## Part 3: Python backend `python/sorogym/backends/julia_test.py`

- `JuliaTestBackend` implements the `SolverBackend` protocol and is registered in
  `make_backend` as `julia_test`.
- `run_cycle` calls the Julia module. It returns a `CycleResult` from the
  snapshots, with cycle means of the streamwise force (as thrust), input power
  (F_h ḣ with F_h from the fin equation of the theory document), pitch amplitude,
  pitch phase lag behind the heave, and pivot moment. `energy_residual` is NaN,
  since there is no energy balance in the test backend.
- A new method, `snapshots()`, returns the last cycle's snapshots as NumPy
  arrays. It is not part of the protocol, and the environment calls it only when
  snapshot recording is on (Task 07).
- `state_arrays()` returns the last snapshot in the format the renderer uses now,
  with `label = "test backend, not physics"`.
- `write_vtk_during_evaluation` is ignored here. VTK output comes in Task 07.

## Part 4: configuration

Create `configs/fin_test_animation.yaml` for this backend. It holds explicit
test values: chord, span, pivot position, fin mass, first moment and inertia,
joint damping, stiffness range, free-stream speed, heave and frequency bounds,
N_c, N_s, `steps_per_cycle`, `ramp_cycles`, pitch mode, θ₀, φ and
`test_wake_length_chords`. Mark every value `# test value for animations, not
from data`. Leave `configs/fin_base.yaml` as it is, with its physical values null.

## Part 5: tests

1. The bridge loads the package, and a second load in the same process reuses it.
2. Placement from a snapshot equals `Geometry.place` for the same h and θ.
3. **Kelvin bookkeeping:** at every sub-step, the total trailing-edge ring strength
   of the fin plus the sum of all particle strengths released so far equals its
   starting value, to round-off. Count dropped particles in the sum too.
4. Prescribed mode reproduces θ₀ and φ, after the ramp, to within the sub-step
   resolution.
5. Oscillator mode with c = 0 and heave off keeps its energy to within the time
   integrator's error, and the error falls as the time step squared.
6. `FinEnv` with `backend = julia_test` passes both `check_env` checks.

Record wall time per cycle for the default test values in the report.

## Part 6: report

Update `docs/CHANGES_REPORT.md` and the CLAUDE.md update log, and save the test
output to `docs/test_logs/task06_bridge_test_backend.txt`. Do not start Task 07.
