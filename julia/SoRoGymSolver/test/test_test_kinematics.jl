# Tests of TestKinematics (Task 06 Part 5, tests 2 to 5). Test backend, not physics.
# Thresholds were set before the first run:
#   - derivatives of the ramp and of the kinematics against central differences: relative 1e-6;
#   - placement from a snapshot against Geometry.place: exact (the same computation);
#   - Kelvin bookkeeping: |kelvin_total - starting_total| <= 1e-12 times the sum of the absolute
#     strengths released so far plus the starting value (round-off);
#   - prescribed pitch after the ramp: largest sampled pitch within theta0 (1 - cos(pi/S)) below
#     theta0, phase of the sampled peaks within one sub-step of phase (2 pi / S) of phi, and the
#     first discrete Fourier harmonic within 1e-9 of theta0 and phi;
#   - oscillator with no damping and no heave: observed order of the energy error, between the
#     two finest pairs of time steps, at least 1.8; with spectral radius 1 the energy is kept to
#     1e-10 (relative).

# Numbers are printed with `show_number` (no Printf, so the test target keeps only Test).
show_number(x) = string(round(x; sigdigits = 7))

function test_parameters(; pitch_mode = "prescribed", joint_damping = 1e-3, steps_per_cycle = 40,
                         ramp_cycles = 2.0, wake_length_chords = 8.0, spectral_radius = 0.9,
                         pitch_amplitude = 0.3, pitch_phase_lag = pi / 2, n_chordwise = 4, n_spanwise = 8)
    return TestParameters(; chord = 0.1, span = 0.3, pivot_position = 0.0, n_chordwise = n_chordwise,
                          n_spanwise = n_spanwise, fin_mass = 0.05, first_moment_about_pivot = 0.0025,
                          moment_of_inertia_about_pivot = 1.6667e-4, joint_damping = joint_damping,
                          free_stream_speed = 0.2, fluid_density = 1000.0, steps_per_cycle = steps_per_cycle,
                          ramp_cycles = ramp_cycles, pitch_mode = pitch_mode, pitch_amplitude = pitch_amplitude,
                          pitch_phase_lag = pitch_phase_lag, wake_length_chords = wake_length_chords,
                          spectral_radius = spectral_radius)
end

no_gust(state, h0, f, k) = run_test_cycle!(state, h0, f, k, zeros(9), zeros(3), zeros(3), 0.0, 0.0, zeros(3))

const GUST = (vcat(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.5), [0.0, 0.0, 0.03], [0.0, 0.0, 20.0], 1.3, 0.4,
              [0.0, 0.0, 0.0])
with_gust(state, h0, f, k) = run_test_cycle!(state, h0, f, k, GUST...)

wrap_angle(a) = mod(a + pi, 2pi) - pi

