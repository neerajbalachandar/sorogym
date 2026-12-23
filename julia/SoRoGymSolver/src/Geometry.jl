"""
    Geometry

Planform, vortex lattice, placement and surface velocity of the rigid fin
(CLAUDE.md section 4.1 item 1; Task 04 Part 2; theory document
`docs/theory/sorogym_theory_tunable_stiffness_fin.md`, sections "Scope" (frame paragraph),
"Fluid model" and "Fin dynamics").

Frames
- World frame (theory document, frame paragraph): x downstream, y along the span, z across
  the stream in the plane of the heave. The heave h moves the pivot along z; the pivot line is
  parallel to y and sits at X = 0.
- Body frame: chordwise coordinate s from the leading edge (s = 0) to the trailing edge
  (s = c), spanwise coordinate y from -b/2 to b/2, pivot line at s = x_p. Points are stored by
  their distance behind the pivot, x = s - x_p (negative ahead of it), with z = 0 on the fin.
- Placement: a body point (x, y, 0) goes to X = x cos θ, Y = y, Z = h - x sin θ. This is the
  rotation by θ about +y followed by the heave, exact for any angle. A positive θ (nose up)
  moves the leading edge to +z and the trailing edge to -z.

Array layout (column-major, the coordinate first)
- `panel_nodes[:, i, j]`, i = 1..N_c+1 chordwise, j = 1..N_s+1 spanwise: panel corners.
  Row i = 1 is the leading edge, row N_c+1 the trailing edge.
- `ring_nodes[:, i, j]`, same size: vortex-ring corners. Row i (i ≤ N_c) is at a quarter of
  panel i behind its leading edge; row N_c+1 is a quarter of the last panel behind the
  trailing edge (Katz and Plotkin 2001).
- `control_points[:, i, j]` and `normals[:, i, j]`, i = 1..N_c, j = 1..N_s: one per panel.
  The control point is at three quarters of the panel's chord length and at its mid-span.
"""
module Geometry

using LinearAlgebra

export FinPlanform, Lattice, PlacedLattice
export place, surface_velocity, body_point_velocity, pitch_rotation, body_to_world
export ring_corners, chordwise_positions

"""
    FinPlanform(chord, span, pivot_position)

Rectangular fin planform. `pivot_position` is the distance x_p of the pivot line behind the
leading edge; 0 is a leading-edge pivot. Requires chord > 0, span > 0 and
0 ≤ pivot_position ≤ chord.
"""
struct FinPlanform
    chord::Float64
    span::Float64
    pivot_position::Float64

    function FinPlanform(chord::Real, span::Real, pivot_position::Real)
        (isfinite(chord) && chord > 0) ||
            throw(ArgumentError("chord must be positive and finite, got $chord"))
        (isfinite(span) && span > 0) ||
            throw(ArgumentError("span must be positive and finite, got $span"))
        (isfinite(pivot_position) && 0 <= pivot_position <= chord) ||
            throw(ArgumentError("pivot position must lie on the chord " *
                                "(0 ≤ pivot_position ≤ chord = $chord), got $pivot_position"))
        return new(Float64(chord), Float64(span), Float64(pivot_position))
    end
end

"""
    chordwise_positions(chord, n_chordwise, spacing) -> Vector{Float64}

Chordwise coordinates s of the n_chordwise + 1 panel edges, from 0 to `chord`.
`:uniform` gives equal panels. `:cosine` gives s_k = (c/2)(1 - cos(π k / N_c)), which
clusters panels at the leading and trailing edges.
"""
function chordwise_positions(chord::Real, n_chordwise::Integer, spacing::Symbol)
    n_chordwise >= 1 || throw(ArgumentError("number of chordwise panels must be at least 1, got $n_chordwise"))
    k = 0:n_chordwise
    if spacing === :uniform
        s = chord .* k ./ n_chordwise
    elseif spacing === :cosine
        s = (chord / 2) .* (1 .- cospi.(k ./ n_chordwise))
    else
        throw(ArgumentError("chordwise spacing must be :uniform or :cosine, got :$spacing"))
    end
    s = collect(Float64, s)
    s[1] = 0.0
    s[end] = Float64(chord)
    return s
