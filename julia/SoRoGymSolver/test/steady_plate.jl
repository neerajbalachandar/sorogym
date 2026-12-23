# Helper for the steady checks of Task 05: a flat rectangular plate at a fixed angle of attack
# with the steady test wake, in a free stream along +x. Used by the unit tests and by the
# studies in verification/steady_lift_slope/. Test values only, not the Zhong 2021 fin.

using SoRoGymSolver

"""
    steady_flat_plate(; chord = 1.0, aspect_ratio, n_chordwise, n_spanwise, angle_of_attack,
                      pivot_position = 0.0, chordwise_spacing = :uniform, speed = 1.0,
                      density = 1.0, cutoff_radius = DEFAULT_CUTOFF_RADIUS)

Solves the steady lattice for a plate at pitch angle = angle of attack (radians; the plate
does not move) and returns a named tuple with the lattice, the placed lattice, the wake, Γ,
the loads and the lift coefficient (force across the stream over ½ ρ U² S).
"""
function steady_flat_plate(; chord = 1.0, aspect_ratio, n_chordwise, n_spanwise, angle_of_attack,
                           pivot_position = 0.0, chordwise_spacing = :uniform, speed = 1.0,
                           density = 1.0, cutoff_radius = DEFAULT_CUTOFF_RADIUS)
    span = aspect_ratio * chord
    lattice = Lattice(FinPlanform(chord, span, pivot_position), n_chordwise, n_spanwise;
                      chordwise_spacing = chordwise_spacing)
    placed = place(lattice, 0.0, angle_of_attack)
    wake = SteadyTestWake(lattice)
    freestream = [speed, 0.0, 0.0]
    A = influence_matrix(placed; wake = wake, cutoff_radius = cutoff_radius)
    r = right_hand_side(placed, freestream, surface_velocity(lattice, 0.0, angle_of_attack, 0.0, 0.0))
    Γ = solve_ring_strengths(A, r, n_chordwise, n_spanwise)
    loads = steady_loads(lattice, placed, Γ; density = density, freestream = freestream, wake = wake,
                         cutoff_radius = cutoff_radius)
    lift_coefficient = loads.force_across_stream / (0.5 * density * speed^2 * chord * span)
    return (; lattice, placed, wake, Γ, loads, lift_coefficient, A, r, freestream)
end

"""
    centre_of_pressure_fraction(result) -> Float64

Centre of pressure as a fraction of the chord from the leading edge: the point s on the chord
line at which the total force gives the moment about the pivot. With r(s') = s'(cos θ, 0,
−sin θ) behind the pivot, M = −s' (F · n), so s' = −M / (F · n).
"""
function centre_of_pressure_fraction(result)
    θ = result.placed.pitch_angle
    normal = [sin(θ), 0.0, cos(θ)]
    behind_pivot = -result.loads.moment_about_pivot / (result.loads.total_force' * normal)
    planform = result.lattice.planform
    return (planform.pivot_position + behind_pivot) / planform.chord
end

"""
    pressure_normal_force(result; density = 1.0, speed = 1.0) -> Float64

Normal force from the panels' pressure jumps, Δp_ij = ρ U (Γ_ij − Γ_(i−1)j) / Δc_i, times the
panel area Δc_i Δy_j (Katz and Plotkin 2001, section 12.3).
"""
function pressure_normal_force(result; density = 1.0, speed = 1.0)
    Γ = result.Γ
    dy = diff(result.lattice.spanwise_positions)
    total = 0.0
    for j in axes(Γ, 2), i in axes(Γ, 1)
        jump = i == 1 ? Γ[i, j] : Γ[i, j] - Γ[i-1, j]
        total += density * speed * jump * dy[j]
    end
    return total
end
