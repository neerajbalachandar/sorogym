# Task 04: Julia package and the geometry module

Put this file in `docs/tasks/` and tell Claude Code:
"Read CLAUDE.md, then do docs/tasks/TASK_04_julia_geometry.md."
All rules of CLAUDE.md hold. This task writes only the package skeleton and
`Geometry.jl`, with its tests. Nothing else.

## Part 0: answers to the open questions of Task 03

Record these in `docs/CHANGES_REPORT.md` and the CLAUDE.md update log.

1. **Theory document updated.** The user replaces
   `docs/theory/sorogym_theory_tunable_stiffness_fin.md` with the new version.
   Check that it is the new one: it has a paragraph starting "All parts of the
   solver use one frame". Changes: the pivot is a distance x_p behind the leading
   edge (x_p = 0 is a leading-edge pivot), a coordinate frame is defined, the sign
   of x in the fin equation is stated, a paragraph on the gust model is added, and
   the Zhong 2021 validation now says which values are missing from the paper.
2. **Gust axis mapping: intended, keep it.** Each component varies along an axis
   across itself, which keeps the gust divergence-free. Close this open question.
   When `Disturbance.jl` is written, add one test that the divergence of the gust
   is zero.
3. **Physical values stay `null` for now.** Zhong 2021's main text gives tendon
   tensions but not the fin geometry, mass, inertia, damping or a spring constant.
   The user will get the supplementary materials. Nothing in Tasks 04 to 09 needs
   these values: every verification case uses its own test geometry.
4. **Julia project approved**, as below.

## Part 1: package skeleton

```text
julia/SoRoGymSolver/
├── Project.toml        name, uuid, version 0.1.0, [compat] julia = the installed version
├── src/
│   ├── SoRoGymSolver.jl    module file: includes and exports
│   └── Geometry.jl
└── test/
    ├── runtests.jl
    └── test_geometry.jl
```

- Use the Julia version already installed with FLOWUnsteady. Record it in the report.
- Dependencies now: only standard libraries (`LinearAlgebra`, and `Test` for the
  tests). FLOWVPM 4.0.3 is added in the Wake task, not now.
- Tests run with `julia --project=julia/SoRoGymSolver -e 'using Pkg; Pkg.test()'`.
  Add a line to the report saying how to run them.

## Part 2: `Geometry.jl`

Follow the theory document, sections "Scope" (frame paragraph), "Fluid model"
and "Fin dynamics".

**Body frame.** Chordwise coordinate s from the leading edge (s = 0) to the
trailing edge (s = c); spanwise coordinate y from −b/2 to b/2; the pivot line at
s = x_p. The distance behind the pivot is x = s − x_p (negative ahead of it).

**Types.**
- `FinPlanform(chord, span, pivot_position)`, rectangular only. Check that
  chord and span are positive and that 0 ≤ pivot_position ≤ chord.
- `Lattice(planform, n_chordwise, n_spanwise; chordwise_spacing = :uniform)`.
  Allow `:uniform` and `:cosine` (cosine spacing clusters panels at the leading
  and trailing edges). Default `:uniform`.

**Panels and rings, in the body frame.** For each panel (i chordwise, j spanwise):
- panel corners from the spacing;
- vortex-ring front segment at a quarter of the panel's chord length behind the
  panel's leading edge; ring back segment at the next panel's quarter line; for
  the last chordwise row, a quarter of that panel's length behind the trailing
  edge (Katz and Plotkin 2001);
- control point at three quarters of the panel's chord length, at mid-span of
  the panel;
- unit normal (+z in the body frame at θ = 0) and panel area.

**Placement.** `place(lattice, h, θ)` returns all ring corners, control points
and normals in the world frame. A body point (x, y, 0) goes to
X = x cos θ, Y = y, Z = h − x sin θ, with the pivot at the world origin in X.
Exact for large angles: no small-angle approximation.

**Surface velocity.** `surface_velocity(lattice, h, θ, hdot, θdot)` returns the
velocity of every control point: Ẋ = −x sin θ · θ̇, Ẏ = 0,
Ż = ḣ − x cos θ · θ̇.

## Part 3: tests in `test_geometry.jl`

1. At θ = 0 and h = 0 the placed lattice equals the body-frame lattice.
2. Placement keeps every distance between points (rigid motion) at
   θ = 0.1, 0.6 and 1.2 rad.
3. Sign convention: for θ > 0 the leading edge moves to +z and the trailing edge
   to −z, when the pivot is between them.
4. Control points sit at three quarters of their panel, ring front segments at a
   quarter, for both spacings.
5. Panel areas sum to chord times span. Normals are unit vectors and turn with θ.
6. `surface_velocity` agrees with a central finite difference of `place` in time,
   for prescribed h(t) and θ(t) at a large angle, with the error falling as the
   time increment squared (check two increments).
7. Invalid planforms (negative chord, pivot outside the chord) raise errors.

## Part 4: report

Update `docs/CHANGES_REPORT.md` and the CLAUDE.md update log with the files
added, the Julia version, the test command and the test output (saved to
`docs/test_logs/task04_julia_geometry.txt`). Do not start `Lattice.jl`.
