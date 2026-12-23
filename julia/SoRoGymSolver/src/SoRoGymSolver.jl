"""
    SoRoGymSolver

Solver of SoRoGym for the tunable-stiffness fin (CLAUDE.md section 4.1, theory document
`docs/theory/sorogym_theory_tunable_stiffness_fin.md`). One file per module; each module is
added here as it is built and tested (CLAUDE.md section 5). Built so far: `Geometry`.
"""
module SoRoGymSolver

include("Geometry.jl")
using .Geometry

export FinPlanform, Lattice, PlacedLattice
export place, surface_velocity, pitch_rotation, body_to_world
export ring_corners, chordwise_positions

end # module SoRoGymSolver
