# Task 05: vortex lattice and steady loads

Put this file in `docs/tasks/` and tell Claude Code:
"Read CLAUDE.md, then do docs/tasks/TASK_05_lattice_steady.md."
All rules of CLAUDE.md hold. This task writes `Lattice.jl` and the steady part of
`Loads.jl`, with their tests. It does not start the wake, the unsteady term or the
LESP estimate.

## Part 0: answers to the questions of Task 04

1. **CLAUDE.md section 1:** reword "at its leading edge" to "at a pivot a distance
   x_p behind its leading edge (x_p = 0 is a leading-edge pivot)", to match the theory
   document. Log the change.
2. **`julia/SoRoGymSolver/Manifest.toml`:** keep it committed. SoRoGym is an
   application, not a library, so the manifest pins the exact versions (FLOWVPM
   included, once added). Do not put it in `.gitignore`.

## Part 1: `Lattice.jl`

Follow the theory document, section "Fluid model", and Katz and Plotkin (2001).

1. **Segment kernel.** Velocity induced at a point by a straight vortex segment of
   unit strength, with a small cutoff so that points on or near the segment give a
   finite value (cutoff radius an argument with a documented default). Document the
   sign: for the ring corner order of `Geometry.ring_corners` (front segment along +y
   in the body frame) a positive ring strength gives +z lift with a free stream along
   +x, and downwash inside the ring.
2. **Ring velocity** as the sum of its four segments, and an `induced_velocity`
   function for any set of rings with strengths at any set of points.
3. **Influence matrix** A, size N_c N_s × N_c N_s: the normal velocity at each control
   point due to each bound ring of unit strength, plus the rings of a given wake.
4. **Right-hand side** r = −(u∞ + u_given − v_fin) · n at each control point, where
   u_given is any extra velocity passed in (the wake and the gust later) and v_fin
   comes from `Geometry.surface_velocity`.
5. **Steady wake, for this task's checks only.** One wake ring per spanwise strip,
   attached to the trailing-edge ring row, carrying the strength of the last chordwise
   ring in that strip (the steady Kutta condition), and extending a long, documented
   distance downstream along +x (for example 1000 chords). Mark it clearly as the
   steady test wake, replaced by particles in the Wake task.
6. Solve A Γ = r with a dense solver.

## Part 2: steady part of `Loads.jl`

As in the theory document, section "Loads and added mass", first part only:

- The net strength of every bound segment. A transverse segment shared by rings
  (i−1, j) and (i, j) carries Γ_ij − Γ_(i−1)j, the leading-edge segment Γ_1j, and the
  chordwise segments the spanwise differences. The trailing-edge segment carries
  Γ_Ncj minus the wake ring's strength, which is zero in steady flow.
- Kutta–Joukowski force ρ g (u_rel × l) on every segment, with u_rel the velocity
  relative to the fin at the segment's midpoint: free stream plus the velocity of all
  rings except that segment itself, minus the fin's surface velocity there.
- Total force, the moment about the pivot line (positive nose up) and the force
  across the stream.

Do not add the unsteady term. It comes with the Theodorsen check.

## Part 3: tests

1. **Symmetry and linearity:** at zero angle of attack the lift is zero to round-off.
   The spanwise load is symmetric. Lift is linear in small angles (check 1° and 2°).
2. **Lift slope, verification check 2 of CLAUDE.md:** a flat rectangular plate at
   2° at aspect ratios 4, 8, 16, 32 and 64.
   - The lift slope increases with aspect ratio.
   - It stays below the elliptic-wing value 2π AR/(AR + 2) at each aspect ratio,
     since a rectangular wing is less efficient.
   - Extrapolated to infinite aspect ratio, it tends to 2π per radian.
   - Report the numbers in a table.
3. **Lattice refinement:** at one aspect ratio (16), refine N_c and N_s and report
   the observed order of the lift slope with `verification/convergence.py`.
4. **Cutoff insensitivity:** the lift changes by less than a stated small fraction
   when the cutoff radius is divided by 10.
5. **Moment check:** for a flat plate at small angle and high aspect ratio, the
   centre of pressure is near the quarter chord. Report its position as a fraction
   of the chord.
6. **Kutta–Joukowski against normal force:** the lift from the segment forces agrees
   with the normal-force sum of the panels' pressure jumps (ring-strength differences
   times free-stream speed over panel length), to within discretization error.

Put the lift-slope and refinement studies in `verification/steady_lift_slope/`,
each with its script and output. Unit tests go in `julia/SoRoGymSolver/test/`.

## Part 4: report

Update `docs/CHANGES_REPORT.md` and the CLAUDE.md update log, save the test output
to `docs/test_logs/task05_lattice_steady.txt`, and copy every reported number from
an output file. If check 2 fails, stop and report it without tuning. Do not start
`Wake.jl`.
