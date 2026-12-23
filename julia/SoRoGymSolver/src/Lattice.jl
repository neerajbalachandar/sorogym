"""
    VortexLattice

Vortex-ring lattice of the fin (CLAUDE.md section 4.1 item 2; Task 05 Part 1; theory document
`docs/theory/sorogym_theory_tunable_stiffness_fin.md`, section "Fluid model"; Katz and
Plotkin 2001, sections 10.4.5 and 12.3). The module is called `VortexLattice` because
`Geometry` already exports the type `Lattice`.

Sign convention
- A segment of strength Γ from point a to point b induces, by the Biot–Savart law,
  u = Γ/(4π) (r1 × r2)/|r1 × r2|² · r0 · (r1/|r1| − r2/|r2|), with r1 = p − a, r2 = p − b,
  r0 = b − a (Katz and Plotkin, eq. 10.115).
- Rings use the corner order of `Geometry.ring_corners`: front at y_j, front at y_{j+1}, back at
  y_{j+1}, back at y_j, so the front segment runs along +y in the body frame. With a free
  stream along +x, a positive ring strength then carries Kutta–Joukowski lift ρ Γ (U e_x × e_y)
  = +z on its front segment, and induces downwash (−z) inside the ring.

Regularization (cutoff)
- The kernel replaces |r1 × r2|² by |r1 × r2|² + δ² |r0|², which is d² → d² + δ² for the
  distance d from the segment's line. Points on the line, including the midpoints of collinear
  neighbouring segments, get zero velocity instead of 0/0. A point that coincides with an
  end point gets zero.
- δ is the argument `cutoff_radius`, in metres, default `DEFAULT_CUTOFF_RADIUS` = 1e-8 m. That is
  far below any panel size used here (test chords 0.08 to 1 m, at most 256 panels), so it
  changes velocities by about (δ/d)² ≤ 1e-9 and only regularizes points on a segment's line.

Indexing
- Ring (i, j), i = 1..N_c chordwise from the leading edge and j = 1..N_s spanwise, is unknown
  number k = i + (j − 1) N_c (column-major, the same as `vec` of an N_c × N_s matrix).
"""
module VortexLattice

using LinearAlgebra
using ..Geometry

export DEFAULT_CUTOFF_RADIUS
export segment_velocity, ring_velocity, induced_velocity, ring_corner_array
export SteadyTestWake, wake_ring_nodes
export SegmentSystem, segment_system, net_segment_strengths, segments_velocity
export influence_matrix, right_hand_side, solve_ring_strengths, ring_index

"Default cutoff radius δ of the regularized segment kernel, in metres (see the module documentation)."
const DEFAULT_CUTOFF_RADIUS = 1.0e-8

"Unknown number of ring (i, j) in a lattice with N_c chordwise rings."
ring_index(i::Integer, j::Integer, n_chordwise::Integer) = i + (j - 1) * n_chordwise

# Regularized Biot–Savart kernel of a unit-strength segment from a to b at point p.
@inline function _segment_kernel(px, py, pz, ax, ay, az, bx, by, bz, cutoff_squared)
    r1x, r1y, r1z = px - ax, py - ay, pz - az
    r2x, r2y, r2z = px - bx, py - by, pz - bz
    r0x, r0y, r0z = bx - ax, by - ay, bz - az
    n1 = sqrt(r1x^2 + r1y^2 + r1z^2)
    n2 = sqrt(r2x^2 + r2y^2 + r2z^2)
    length_squared = r0x^2 + r0y^2 + r0z^2
    if n1 == 0 || n2 == 0 || length_squared == 0
        return 0.0, 0.0, 0.0
    end
    cx = r1y * r2z - r1z * r2y
    cy = r1z * r2x - r1x * r2z
    cz = r1x * r2y - r1y * r2x
    denominator = cx^2 + cy^2 + cz^2 + cutoff_squared * length_squared
    if denominator == 0
        return 0.0, 0.0, 0.0
    end
    k = (r0x * (r1x / n1 - r2x / n2) + r0y * (r1y / n1 - r2y / n2) + r0z * (r1z / n1 - r2z / n2)) /
        (4π * denominator)
    return k * cx, k * cy, k * cz
end

"""
    segment_velocity(point, start, finish, strength = 1.0; cutoff_radius = DEFAULT_CUTOFF_RADIUS)

Velocity induced at `point` by a straight vortex segment from `start` to `finish` with
circulation `strength` along that direction (regularized Biot–Savart; see the module documentation).
"""
function segment_velocity(point::AbstractVector, start::AbstractVector, finish::AbstractVector,
                          strength::Real = 1.0; cutoff_radius::Real = DEFAULT_CUTOFF_RADIUS)
    u = _segment_kernel(point[1], point[2], point[3], start[1], start[2], start[3],
                        finish[1], finish[2], finish[3], cutoff_radius^2)
    return strength .* [u[1], u[2], u[3]]