@testset "TestKinematics (test backend, not physics)" begin
    TK = SoRoGymSolver.TestKinematics

    @testset "parameters and label" begin
        @test TEST_BACKEND_LABEL == "test backend, not physics"
        @test_throws ArgumentError test_parameters(pitch_mode = "free")
        @test_throws ArgumentError test_parameters(steps_per_cycle = 2)
        @test_throws ArgumentError test_parameters(spectral_radius = 1.5)
        p = test_parameters()
        @test p.pitch_mode == :prescribed
        @test p.wake_length ≈ 0.8
        state = create_test_state(p)
        @test_throws ArgumentError no_gust(state, 0.01, 0.0, 0.01)
        @test_throws ArgumentError no_gust(state, -0.01, 1.0, 0.01)
    end

    @testset "ramp and kinematics against central differences" begin
        @test TK.smooth_ramp(0.0) == (0.0, 0.0, 0.0)
        @test TK.smooth_ramp(1.0) == (1.0, 0.0, 0.0)
        @test TK.smooth_ramp(0.5)[1] ≈ 0.5
        ε = 1e-5
        worst = 0.0
        for τ in (0.1, 0.37, 0.5, 0.81)
            r, dr, ddr = TK.smooth_ramp(τ)
            fd1 = (TK.smooth_ramp(τ + ε)[1] - TK.smooth_ramp(τ - ε)[1]) / (2ε)
            fd2 = (TK.smooth_ramp(τ + ε)[2] - TK.smooth_ramp(τ - ε)[2]) / (2ε)
            worst = max(worst, abs(fd1 - dr) / max(abs(dr), 1.0), abs(fd2 - ddr) / max(abs(ddr), 1.0))
        end
        p = test_parameters(pitch_phase_lag = 0.7)
        for (cycles, f) in ((0, 1.0), (1, 1.6), (3, 0.8)), τ in (0.013, 0.31, 0.77)
            for g in ((t) -> TK.heave_kinematics(p, cycles, 0.02, f, t), (t) -> TK.pitch_kinematics(p, cycles, f, t))
                x, xd, xdd = g(τ)
                fd1 = (g(τ + ε)[1] - g(τ - ε)[1]) / (2ε)
                fd2 = (g(τ + ε)[2] - g(τ - ε)[2]) / (2ε)
                worst = max(worst, abs(fd1 - xd) / max(abs(xd), 1e-3), abs(fd2 - xdd) / max(abs(xdd), 1e-3))
            end
        end
        println("    ramp and kinematics: largest relative difference from central differences ", show_number(worst))
        @test worst < 1e-6
    end

    @testset "generalized-alpha weights (reference port)" begin
        αm, αf, γ, β = TK.generalized_alpha_weights(0.9)
        @test αm ≈ (2 * 0.9 - 1) / 1.9
        @test αf ≈ 0.9 / 1.9
        @test γ ≈ 0.5 - αm + αf
        @test β ≈ 0.25 * (1 - αm + αf)^2
        @test TK.generalized_alpha_weights(1.0) == (0.5, 0.5, 0.5, 0.25)
    end

    @testset "test 2: placement from a snapshot equals Geometry.place" begin
        for mode in ("prescribed", "oscillator")
            p = test_parameters(pitch_mode = mode)
            state = create_test_state(p)
            largest = 0.0
            for cycle in 1:3
                snaps = with_gust(state, 0.02, 1.2, 0.016)
                for n in eachindex(snaps.times)
                    placed = place(p.lattice, snaps.heave[n], snaps.pitch[n])
                    largest = max(largest, maximum(abs, snaps.panel_nodes[:, :, :, n] .- placed.panel_nodes))
                    outline = body_to_world([0.0 0.1; 0.0 0.0; 0.0 0.0], snaps.heave[n], snaps.pitch[n])
                    largest = max(largest, abs(snaps.outline[1, 1, n] - outline[1, 1]),
                                  abs(snaps.outline[2, 3, n] - outline[3, 2]))
                end
            end
            println("    placement, $mode mode: largest difference from Geometry.place ", show_number(largest), " metre")
            @test largest == 0.0
        end
    end

    @testset "test 3: Kelvin bookkeeping, dropped particles counted" begin
        for mode in ("prescribed", "oscillator")
            # A short test wake (2 chords), so that particles are dropped within the run.
            p = test_parameters(pitch_mode = mode, wake_length_chords = 2.0)
            state = create_test_state(p)
            absolute_released = abs(state.starting_total)
            worst_relative = 0.0
            worst_absolute = 0.0
            ns = p.lattice.n_spanwise
            for (cycle, (h0, f, k)) in enumerate(((0.02, 1.0, 0.016), (0.015, 1.5, 0.004), (0.02, 0.7, 0.03),
                                                  (0.01, 2.0, 0.01), (0.02, 1.0, 0.016)))
                snaps = with_gust(state, h0, f, k)
                for n in eachindex(snaps.times)
                    last = snaps.particle_offsets[n + 1]
                    absolute_released += sum(abs, snaps.particle_strengths[last - ns + 1:last])
                    deviation = abs(snaps.kelvin_total[n] - snaps.starting_total)
                    worst_absolute = max(worst_absolute, deviation)
                    worst_relative = max(worst_relative, deviation / absolute_released)
                end
            end
            println("    Kelvin, $mode mode: largest deviation ", show_number(worst_absolute),
                    " square metre per second, ", show_number(worst_relative),
                    " relative to the released strength; dropped strength ", show_number(state.dropped_strength))
            @test worst_relative <= 1e-12
            @test state.dropped_strength != 0.0
            @test all(state.particle_positions[1, :] .<= p.wake_length)
        end
    end

    @testset "particles released at the trailing edge and advected with the free stream" begin
        p = test_parameters(pitch_mode = "prescribed")
        state = create_test_state(p)
        snaps = no_gust(state, 0.02, 1.0, 0.016)
        nc, ns = p.lattice.n_chordwise, p.lattice.n_spanwise
        n = 7
        first, last = snaps.particle_offsets[n] + 1, snaps.particle_offsets[n + 1]
        newest = snaps.particle_positions[:, last - ns + 1:last]
        edge = (snaps.panel_nodes[:, nc + 1, 1:ns, n] .+ snaps.panel_nodes[:, nc + 1, 2:ns + 1, n]) ./ 2
        @test maximum(abs, newest .- edge) < 1e-15
        # The particles of snapshot n - 1, one sub-step later, moved by U Δt along x only.
        previous = snaps.particle_positions[:, snaps.particle_offsets[n - 1] + 1:snaps.particle_offsets[n]]
        moved = snaps.particle_positions[:, first:first + size(previous, 2) - 1]
        @test maximum(abs, moved[1, :] .- previous[1, :] .- 0.2 * snaps.time_step) < 1e-15
        @test maximum(abs, moved[2:3, :] .- previous[2:3, :]) == 0.0
    end

    @testset "test 4: prescribed pitch reproduces theta0 and phi after the ramp" begin
        for (S, φ) in ((40, pi / 2), (16, 0.7), (64, 2.1))
            θ0 = 0.3
            p = test_parameters(pitch_mode = "prescribed", steps_per_cycle = S, pitch_phase_lag = φ,
                                pitch_amplitude = θ0, ramp_cycles = 2.0)
            state = create_test_state(p)
            f = 1.3
            for cycle in 1:4
                snaps = no_gust(state, 0.02, f, 0.016)
                cycle <= 2 && continue      # the ramp lasts 2 cycles
                ψ = 2pi .* (1:S) ./ S
                peak_pitch, i_pitch = findmax(snaps.pitch)
                _, i_heave = findmax(snaps.heave)
                sampled_lag = wrap_angle(ψ[i_pitch] - ψ[i_heave] - φ)
                harmonic_pitch = sum(snaps.pitch .* exp.(-im .* ψ))
                harmonic_heave = sum(snaps.heave .* exp.(-im .* ψ))
                fourier_amplitude = 2 * abs(harmonic_pitch) / S
                fourier_lag = wrap_angle(angle(harmonic_heave) - angle(harmonic_pitch))
                println("    prescribed, $S steps per cycle, cycle $cycle: theta0 $θ0, largest sample ", show_number(peak_pitch),
                        " (lower bound ", show_number(θ0 * cos(pi / S)), "); phase error of the sampled peaks ",
                        show_number(sampled_lag), " radian (bound ", show_number(2pi / S), "); Fourier amplitude error ",
                        show_number(fourier_amplitude - θ0), ", Fourier phase error ", show_number(wrap_angle(fourier_lag - φ)))
                @test θ0 * cos(pi / S) - 1e-14 <= peak_pitch <= θ0 + 1e-14
                @test abs(sampled_lag) <= 2pi / S + 1e-12
                @test abs(fourier_amplitude - θ0) < 1e-9
                @test abs(wrap_angle(fourier_lag - φ)) < 1e-9
            end
        end
    end

    @testset "test 5: oscillator energy with no damping and no heave" begin
        k = 0.016
        θ_start = 0.1
        f = 1.0
        cycles = 4
        energy_start = 0.5 * k * θ_start^2
        errors = Float64[]
        steps = (20, 40, 80, 160, 320)
        for S in steps
            p = test_parameters(pitch_mode = "oscillator", joint_damping = 0.0, steps_per_cycle = S,
                                n_chordwise = 2, n_spanwise = 2)
            state = create_test_state(p)
            set_pitch_state!(state, θ_start, 0.0)
            for cycle in 1:cycles
                no_gust(state, 0.0, f, k)
            end
            energy = TK.oscillator_energy(p.inertia, k, state.pitch, state.pitch_rate)
            push!(errors, abs(energy - energy_start) / energy_start)
        end
        orders = [log2(errors[i] / errors[i + 1]) for i in 1:length(errors) - 1]
        for (i, S) in enumerate(steps)
            println("    oscillator, spectral radius 0.9, $S steps per cycle (natural angular frequency times time step ",
                    show_number(sqrt(k / 1.6667e-4) / (f * S)), "): relative energy error after $cycles cycles ",
                    show_number(errors[i]), i > 1 ? ", observed order " * show_number(orders[i - 1]) : "")
        end
        @test all(e -> e < 0.05, errors)
        @test orders[end] >= 1.8 && orders[end - 1] >= 1.8

        # Spectral radius 1 (no algorithmic damping): energy kept to round-off.
        p = test_parameters(pitch_mode = "oscillator", joint_damping = 0.0, steps_per_cycle = 40,
                            spectral_radius = 1.0, n_chordwise = 2, n_spanwise = 2)
        state = create_test_state(p)
        set_pitch_state!(state, θ_start, 0.0)
        for cycle in 1:cycles
            no_gust(state, 0.0, f, k)
        end
        error_one = abs(TK.oscillator_energy(p.inertia, k, state.pitch, state.pitch_rate) - energy_start) / energy_start
        println("    oscillator, spectral radius 1, 40 steps per cycle: relative energy error after $cycles cycles ", show_number(error_one))
        @test error_one < 1e-10
    end
end
