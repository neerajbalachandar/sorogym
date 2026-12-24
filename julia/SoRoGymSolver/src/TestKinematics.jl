"""
    TestKinematics

Test backend, not physics. This module exists only so that the bridge, the environment,
the animations and the training scripts can be tested end to end before the particle wake,
the unsteady loads and the coupled step exist (Task 06). Nothing it produces is a physical
result, and every output of it carries the label `test backend, not physics`.

What it does, per sub-step of a flapping cycle (Task 06 Part 2):
1. Heave is prescribed, h(t) = r(t) h₀ sin ψ, with ψ = 2π f (t − t₀) the phase within the
   cycle that started at t₀, and r(t) a smooth ramp (`smooth_ramp`) from 0 to 1 over the first
   `ramp_cycles` cycles. For a constant frequency ψ equals 2π f t − 2π n, so this is the
   task's h₀ sin(2π f t); restarting the phase each cycle keeps h continuous when the action
   changes the frequency between cycles.
2. Pitch is either prescribed, θ(t) = r(t) θ₀ sin(ψ − φ), or comes from the fin equation of
   the theory document **with no fluid moment**, I_p θ̈ + c θ̇ + k θ = S_p ḧ cos θ, advanced
   by the generalized-alpha method (Chung–Hulbert, old-state weights, ported from
   `docs/generalized_alpha_coefficients_reference.py`). At the start of every cycle the
   pitch acceleration is recomputed from this equation, because the stiffness and the heave
   of the new cycle may differ from those of the last one.
3. The fin is placed (`Geometry.place`) and the steady lattice of Task 05 is solved with the
   steady test wake and the fin velocity in the boundary condition. The quasi-steady
   Kutta–Joukowski loads (`Loads.steady_loads`) only fill plots and cycle summaries.
4. Test wake particles: each spanwise strip releases one particle per sub-step at the world
   position of its trailing-edge midpoint, with strength minus the change of the strip's
   trailing-edge ring strength since the last sub-step (Kelvin bookkeeping). Particles move
   with the free stream only, X += U∞ Δt (no induced velocity, no viscosity), and are dropped
   when they are farther than `wake_length` behind the pivot; the dropped strength is kept.

The disturbance (shear and travelling gust) is a test-only copy of the disturbance part of
`backends/varflexi/fluid/src/freestream.jl` (`test_disturbance_velocity`); it enters the
boundary condition and the loads only, not the particle motion. `Disturbance.jl` replaces it
later (CLAUDE.md section 4.1 item 8).
"""
module TestKinematics

using LinearAlgebra
using ..Geometry
using ..VortexLattice
using ..Loads
using ..Output

export TEST_BACKEND_LABEL
export TestParameters, TestDisturbance, TestState, CycleSnapshots
export create_test_state, run_test_cycle!, set_pitch_state!
export smooth_ramp, ramp_factor, ramped_sinusoid, heave_kinematics, pitch_kinematics
export test_disturbance_velocity, generalized_alpha_weights, oscillator_step
export oscillator_energy, alive_particle_strength, write_test_cycle_vtk

"Label carried by every output of this module."
const TEST_BACKEND_LABEL = "test backend, not physics"

# --------------------------------------------------------------------------- parameters

"""
    TestParameters(; chord, span, pivot_position, n_chordwise, n_spanwise, fin_mass,
                   first_moment_about_pivot, moment_of_inertia_about_pivot, joint_damping,
                   free_stream_speed, fluid_density, steps_per_cycle, ramp_cycles, pitch_mode,
                   pitch_amplitude, pitch_phase_lag, wake_length_chords, spectral_radius)

Test backend, not physics. Every value comes from the configuration
(`configs/fin_test_animation.yaml`). `pitch_mode` is "prescribed" or "oscillator".
"""
struct TestParameters
    lattice::Lattice
    fin_mass::Float64
    first_moment::Float64
    inertia::Float64
    joint_damping::Float64
    free_stream_speed::Float64
    density::Float64
    steps_per_cycle::Int
    ramp_cycles::Float64
    pitch_mode::Symbol
    pitch_amplitude::Float64
    pitch_phase_lag::Float64
    wake_length::Float64
    spectral_radius::Float64
