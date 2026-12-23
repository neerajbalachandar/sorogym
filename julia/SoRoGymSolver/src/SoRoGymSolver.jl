"""
    SoRoGymSolver

Solver of SoRoGym for the tunable-stiffness fin (CLAUDE.md section 4.1, theory document
`docs/theory/sorogym_theory_tunable_stiffness_fin.md`). One file per module; each module is
added here as it is built and tested (CLAUDE.md section 5). Built so far: `Geometry`,
`VortexLattice` (file `Lattice.jl`) and the steady part of `Loads`.
"""
module SoRoGymSolver

include("Geometry.jl")
using .Geometry
include("Lattice.jl")
using .VortexLattice
include("Loads.jl")
using .Loads

export FinPlanform, Lattice, PlacedLattice
export place, surface_velocity, body_point_velocity, pitch_rotation, body_to_world
export ring_corners, chordwise_positions

export DEFAULT_CUTOFF_RADIUS
export segment_velocity, ring_velocity, induced_velocity, ring_corner_array
export SteadyTestWake, wake_ring_nodes
export SegmentSystem, segment_system, net_segment_strengths, segments_velocity
export influence_matrix, right_hand_side, solve_ring_strengths, ring_index

export SteadyLoads, steady_loads

end # module SoRoGymSolver