end

"""
    Lattice(planform, n_chordwise, n_spanwise; chordwise_spacing = :uniform)

Vortex lattice of N_c chordwise by N_s spanwise panels in the body frame. Spanwise spacing
is uniform. See the module documentation for the array layout.
"""
struct Lattice
    planform::FinPlanform
    n_chordwise::Int
    n_spanwise::Int
    chordwise_spacing::Symbol
    "chordwise coordinate s of the panel edges (length N_c + 1)"
    panel_chordwise_positions::Vector{Float64}
    "chordwise coordinate s of the ring edges (length N_c + 1)"
    ring_chordwise_positions::Vector{Float64}
    "spanwise coordinate y of the panel and ring edges (length N_s + 1)"
    spanwise_positions::Vector{Float64}
    "panel corners, body frame, 3 × (N_c + 1) × (N_s + 1)"
    panel_nodes::Array{Float64,3}
    "vortex-ring corners, body frame, 3 × (N_c + 1) × (N_s + 1)"
    ring_nodes::Array{Float64,3}
    "control points, body frame, 3 × N_c × N_s"
    control_points::Array{Float64,3}
    "unit normals, body frame (+z), 3 × N_c × N_s"
    normals::Array{Float64,3}
    "panel areas, N_c × N_s"
    panel_areas::Matrix{Float64}
end

function Lattice(planform::FinPlanform, n_chordwise::Integer, n_spanwise::Integer;
                 chordwise_spacing::Symbol = :uniform)
    n_spanwise >= 1 || throw(ArgumentError("number of spanwise panels must be at least 1, got $n_spanwise"))
    c, b, xp = planform.chord, planform.span, planform.pivot_position
    s = chordwise_positions(c, n_chordwise, chordwise_spacing)
    ds = diff(s)
    y = collect(Float64, range(-b / 2, b / 2; length = n_spanwise + 1))
    y[1], y[end] = -b / 2, b / 2
    dy = diff(y)

    # Ring edges: a quarter of each panel behind its leading edge; the last ring edge a
    # quarter of the last panel behind the trailing edge.
    s_ring = similar(s)
    for i in 1:n_chordwise
        s_ring[i] = s[i] + ds[i] / 4
    end
    s_ring[end] = s[end] + ds[end] / 4

    nc, ns = n_chordwise, n_spanwise
    panel_nodes = zeros(3, nc + 1, ns + 1)
    ring_nodes = zeros(3, nc + 1, ns + 1)
    for j in 1:ns+1, i in 1:nc+1
        panel_nodes[1, i, j] = s[i] - xp
        panel_nodes[2, i, j] = y[j]
        ring_nodes[1, i, j] = s_ring[i] - xp
        ring_nodes[2, i, j] = y[j]
    end

    control_points = zeros(3, nc, ns)
    normals = zeros(3, nc, ns)
    panel_areas = zeros(nc, ns)
    for j in 1:ns, i in 1:nc
        control_points[1, i, j] = s[i] + 3 * ds[i] / 4 - xp
        control_points[2, i, j] = (y[j] + y[j+1]) / 2
        normals[3, i, j] = 1.0
        panel_areas[i, j] = ds[i] * dy[j]
    end

    return Lattice(planform, nc, ns, chordwise_spacing, s, s_ring, y,
                   panel_nodes, ring_nodes, control_points, normals, panel_areas)
end

"""
    pitch_rotation(θ) -> Matrix{Float64}

Rotation by θ about +y: body (x, y, z) to world directions. Maps the body x axis to
(cos θ, 0, -sin θ) and the body normal +z to (sin θ, 0, cos θ).
"""
function pitch_rotation(θ::Real)
    sθ, cθ = sincos(θ)
    return [cθ 0.0 sθ; 0.0 1.0 0.0; -sθ 0.0 cθ]
end