end

function TestParameters(; chord::Real, span::Real, pivot_position::Real, n_chordwise::Integer,
                        n_spanwise::Integer, fin_mass::Real, first_moment_about_pivot::Real,
                        moment_of_inertia_about_pivot::Real, joint_damping::Real,
                        free_stream_speed::Real, fluid_density::Real, steps_per_cycle::Integer,
                        ramp_cycles::Real, pitch_mode::Union{AbstractString,Symbol},
                        pitch_amplitude::Real, pitch_phase_lag::Real, wake_length_chords::Real,
                        spectral_radius::Real)
    mode = Symbol(pitch_mode)
    mode in (:prescribed, :oscillator) ||
        throw(ArgumentError("pitch mode must be \"prescribed\" or \"oscillator\", got \"$pitch_mode\""))
    steps_per_cycle >= 4 || throw(ArgumentError("steps per cycle must be at least 4, got $steps_per_cycle"))
    ramp_cycles >= 0 || throw(ArgumentError("ramp cycles must not be negative, got $ramp_cycles"))
    fin_mass > 0 || throw(ArgumentError("fin mass must be positive, got $fin_mass"))
    moment_of_inertia_about_pivot > 0 ||
        throw(ArgumentError("moment of inertia about the pivot must be positive, got $moment_of_inertia_about_pivot"))
    joint_damping >= 0 || throw(ArgumentError("joint damping must not be negative, got $joint_damping"))
    free_stream_speed >= 0 || throw(ArgumentError("free-stream speed must not be negative, got $free_stream_speed"))
    fluid_density > 0 || throw(ArgumentError("fluid density must be positive, got $fluid_density"))
    wake_length_chords > 0 || throw(ArgumentError("test wake length must be positive, got $wake_length_chords"))
    0 <= spectral_radius <= 1 ||
        throw(ArgumentError("generalized-alpha spectral radius must lie in [0, 1], got $spectral_radius"))
    lattice = Lattice(FinPlanform(chord, span, pivot_position), n_chordwise, n_spanwise)
    return TestParameters(lattice, fin_mass, first_moment_about_pivot, moment_of_inertia_about_pivot,
                          joint_damping, free_stream_speed, fluid_density, steps_per_cycle,
                          ramp_cycles, mode, pitch_amplitude, pitch_phase_lag,
                          wake_length_chords * chord, spectral_radius)
end

# --------------------------------------------------------------------------- disturbance

"""
    TestDisturbance(gradient, oscillation, wavenumber, frequency, phase, reference)

Test-only disturbance: shear `gradient` (9 values, row-major), gust amplitudes `oscillation`
(3 values), `wavenumber` (3 values), gust `frequency` (hertz), `phase` (radian) and
`reference` point (3 values). The same parameters as VarFlExI's `freestream.jl`.
"""
struct TestDisturbance
    gradient::Matrix{Float64}
    oscillation::Vector{Float64}
    wavenumber::Vector{Float64}
    frequency::Float64
    phase::Float64
    reference::Vector{Float64}
    active::Bool
end

function TestDisturbance(gradient::AbstractVector, oscillation::AbstractVector,
                         wavenumber::AbstractVector, frequency::Real, phase::Real,
                         reference::AbstractVector)
    length(gradient) == 9 || throw(ArgumentError("the free-stream gradient must have 9 row-major values"))
    length(oscillation) == 3 || throw(ArgumentError("the free-stream oscillation must have 3 components"))
    length(wavenumber) == 3 || throw(ArgumentError("the free-stream wavenumber must have 3 components"))
    length(reference) == 3 || throw(ArgumentError("the free-stream reference must have 3 components"))
    G = permutedims(reshape(Float64.(collect(gradient)), 3, 3))
    A = Float64.(collect(oscillation))
    active = any(!iszero, G) || any(!iszero, A)
    return TestDisturbance(G, A, Float64.(collect(wavenumber)), frequency, phase,
                           Float64.(collect(reference)), active)