end

"""
    ring_velocity(point, corners, strength = 1.0; cutoff_radius = DEFAULT_CUTOFF_RADIUS)

Velocity induced at `point` by a vortex ring with corners the 4 columns of `corners` (in
the order of `Geometry.ring_corners`): the sum of its four segments.
"""
function ring_velocity(point::AbstractVector, corners::AbstractMatrix, strength::Real = 1.0;
                       cutoff_radius::Real = DEFAULT_CUTOFF_RADIUS)
    u = zeros(3)
    for a in 1:4
        b = a == 4 ? 1 : a + 1
        u .+= segment_velocity(point, view(corners, :, a), view(corners, :, b), strength;
                               cutoff_radius = cutoff_radius)
    end
    return u
end

"""
    ring_corner_array(ring_nodes) -> Array{Float64,3}

Corners of every ring of a ring-node grid (3 × (n + 1) × (m + 1)) as a 3 × 4 × (n m) array,
ring k = i + (j − 1) n.
"""
function ring_corner_array(ring_nodes::AbstractArray{<:Real,3})
    n, m = size(ring_nodes, 2) - 1, size(ring_nodes, 3) - 1
    corners = zeros(3, 4, n * m)
    for j in 1:m, i in 1:n
        corners[:, :, ring_index(i, j, n)] = ring_corners(ring_nodes, i, j)
    end
    return corners
end

"""
    induced_velocity(corners, strengths, points; cutoff_radius = DEFAULT_CUTOFF_RADIUS) -> Matrix

Velocity induced at the columns of `points` (3 × P) by the rings `corners` (3 × 4 × M) with
`strengths` (length M). Returns 3 × P.
"""
function induced_velocity(corners::AbstractArray{<:Real,3}, strengths::AbstractVector,
                          points::AbstractMatrix; cutoff_radius::Real = DEFAULT_CUTOFF_RADIUS)
    size(corners, 3) == length(strengths) || throw(ArgumentError("one strength per ring is needed"))
    δ2 = cutoff_radius^2
    velocity = zeros(3, size(points, 2))
    for p in axes(points, 2)
        px, py, pz = points[1, p], points[2, p], points[3, p]
        ux = uy = uz = 0.0
        for k in axes(corners, 3)
            g = strengths[k]
            g == 0 && continue
            for a in 1:4
                b = a == 4 ? 1 : a + 1
                vx, vy, vz = _segment_kernel(px, py, pz, corners[1, a, k], corners[2, a, k], corners[3, a, k],
                                             corners[1, b, k], corners[2, b, k], corners[3, b, k], δ2)
                ux += g * vx; uy += g * vy; uz += g * vz
            end
        end
        velocity[1, p], velocity[2, p], velocity[3, p] = ux, uy, uz
    end
    return velocity
end

"""
    SteadyTestWake(lattice; length_in_chords = 1000)

**Steady test wake, for the steady checks of Task 05 only; replaced by rVPM particles in the
Wake task.** One ring per spanwise strip, attached to the back segment of the last chordwise
ring row (a quarter of the last panel behind the trailing edge), extending
`length_in_chords` chords downstream along +x in the world frame. Its strength equals the
last bound ring of its strip (steady Kutta condition), so it enters the influence matrix
through the column of that ring.
"""
struct SteadyTestWake
    length::Float64
end
SteadyTestWake(lattice::Lattice; length_in_chords::Real = 1000) =
    SteadyTestWake(length_in_chords * lattice.planform.chord)

"""
    wake_ring_nodes(wake, placed) -> Array{Float64,3}

Ring nodes of the steady test wake, 3 × 2 × (N_s + 1): row 1 is the placed back segment of
the last bound ring row, row 2 the same points moved `wake.length` along +x.
"""
function wake_ring_nodes(wake::SteadyTestWake, placed::PlacedLattice)
    front = placed.ring_nodes[:, end, :]
    back = copy(front)
    back[1, :] .+= wake.length
    nodes = zeros(3, 2, size(front, 2))
    nodes[:, 1, :] = front
    nodes[:, 2, :] = back
    return nodes
end