"""
    body_to_world(points, h, θ) -> Array

Places body-frame points (first dimension the 3 coordinates, any further dimensions) in the
world frame: X = x cos θ + z sin θ, Y = y, Z = h - x sin θ + z cos θ. For fin points (z = 0)
this is X = x cos θ, Z = h - x sin θ.
"""
function body_to_world(points::AbstractArray{<:Real}, h::Real, θ::Real)
    size(points, 1) == 3 || throw(ArgumentError("points must have 3 coordinates in the first dimension"))
    R = pitch_rotation(θ)
    flat = reshape(points, 3, :)
    placed = R * flat
    placed[3, :] .+= h
    return reshape(placed, size(points))
end

"""
    PlacedLattice

The lattice placed in the world frame for a heave `heave` and pitch angle `pitch_angle`.
Same array layout as `Lattice`.
"""
struct PlacedLattice
    heave::Float64
    pitch_angle::Float64
    panel_nodes::Array{Float64,3}
    ring_nodes::Array{Float64,3}
    control_points::Array{Float64,3}
    normals::Array{Float64,3}
end

"""
    place(lattice, h, θ) -> PlacedLattice

Ring corners, panel corners, control points and normals in the world frame for heave h and
pitch angle θ (rigid rotation about the pivot line, exact for large angles).
"""
function place(lattice::Lattice, h::Real, θ::Real)
    R = pitch_rotation(θ)
    normals = reshape(R * reshape(lattice.normals, 3, :), size(lattice.normals))
    return PlacedLattice(Float64(h), Float64(θ),
                         body_to_world(lattice.panel_nodes, h, θ),
                         body_to_world(lattice.ring_nodes, h, θ),
                         body_to_world(lattice.control_points, h, θ),
                         normals)
end

"""
    surface_velocity(lattice, h, θ, hdot, θdot) -> Array{Float64,3}

World-frame velocity of every control point, 3 × N_c × N_s, for heave rate ḣ and pitch
rate θ̇: Ẋ = -x sin θ · θ̇, Ẏ = 0, Ż = ḣ - x cos θ · θ̇, with x the distance behind the
pivot. The heave h does not enter; it is an argument so that the call matches `place`.
"""
function surface_velocity(lattice::Lattice, h::Real, θ::Real, hdot::Real, θdot::Real)
    return body_point_velocity(lattice.control_points, h, θ, hdot, θdot)
end

"""
    body_point_velocity(points, h, θ, hdot, θdot) -> Array

World-frame velocity of body-frame points (first dimension the 3 coordinates) of the rigid
fin: v = ḣ e_z + θ̇ e_y × (R(θ) p), the heave of the pivot plus the rotation about the pivot
line. For a fin point (x, y, 0) this is Ẋ = -x sin θ · θ̇, Ẏ = 0, Ż = ḣ - x cos θ · θ̇.
Added in Task 05 so that the loads can evaluate the fin velocity at segment midpoints.
"""
function body_point_velocity(points::AbstractArray{<:Real}, h::Real, θ::Real, hdot::Real, θdot::Real)
    size(points, 1) == 3 || throw(ArgumentError("points must have 3 coordinates in the first dimension"))
    offset = pitch_rotation(θ) * reshape(points, 3, :)   # world offset from the pivot
    velocity = zeros(size(offset))
    for k in axes(offset, 2)
        velocity[1, k] = θdot * offset[3, k]
        velocity[3, k] = hdot - θdot * offset[1, k]
    end
    return reshape(velocity, size(points))
end

"""
    ring_corners(nodes, i, j) -> Matrix{Float64}

The four corners of vortex ring (i, j) as the columns of a 3 × 4 matrix, from `ring_nodes`
of a `Lattice` or a `PlacedLattice`. Order: front at y_j, front at y_{j+1}, back at y_{j+1},
back at y_j. In the body frame the front segment runs along +y.
"""
function ring_corners(nodes::AbstractArray{<:Real,3}, i::Integer, j::Integer)
    return hcat(nodes[:, i, j], nodes[:, i, j+1], nodes[:, i+1, j+1], nodes[:, i+1, j])
end

end # module Geometry