end

"No disturbance."
TestDisturbance() = TestDisturbance(zeros(9), zeros(3), zeros(3), 0.0, 0.0, zeros(3))

"""
    test_disturbance_velocity(disturbance, X, t) -> Vector{Float64}

Disturbance velocity at world point X and time t: G (X − X_ref) + A ⊙ sin(2π f t + φ +
[k_y y, k_z z, k_x x]) with (x, y, z) = X − X_ref. A copy of the disturbance part of
`backends/varflexi/fluid/src/freestream.jl` (its axis mapping included); the mean flow U∞ e_x
is not part of it.
"""
function test_disturbance_velocity(d::TestDisturbance, X::AbstractVector, t::Real)
    r = X .- d.reference
    x, y, z = r
    kx, ky, kz = d.wavenumber
    phase = 2pi * d.frequency * t + d.phase
    gust = d.oscillation .* sin.(phase .+ [ky * y, kz * z, kx * x])
    return d.gradient * r .+ gust
end

function disturbance_at(d::TestDisturbance, points::AbstractMatrix, t::Real)
    velocity = zeros(3, size(points, 2))
    for p in axes(points, 2)
        velocity[:, p] = test_disturbance_velocity(d, view(points, :, p), t)
    end
    return velocity
end

# --------------------------------------------------------------------------- kinematics

"""
    smooth_ramp(τ) -> (r, dr/dτ, d²r/dτ²)

Smootherstep ramp r = 6τ⁵ − 15τ⁴ + 10τ³ on [0, 1], 0 before and 1 after; its first and second
derivatives vanish at both ends, so heave velocity and acceleration start smoothly.
"""
function smooth_ramp(τ::Real)
    τ <= 0 && return (0.0, 0.0, 0.0)
    τ >= 1 && return (1.0, 0.0, 0.0)
    r = τ^3 * (10 - 15τ + 6τ^2)
    dr = 30 * τ^2 * (τ - 1)^2
    ddr = 60 * τ * (2τ - 1) * (τ - 1)
    return (Float64(r), Float64(dr), Float64(ddr))
end

"""
    ramp_factor(ramp_cycles, completed_cycles, frequency, local_time) -> (r, ṙ, r̈)

Ramp at a time `local_time` into the cycle after `completed_cycles` whole cycles, with
τ = (completed_cycles + f · local_time) / ramp_cycles. With `ramp_cycles = 0` there is no
ramp (r = 1).
"""
function ramp_factor(ramp_cycles::Real, completed_cycles::Integer, frequency::Real, local_time::Real)
    ramp_cycles == 0 && return (1.0, 0.0, 0.0)
    rate = frequency / ramp_cycles
    r, dr, ddr = smooth_ramp((completed_cycles + frequency * local_time) / ramp_cycles)
    return (r, dr * rate, ddr * rate^2)
end

"""
    ramped_sinusoid(amplitude, frequency, phase_lag, ramp, local_time) -> (x, ẋ, ẍ)

x = r a sin(ω τ − φ) with ω = 2π f, τ the time into the cycle and `ramp = (r, ṙ, r̈)`.
"""
function ramped_sinusoid(amplitude::Real, frequency::Real, phase_lag::Real, ramp, local_time::Real)
    ω = 2pi * frequency
    s, c = sincos(ω * local_time - phase_lag)
    r, rd, rdd = ramp
    x = r * amplitude * s
    xd = rd * amplitude * s + r * amplitude * ω * c
    xdd = rdd * amplitude * s + 2 * rd * amplitude * ω * c - r * amplitude * ω^2 * s
    return (x, xd, xdd)
end