"""
    SegmentSystem

Every distinct straight segment of the bound lattice (and of the steady test wake, if
given), each with the bound rings that share it.
- `starts`, `finishes`: 3 × M end points; the direction is the segment's positive direction
  (transverse segments along +y in the body frame, chordwise segments from front to back).
- `rings`, `signs`: for segment m, the unknowns k (ring numbers) and signs ±1 with which
  Γ_k adds to the segment's net strength.
- `bound`: true for segments on the fin (these carry Kutta–Joukowski force); false for the wake.
- `kind`: `:transverse`, `:chordwise`, `:wake_chordwise` or `:wake_far`.
- `row`, `column`: node indices (i, j) of the segment's start in the lattice (or wake) grid.

Net strengths (Task 05 Part 2): transverse segment (i, j) carries Γ_ij − Γ_(i−1)j along +y,
the leading-edge segment Γ_1j, and the trailing-edge segment (i = N_c + 1) −Γ_(N_c)j plus the
wake ring's strength, which is zero for the steady test wake. Chordwise segment (i, j) carries
Γ_i(j−1) − Γ_ij from front to back (the spanwise difference).
"""
struct SegmentSystem
    starts::Matrix{Float64}
    finishes::Matrix{Float64}
    rings::Vector{Vector{Int}}
    signs::Vector{Vector{Float64}}
    bound::BitVector
    kind::Vector{Symbol}
    row::Vector{Int}
    column::Vector{Int}
    n_chordwise::Int
    n_spanwise::Int
end

"""
    segment_system(placed; wake = nothing) -> SegmentSystem

Segments of the placed lattice, plus those of a `SteadyTestWake` tied to the last ring row.
"""
function segment_system(placed::PlacedLattice; wake::Union{Nothing,SteadyTestWake} = nothing)
    nodes = placed.ring_nodes
    nc, ns = size(nodes, 2) - 1, size(nodes, 3) - 1
    starts, finishes = Vector{Float64}[], Vector{Float64}[]
    rings, signs = Vector{Int}[], Vector{Float64}[]
    bound, kind, row, column = Bool[], Symbol[], Int[], Int[]
    function add!(a, b, rs, ss, is_bound, k, i, j)
        push!(starts, a); push!(finishes, b); push!(rings, rs); push!(signs, ss)
        push!(bound, is_bound); push!(kind, k); push!(row, i); push!(column, j)
    end
    # Transverse segments: node (i, j) to (i, j + 1).
    for j in 1:ns, i in 1:nc+1
        rs, ss = Int[], Float64[]
        if i <= nc
            push!(rs, ring_index(i, j, nc)); push!(ss, 1.0)
        end
        if i >= 2
            push!(rs, ring_index(i - 1, j, nc)); push!(ss, -1.0)
        end
        if i == nc + 1 && wake !== nothing
            # Front segment of the wake ring, strength tied to ring (N_c, j).
            push!(rs, ring_index(nc, j, nc)); push!(ss, 1.0)
        end
        add!(nodes[:, i, j], nodes[:, i, j+1], rs, ss, true, :transverse, i, j)
    end
    # Chordwise segments: node (i, j) to (i + 1, j).
    for j in 1:ns+1, i in 1:nc
        rs, ss = Int[], Float64[]
        if j >= 2
            push!(rs, ring_index(i, j - 1, nc)); push!(ss, 1.0)
        end
        if j <= ns
            push!(rs, ring_index(i, j, nc)); push!(ss, -1.0)
        end
        add!(nodes[:, i, j], nodes[:, i+1, j], rs, ss, true, :chordwise, i, j)
    end
    if wake !== nothing
        wnodes = wake_ring_nodes(wake, placed)
        # Wake chordwise legs: trailing-edge ring node j to the far node j.
        for j in 1:ns+1
            rs, ss = Int[], Float64[]
            if j >= 2
                push!(rs, ring_index(nc, j - 1, nc)); push!(ss, 1.0)
            end
            if j <= ns
                push!(rs, ring_index(nc, j, nc)); push!(ss, -1.0)
            end
            add!(wnodes[:, 1, j], wnodes[:, 2, j], rs, ss, false, :wake_chordwise, 1, j)
        end
        # Far transverse segments of the wake rings: far node j to j + 1 (the ring's back runs −y).
        for j in 1:ns
            add!(wnodes[:, 2, j], wnodes[:, 2, j+1], [ring_index(nc, j, nc)], [-1.0], false, :wake_far, 2, j)
        end
    end
    return SegmentSystem(reduce(hcat, starts), reduce(hcat, finishes), rings, signs,
                         BitVector(bound), kind, row, column, nc, ns)
end

"""
    net_segment_strengths(system, Γ) -> Vector{Float64}

Net strength of every segment of `system` for ring strengths Γ (N_c × N_s matrix or vector).
"""
function net_segment_strengths(system::SegmentSystem, Γ::AbstractArray)
    g = vec(Γ)
    strengths = zeros(size(system.starts, 2))
    for m in eachindex(strengths)
        for (k, s) in zip(system.rings[m], system.signs[m])
            strengths[m] += s * g[k]
        end
    end
    return strengths
end

