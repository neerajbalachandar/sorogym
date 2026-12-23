"""
    Loads

Fluid loads on the fin (CLAUDE.md section 4.1 item 5; theory document
`docs/theory/sorogym_theory_tunable_stiffness_fin.md`, section "Loads and added mass").
**Task 05 writes the steady part only**: the Kutta–Joukowski force on every bound segment.
The unsteady panel term ρ A_k (dΓ_k/dt) n_k is added later, together with the Theodorsen check.

- Net segment strengths come from `VortexLattice.SegmentSystem` (transverse segments: chordwise
  ring differences; chordwise segments: spanwise differences; the trailing-edge segment: the
  last ring minus the wake ring, zero with the steady test wake).
- Force on a segment of net strength g and vector l (its positive direction):
  F = ρ g (u_rel × l), with u_rel at the segment's midpoint = free stream + given velocity +
  velocity of all segments except the segment itself − fin velocity at the midpoint.
- Moment about the pivot line (through X = 0, Z = h, parallel to y): the y component of
  Σ (r − r_pivot) × F. A rotation about +y is a positive (nose-up) pitch angle, so this is
  positive nose up. A lift force behind the pivot gives a negative (nose-down) moment.
- Force across the stream: the z component of the total force.
"""
module Loads

using LinearAlgebra
using ..Geometry
using ..VortexLattice

export SteadyLoads, steady_loads

"""
    SteadyLoads

Result of `steady_loads`. Forces in newtons, moment in newton metres (for SI inputs).
- `total_force`: 3-vector, sum over bound segments.
- `moment_about_pivot`: positive nose up.
- `force_across_stream`: z component of `total_force`.
- `segment_forces`, `segment_midpoints`: 3 × M for the bound segments `bound_segments` of `system`.
- `segment_strengths`: net strengths of all segments of `system`.
"""
struct SteadyLoads
    total_force::Vector{Float64}
    moment_about_pivot::Float64
    force_across_stream::Float64
    segment_forces::Matrix{Float64}
    segment_midpoints::Matrix{Float64}
    segment_strengths::Vector{Float64}
    bound_segments::Vector{Int}
    system::SegmentSystem
end

"""
    steady_loads(lattice, placed, Γ; density, freestream, wake = nothing, heave_rate = 0,
                 pitch_rate = 0, given_velocity = nothing, cutoff_radius = DEFAULT_CUTOFF_RADIUS)

Kutta–Joukowski loads of the placed lattice with ring strengths Γ (N_c × N_s). `freestream`
is a 3-vector. `given_velocity`, if given, is 3 × M_bound at the bound-segment midpoints in the
order of `bound_segments`. The fin velocity at the midpoints comes from the heave and pitch
rates through `Geometry.body_point_velocity`.
"""
function steady_loads(lattice::Lattice, placed::PlacedLattice, Γ::AbstractArray;
                      density::Real, freestream::AbstractVector,
                      wake::Union{Nothing,SteadyTestWake} = nothing,
                      heave_rate::Real = 0.0, pitch_rate::Real = 0.0,
                      given_velocity::Union{Nothing,AbstractMatrix} = nothing,
                      cutoff_radius::Real = DEFAULT_CUTOFF_RADIUS)
    system = segment_system(placed; wake = wake)
    strengths = net_segment_strengths(system, Γ)
    bound_segments = findall(system.bound)
    starts = system.starts[:, bound_segments]
    finishes = system.finishes[:, bound_segments]
    midpoints = (starts .+ finishes) ./ 2
    induced = segments_velocity(system, strengths, midpoints; exclude = bound_segments,
                                cutoff_radius = cutoff_radius)
    # Fin velocity at the midpoints: back to the body frame, then the rigid-body velocity.
    h, θ = placed.heave, placed.pitch_angle
    offsets = copy(midpoints)
    offsets[3, :] .-= h
    body_midpoints = transpose(pitch_rotation(θ)) * offsets
    fin_velocity = body_point_velocity(body_midpoints, h, θ, heave_rate, pitch_rate)

    forces = zeros(3, length(bound_segments))
    total = zeros(3)
    moment = 0.0
    for (q, m) in enumerate(bound_segments)
        g = strengths[m]
        g == 0 && continue
        u = freestream .+ induced[:, q] .- fin_velocity[:, q]
        if given_velocity !== nothing
            u .+= given_velocity[:, q]
        end
        l = finishes[:, q] .- starts[:, q]
        f = density * g .* cross(u, l)
        forces[:, q] = f
        total .+= f
        rx, rz = midpoints[1, q], midpoints[3, q] - h
        moment += rz * f[1] - rx * f[3]
    end
    return SteadyLoads(total, moment, total[3], forces, midpoints, strengths, bound_segments, system)
end

end # module Loads