"Heave, heave rate and heave acceleration of the pivot (metre, metre per second, metre per square second)."
heave_kinematics(p::TestParameters, completed_cycles::Integer, amplitude::Real, frequency::Real, local_time::Real) =
    ramped_sinusoid(amplitude, frequency, 0.0,
                    ramp_factor(p.ramp_cycles, completed_cycles, frequency, local_time), local_time)

"Prescribed pitch angle, pitch rate and pitch acceleration (radian, radian per second, radian per square second)."
pitch_kinematics(p::TestParameters, completed_cycles::Integer, frequency::Real, local_time::Real) =
    ramped_sinusoid(p.pitch_amplitude, frequency, p.pitch_phase_lag,
                    ramp_factor(p.ramp_cycles, completed_cycles, frequency, local_time), local_time)

# --------------------------------------------------------------------------- generalized alpha

"""
    generalized_alpha_weights(spectral_radius) -> (α_m, α_f, γ, β)

Chung–Hulbert old-state weights for a spectral radius ρ∞ at infinite frequency:
α_m = (2ρ∞ − 1)/(ρ∞ + 1), α_f = ρ∞/(ρ∞ + 1), γ = ½ − α_m + α_f, β = ¼ (1 − α_m + α_f)².
Port of `docs/generalized_alpha_coefficients_reference.py`.
"""
function generalized_alpha_weights(ρ::Real)
    0 <= ρ <= 1 || throw(ArgumentError("spectral radius must lie in [0, 1], got $ρ"))
    αm = (2ρ - 1) / (ρ + 1)
    αf = ρ / (ρ + 1)
    γ = 0.5 - αm + αf
    β = 0.25 * (1 - αm + αf)^2
    (αm <= αf + 1e-12 && αf <= 0.5 + 1e-12) ||
        throw(ArgumentError("generalized-alpha weights violate α_m ≤ α_f ≤ ½"))
    return (αm, αf, γ, β)
end

"""
    oscillator_step(θ, θ̇, θ̈, Δt, inertia, damping, stiffness, first_moment, heave_acceleration,
                    weights; tolerance = 1e-13, maximum_iterations = 50) -> (θ_new, θ̇_new, θ̈_new, iterations)

One generalized-alpha step of I θ̈ + c θ̇ + k θ = S_p ḧ cos θ (no fluid moment), with the
inertia at the α_m stage, damping, spring and forcing at the α_f stage, and `heave_acceleration`
the heave acceleration at the α_f-stage time. Newton on θ_new; the update equations are those
of the reference: θ̈_new = (θ_new − θ − Δt θ̇)/(β Δt²) − (1 − 2β)/(2β) θ̈ and
θ̇_new = θ̇ + Δt ((1 − γ) θ̈ + γ θ̈_new).
"""
function oscillator_step(θ::Real, v::Real, a::Real, dt::Real, inertia::Real, damping::Real,
                         stiffness::Real, first_moment::Real, heave_acceleration::Real, weights;
                         tolerance::Real = 1e-13, maximum_iterations::Integer = 50)
    αm, αf, γ, β = weights
    acceleration(q) = (q - θ - dt * v) / (β * dt^2) - (1 - 2β) / (2β) * a
    velocity(anew) = v + dt * ((1 - γ) * a + γ * anew)
    q = θ + dt * v + 0.5 * dt^2 * a    # predictor
    for iteration in 1:maximum_iterations
        anew = acceleration(q)
        vnew = velocity(anew)
        θα = αf * θ + (1 - αf) * q
        vα = αf * v + (1 - αf) * vnew
        aα = αm * a + (1 - αm) * anew
        residual = inertia * aα + damping * vα + stiffness * θα - first_moment * heave_acceleration * cos(θα)
        derivative = inertia * (1 - αm) / (β * dt^2) + damping * (1 - αf) * γ / (β * dt) +
                     stiffness * (1 - αf) + first_moment * heave_acceleration * sin(θα) * (1 - αf)
        δ = -residual / derivative
        q += δ
        if abs(δ) <= tolerance * max(1.0, abs(q))
            anew = acceleration(q)
            return (q, velocity(anew), anew, iteration)
        end
    end
    error("$(TEST_BACKEND_LABEL): the Newton iteration of the oscillator step did not converge " *
          "in $maximum_iterations iterations (pitch angle $θ radian, time step $dt second)")