"""
    segments_velocity(system, strengths, points; exclude = nothing, cutoff_radius) -> Matrix

Velocity at the columns of `points` (3 × P) induced by all segments with the given net
strengths. If `exclude[p]` is a segment number, that segment is left out for point p (used for
the velocity at a segment's own midpoint).
"""
function segments_velocity(system::SegmentSystem, strengths::AbstractVector, points::AbstractMatrix;
                           exclude::Union{Nothing,AbstractVector{<:Integer}} = nothing,
                           cutoff_radius::Real = DEFAULT_CUTOFF_RADIUS)
    δ2 = cutoff_radius^2
    A, B = system.starts, system.finishes
    velocity = zeros(3, size(points, 2))
    for p in axes(points, 2)
        px, py, pz = points[1, p], points[2, p], points[3, p]
        skip = exclude === nothing ? 0 : exclude[p]
        ux = uy = uz = 0.0
        for m in eachindex(strengths)
            (m == skip || strengths[m] == 0) && continue
            vx, vy, vz = _segment_kernel(px, py, pz, A[1, m], A[2, m], A[3, m], B[1, m], B[2, m], B[3, m], δ2)
            g = strengths[m]
            ux += g * vx; uy += g * vy; uz += g * vz
        end
        velocity[1, p], velocity[2, p], velocity[3, p] = ux, uy, uz
    end
    return velocity
end

"""
    influence_matrix(placed; wake = nothing, cutoff_radius = DEFAULT_CUTOFF_RADIUS) -> Matrix

A[p, k]: normal velocity at control point p due to bound ring k of unit strength, plus, with
a `SteadyTestWake`, the wake ring tied to it. Size N_c N_s × N_c N_s. Built segment by
segment: each distinct segment is evaluated once at each control point and added to the
columns of the rings that share it.
"""
function influence_matrix(placed::PlacedLattice; wake::Union{Nothing,SteadyTestWake} = nothing,
                          cutoff_radius::Real = DEFAULT_CUTOFF_RADIUS)
    system = segment_system(placed; wake = wake)
    nc, ns = system.n_chordwise, system.n_spanwise
    n = nc * ns
    points = reshape(placed.control_points, 3, n)
    normals = reshape(placed.normals, 3, n)
    δ2 = cutoff_radius^2
    A = zeros(n, n)
    S, F = system.starts, system.finishes
    for m in axes(S, 2)
        rings, signs = system.rings[m], system.signs[m]
        isempty(rings) && continue
        # The trailing-edge segment with the steady wake has net coefficient zero for its ring.
        coefficient = Dict{Int,Float64}()
        for (k, s) in zip(rings, signs)
            coefficient[k] = get(coefficient, k, 0.0) + s
        end
        filter!(kv -> kv[2] != 0, coefficient)
        isempty(coefficient) && continue
        ks = collect(keys(coefficient))
        cs = [coefficient[k] for k in ks]
        for p in 1:n
            vx, vy, vz = _segment_kernel(points[1, p], points[2, p], points[3, p],
                                         S[1, m], S[2, m], S[3, m], F[1, m], F[2, m], F[3, m], δ2)
            vn = vx * normals[1, p] + vy * normals[2, p] + vz * normals[3, p]
            for q in eachindex(ks)
                A[p, ks[q]] += cs[q] * vn
            end
        end
    end
    return A
end

"""
    right_hand_side(placed, freestream, fin_velocity; given_velocity = nothing) -> Vector

r = −(u∞ + u_given − v_fin) · n at each control point (length N_c N_s). `freestream` is a
3-vector; `fin_velocity` and `given_velocity` are 3 × N_c × N_s (or 3 × N_c N_s). `fin_velocity`
comes from `Geometry.surface_velocity`; `given_velocity` is any extra velocity (the wake and
the gust in later tasks).
"""
function right_hand_side(placed::PlacedLattice, freestream::AbstractVector, fin_velocity::AbstractArray;
                         given_velocity::Union{Nothing,AbstractArray} = nothing)
    normals = reshape(placed.normals, 3, :)
    n = size(normals, 2)
    v = reshape(fin_velocity, 3, n)
    u = given_velocity === nothing ? nothing : reshape(given_velocity, 3, n)
    r = zeros(n)
    for p in 1:n
        relative = (freestream[1] - v[1, p], freestream[2] - v[2, p], freestream[3] - v[3, p])
        if u !== nothing
            relative = (relative[1] + u[1, p], relative[2] + u[2, p], relative[3] + u[3, p])
        end
        r[p] = -(relative[1] * normals[1, p] + relative[2] * normals[2, p] + relative[3] * normals[3, p])
    end
    return r
end

"""
    solve_ring_strengths(A, r, n_chordwise, n_spanwise) -> Matrix

Solves A Γ = r with a dense LU factorization and returns Γ as an N_c × N_s matrix.
"""
function solve_ring_strengths(A::AbstractMatrix, r::AbstractVector, n_chordwise::Integer, n_spanwise::Integer)
    Γ = lu(A) \ r
    return reshape(Γ, n_chordwise, n_spanwise)
end

end # module VortexLattice