end

"Kinetic plus spring energy ½ I θ̇² + ½ k θ² of the oscillator (joule)."
oscillator_energy(inertia::Real, stiffness::Real, θ::Real, θdot::Real) = 0.5 * inertia * θdot^2 + 0.5 * stiffness * θ^2

# --------------------------------------------------------------------------- state

"""
    TestState

Test backend, not physics. State between cycles: time, cycles done, heave and pitch with
their rates, the trailing-edge ring strengths of the last sub-step, the test wake particles
(positions 3 × P, strengths, release times) and the strength of the dropped particles.
"""
mutable struct TestState
    parameters::TestParameters
    steady_wake::SteadyTestWake
    time::Float64
    completed_cycles::Int
    heave::Float64
    heave_rate::Float64
    heave_acceleration::Float64
    pitch::Float64
    pitch_rate::Float64
    pitch_acceleration::Float64
    trailing_edge_strengths::Vector{Float64}
    particle_positions::Matrix{Float64}
    particle_strengths::Vector{Float64}
    particle_release_times::Vector{Float64}
    dropped_strength::Float64
    starting_total::Float64
end

"Sum of the strengths of the particles still in the test wake."
alive_particle_strength(state::TestState) = sum(state.particle_strengths; init = 0.0)

"""
    solve_test_lattice(state, h, θ, ḣ, θ̇, t, disturbance)
        -> (placed, Γ, loads)

Places the fin and solves the steady lattice with the steady test wake and the fin velocity
(and the disturbance, if active) in the boundary condition; then the quasi-steady loads.
"""
function solve_test_lattice(state::TestState, h::Real, θ::Real, hdot::Real, θdot::Real, t::Real,
                            disturbance::TestDisturbance)
    p = state.parameters
    lattice = p.lattice
    freestream = [p.free_stream_speed, 0.0, 0.0]
    placed = place(lattice, h, θ)
    fin_velocity = surface_velocity(lattice, h, θ, hdot, θdot)
    A = influence_matrix(placed; wake = state.steady_wake)
    if disturbance.active
        given = disturbance_at(disturbance, reshape(placed.control_points, 3, :), t)
        r = right_hand_side(placed, freestream, fin_velocity; given_velocity = given)
    else
        r = right_hand_side(placed, freestream, fin_velocity)
    end
    Γ = solve_ring_strengths(A, r, lattice.n_chordwise, lattice.n_spanwise)
    given_midpoints = nothing
    if disturbance.active
        system = segment_system(placed; wake = state.steady_wake)
        bound = findall(system.bound)
        midpoints = (system.starts[:, bound] .+ system.finishes[:, bound]) ./ 2
        given_midpoints = disturbance_at(disturbance, midpoints, t)
    end
    loads = steady_loads(lattice, placed, Γ; density = p.density, freestream = freestream,
                         wake = state.steady_wake, heave_rate = hdot, pitch_rate = θdot,
                         given_velocity = given_midpoints)
    return placed, Γ, loads
end

"""
    create_test_state(parameters) -> TestState

Test backend, not physics. Fin at rest at h = 0, θ = 0, t = 0, no particles. The starting
trailing-edge strengths come from a lattice solve of this state without disturbance; their
sum is the starting value of the Kelvin bookkeeping.
"""
function create_test_state(p::TestParameters)
    ns = p.lattice.n_spanwise
    state = TestState(p, SteadyTestWake(p.lattice), 0.0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                      zeros(ns), zeros(3, 0), Float64[], Float64[], 0.0, 0.0)
    reset_bookkeeping!(state)
    return state
end

function reset_bookkeeping!(state::TestState)
    _, Γ, _ = solve_test_lattice(state, state.heave, state.pitch, state.heave_rate, state.pitch_rate,
                                 state.time, TestDisturbance())
    state.trailing_edge_strengths = Γ[end, :]
    state.particle_positions = zeros(3, 0)
    state.particle_strengths = Float64[]
    state.particle_release_times = Float64[]
    state.dropped_strength = 0.0
    state.starting_total = sum(state.trailing_edge_strengths)
    return state
end

"""
    set_pitch_state!(state, θ, θ̇) -> TestState

For tests: sets the pitch angle and rate of a state, removes the particles and restarts the
Kelvin bookkeeping from a lattice solve of the new state.
"""
function set_pitch_state!(state::TestState, θ::Real, θdot::Real)
    state.pitch = θ
    state.pitch_rate = θdot
    state.pitch_acceleration = 0.0
    return reset_bookkeeping!(state)
end

# --------------------------------------------------------------------------- snapshots

"""
    CycleSnapshots

Test backend, not physics. One snapshot per sub-step of one cycle, at the end of each
sub-step (S = steps per cycle). Arrays are column-major with the sub-step last:
- `times`, `heave`, `heave_rate`, `heave_acceleration`, `pitch`, `pitch_rate`,
  `pitch_acceleration`: length S;
- `panel_nodes`: 3 × (N_c + 1) × (N_s + 1) × S, world frame;
- `ring_strengths`: N_c × N_s × S (square metre per second);
- `outline`: 2 × 3 × S, side view (x, z) of the leading edge, the pivot and the trailing edge;
- `force`: 3 × S, total quasi-steady force on the fin (newton); `streamwise_force`,
  `force_across_stream` and `moment_about_pivot` (newton metre, positive nose up): length S;
- particles of all snapshots one after another: `particle_positions` 3 × P,
  `particle_strengths` and `particle_release_times` length P; snapshot n holds the columns
  `particle_offsets[n] + 1 : particle_offsets[n + 1]` (`particle_offsets` has S + 1 entries,
  starting at 0);
- Kelvin bookkeeping, length S: `trailing_edge_total` (sum of the trailing-edge ring
  strengths), `alive_particle_total`, `dropped_total` and `kelvin_total` (their sum), to be
  compared with `starting_total`.
"""
struct CycleSnapshots
    label::String
    pitch_mode::String
    cycle_number::Int
    heave_amplitude::Float64
    frequency::Float64
    stiffness::Float64
    time_step::Float64
    times::Vector{Float64}
    heave::Vector{Float64}
    heave_rate::Vector{Float64}
    heave_acceleration::Vector{Float64}
    pitch::Vector{Float64}
    pitch_rate::Vector{Float64}
    pitch_acceleration::Vector{Float64}
    panel_nodes::Array{Float64,4}
    ring_strengths::Array{Float64,3}
    outline::Array{Float64,3}
    force::Matrix{Float64}
    streamwise_force::Vector{Float64}
    force_across_stream::Vector{Float64}
    moment_about_pivot::Vector{Float64}
    particle_positions::Matrix{Float64}
    particle_strengths::Vector{Float64}
    particle_release_times::Vector{Float64}
    particle_offsets::Vector{Int}
    trailing_edge_total::Vector{Float64}
    alive_particle_total::Vector{Float64}
    dropped_total::Vector{Float64}
    kelvin_total::Vector{Float64}
    starting_total::Float64
end

# --------------------------------------------------------------------------- one cycle

"""
    run_test_cycle!(state, heave_amplitude, frequency, stiffness, gradient, oscillation,
                    wavenumber, gust_frequency, gust_phase, reference) -> CycleSnapshots

Test backend, not physics. Advances one flapping cycle of length 1/f in `steps_per_cycle`
sub-steps and returns one snapshot per sub-step (see `TestKinematics` for the steps). The
last six arguments are the disturbance parameters of `TestDisturbance`. In prescribed mode
the stiffness is recorded and not used.
"""
function run_test_cycle!(state::TestState, heave_amplitude::Real, frequency::Real, stiffness::Real,
                         gradient::AbstractVector, oscillation::AbstractVector,
                         wavenumber::AbstractVector, gust_frequency::Real, gust_phase::Real,
                         reference::AbstractVector)
    p = state.parameters
    (isfinite(frequency) && frequency > 0) || throw(ArgumentError("frequency must be positive, got $frequency"))
    (isfinite(heave_amplitude) && heave_amplitude >= 0) ||
        throw(ArgumentError("heave amplitude must not be negative, got $heave_amplitude"))
    disturbance = TestDisturbance(gradient, oscillation, wavenumber, gust_frequency, gust_phase, reference)
    lattice = p.lattice
    nc, ns = lattice.n_chordwise, lattice.n_spanwise
    S = p.steps_per_cycle
    dt = 1 / (frequency * S)
    t0 = state.time
    n0 = state.completed_cycles
    weights = generalized_alpha_weights(p.spectral_radius)

    # Start of the cycle: heave of the new cycle; in oscillator mode the pitch acceleration
    # from the fin equation with the new stiffness and heave.
    state.heave, state.heave_rate, state.heave_acceleration = heave_kinematics(p, n0, heave_amplitude, frequency, 0.0)
    if p.pitch_mode == :oscillator
        state.pitch_acceleration = (p.first_moment * state.heave_acceleration * cos(state.pitch) -
                                    p.joint_damping * state.pitch_rate - stiffness * state.pitch) / p.inertia
    end

    times = zeros(S); heave = zeros(S); heave_rate = zeros(S); heave_acceleration = zeros(S)
    pitch = zeros(S); pitch_rate = zeros(S); pitch_acceleration = zeros(S)
    panel_nodes = zeros(3, nc + 1, ns + 1, S)
    ring_strengths = zeros(nc, ns, S)
    outline = zeros(2, 3, S)
    force = zeros(3, S)
    moment = zeros(S)
    positions_all = Float64[]
    strengths_all = Float64[]
    release_all = Float64[]
    offsets = zeros(Int, S + 1)
    trailing_edge_total = zeros(S); alive_total = zeros(S); dropped_total = zeros(S); kelvin_total = zeros(S)

    for n in 1:S
        local_time = n * dt
        t = t0 + n / (frequency * S)

        # 1. Test wake particles move with the free stream only; far ones are dropped.
        X = state.particle_positions
        if size(X, 2) > 0
            X[1, :] .+= p.free_stream_speed * dt
            keep = X[1, :] .<= p.wake_length
            if !all(keep)
                state.dropped_strength += sum(state.particle_strengths[.!keep])
                state.particle_positions = X[:, keep]
                state.particle_strengths = state.particle_strengths[keep]
                state.particle_release_times = state.particle_release_times[keep]
            end
        end

        # 2. Kinematics at the end of the sub-step.
        h, hd, hdd = heave_kinematics(p, n0, heave_amplitude, frequency, local_time)
        if p.pitch_mode == :prescribed
            θ, θd, θdd = pitch_kinematics(p, n0, frequency, local_time)
        else
            αf = weights[2]
            _, _, hdd_α = heave_kinematics(p, n0, heave_amplitude, frequency, local_time - αf * dt)
            θ, θd, θdd, _ = oscillator_step(state.pitch, state.pitch_rate, state.pitch_acceleration, dt,
                                            p.inertia, p.joint_damping, stiffness, p.first_moment, hdd_α, weights)
        end
        (isfinite(θ) && isfinite(θd)) ||
            error("$(TEST_BACKEND_LABEL): the pitch angle is not finite at time $t second")
        state.time = t
        state.heave, state.heave_rate, state.heave_acceleration = h, hd, hdd
        state.pitch, state.pitch_rate, state.pitch_acceleration = θ, θd, θdd

        # 3–4. Steady lattice with the fin velocity, and the quasi-steady loads.
        placed, Γ, loads = solve_test_lattice(state, h, θ, hd, θd, t, disturbance)

        # 5. One particle per strip at its trailing-edge midpoint (Kelvin bookkeeping).
        new_trailing_edge = Γ[end, :]
        released = zeros(3, ns)
        for j in 1:ns
            released[:, j] = (placed.panel_nodes[:, nc + 1, j] .+ placed.panel_nodes[:, nc + 1, j + 1]) ./ 2
        end
        state.particle_positions = hcat(state.particle_positions, released)
        append!(state.particle_strengths, -(new_trailing_edge .- state.trailing_edge_strengths))
        append!(state.particle_release_times, fill(t, ns))
        state.trailing_edge_strengths = new_trailing_edge

        # 6. Snapshot.
        times[n] = t
        heave[n], heave_rate[n], heave_acceleration[n] = h, hd, hdd
        pitch[n], pitch_rate[n], pitch_acceleration[n] = θ, θd, θdd
        panel_nodes[:, :, :, n] = placed.panel_nodes
        ring_strengths[:, :, n] = Γ
        outline[:, :, n] = side_view_outline(lattice, h, θ)
        force[:, n] = loads.total_force
        moment[n] = loads.moment_about_pivot
        append!(positions_all, vec(state.particle_positions))
        append!(strengths_all, state.particle_strengths)
        append!(release_all, state.particle_release_times)
        offsets[n + 1] = offsets[n] + length(state.particle_strengths)
        trailing_edge_total[n] = sum(new_trailing_edge)
        alive_total[n] = alive_particle_strength(state)
        dropped_total[n] = state.dropped_strength
        kelvin_total[n] = trailing_edge_total[n] + alive_total[n] + dropped_total[n]
    end
    state.time = t0 + 1 / frequency
    state.completed_cycles = n0 + 1

    return CycleSnapshots(TEST_BACKEND_LABEL, String(p.pitch_mode), n0 + 1, heave_amplitude, frequency,
                          stiffness, dt, times, heave, heave_rate, heave_acceleration, pitch, pitch_rate,
                          pitch_acceleration, panel_nodes, ring_strengths, outline, force,
                          force[1, :], force[3, :], moment, reshape(positions_all, 3, :),
                          strengths_all, release_all, offsets, trailing_edge_total, alive_total,
                          dropped_total, kelvin_total, state.starting_total)
end

# --------------------------------------------------------------------------- VTK output

"""
    write_test_cycle_vtk(directory, snapshots, first_index) -> next_index

Test backend, not physics. Writes `fin_NNNN.vtk` and `particles_NNNN.vtk` (`Output`) for every
snapshot of one cycle, numbered from `first_index` (0-based), into `directory`, and returns
the number for the next snapshot. The title line of each file carries the label and the time.
"""
function write_test_cycle_vtk(directory::AbstractString, snaps::CycleSnapshots, first_index::Integer)
    isdir(directory) || mkpath(directory)
    index = first_index
    for n in eachindex(snaps.times)
        title = string("SoRoGym, ", snaps.label, ", time ", snaps.times[n], " second, cycle ", snaps.cycle_number)
        write_fin_vtk(joinpath(directory, vtk_file_name("fin", index)), view(snaps.panel_nodes, :, :, :, n),
                      view(snaps.ring_strengths, :, :, n); title = title)
        part = snaps.particle_offsets[n] + 1 : snaps.particle_offsets[n + 1]
        write_particles_vtk(joinpath(directory, vtk_file_name("particles", index)),
                            view(snaps.particle_positions, :, part), view(snaps.particle_strengths, part),
                            view(snaps.particle_release_times, part); title = title)
        index += 1
    end
    return index
end

end # module TestKinematics
