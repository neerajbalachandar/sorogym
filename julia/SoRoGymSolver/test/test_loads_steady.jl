# Tests of the steady part of Loads.jl, Task 05 Part 3 tests 1, 4, 5 and 6 (tests 2 and 3 are the
# studies in verification/steady_lift_slope/; a coarse version of test 2 is here too).
# Thresholds were set before the first run. Test values only, not the Zhong 2021 fin.

using Test
using LinearAlgebra
using SoRoGymSolver

include("steady_plate.jl")

@testset "Steady loads" begin
    @testset "sign: positive angle gives lift +z and a nose-down moment about a leading-edge pivot" begin
        result = steady_flat_plate(aspect_ratio = 6, n_chordwise = 4, n_spanwise = 24, angle_of_attack = deg2rad(3))
        @test result.loads.force_across_stream > 0
        @test result.loads.moment_about_pivot < 0
        @test result.loads.total_force[1] > 0   # induced drag points downstream
        @test all(result.Γ .> 0)
    end

    @testset "1. symmetry and linearity" begin
        zero_angle = steady_flat_plate(aspect_ratio = 8, n_chordwise = 6, n_spanwise = 32, angle_of_attack = 0.0)
        println("zero angle of attack: lift coefficient = $(zero_angle.lift_coefficient), largest ring strength = $(maximum(abs.(zero_angle.Γ)))")
        @test abs(zero_angle.lift_coefficient) < 1e-12

        one_degree = steady_flat_plate(aspect_ratio = 8, n_chordwise = 6, n_spanwise = 32, angle_of_attack = deg2rad(1))
        two_degrees = steady_flat_plate(aspect_ratio = 8, n_chordwise = 6, n_spanwise = 32, angle_of_attack = deg2rad(2))
        Γ = two_degrees.Γ
        asymmetry = maximum(abs.(Γ .- Γ[:, end:-1:1])) / maximum(abs.(Γ))
        # Spanwise load: force across the stream per spanwise strip, from the transverse segments.
        system = two_degrees.loads.system
        strip_load = zeros(size(Γ, 2))
        for (q, m) in enumerate(two_degrees.loads.bound_segments)
            system.kind[m] === :transverse && (strip_load[system.column[m]] += two_degrees.loads.segment_forces[3, q])
        end
        load_asymmetry = maximum(abs.(strip_load .- strip_load[end:-1:1])) / maximum(abs.(strip_load))
        ratio = two_degrees.lift_coefficient / one_degree.lift_coefficient
        println("2 degrees: spanwise asymmetry of the ring strengths = $asymmetry, of the strip loads = $load_asymmetry")
        println("lift coefficient at 1 degree = $(one_degree.lift_coefficient), at 2 degrees = $(two_degrees.lift_coefficient), ratio = $ratio (2 if linear)")
        @test asymmetry < 1e-10
        @test load_asymmetry < 1e-10
        @test abs(ratio / 2 - 1) < 1e-2
        minus_two = steady_flat_plate(aspect_ratio = 8, n_chordwise = 6, n_spanwise = 32, angle_of_attack = deg2rad(-2))
        @test isapprox(minus_two.lift_coefficient, -two_degrees.lift_coefficient; rtol = 1e-10)
    end

    @testset "2 (coarse). lift slope rises with aspect ratio and stays below the elliptic wing" begin
        slopes = Float64[]
        for aspect_ratio in (4, 8, 16)
            result = steady_flat_plate(aspect_ratio = aspect_ratio, n_chordwise = 4, n_spanwise = 4 * aspect_ratio,
                                       angle_of_attack = deg2rad(2))
            slope = result.lift_coefficient / deg2rad(2)
            elliptic = 2π * aspect_ratio / (aspect_ratio + 2)
            println("coarse lattice, aspect ratio $aspect_ratio: lift slope $slope per radian, elliptic wing $elliptic")
            @test slope < elliptic
            push!(slopes, slope)
        end
        @test issorted(slopes) && allunique(slopes)
    end

    @testset "4. the lift is insensitive to the cutoff radius" begin
        base = steady_flat_plate(aspect_ratio = 8, n_chordwise = 6, n_spanwise = 32, angle_of_attack = deg2rad(2))
        smaller = steady_flat_plate(aspect_ratio = 8, n_chordwise = 6, n_spanwise = 32, angle_of_attack = deg2rad(2),
                                    cutoff_radius = DEFAULT_CUTOFF_RADIUS / 10)
        change = abs(smaller.lift_coefficient - base.lift_coefficient) / abs(base.lift_coefficient)
        println("cutoff radius $(DEFAULT_CUTOFF_RADIUS) m divided by 10: relative change of the lift = $change (threshold 1e-6)")
        @test change < 1e-6
    end

    @testset "5. centre of pressure near the quarter chord" begin
        result = steady_flat_plate(aspect_ratio = 32, n_chordwise = 8, n_spanwise = 128, angle_of_attack = deg2rad(2))
        fraction = centre_of_pressure_fraction(result)
        println("aspect ratio 32, 8 × 128 panels, 2 degrees, leading-edge pivot: centre of pressure at $fraction of the chord (threshold: within 0.02 of 0.25)")
        @test abs(fraction - 0.25) < 0.02
    end

    @testset "6. Kutta–Joukowski lift agrees with the pressure-jump normal force" begin
        α = deg2rad(2)
        differences = Float64[]
        for (n_chordwise, n_spanwise) in ((4, 32), (8, 64))
            result = steady_flat_plate(aspect_ratio = 16, n_chordwise = n_chordwise, n_spanwise = n_spanwise, angle_of_attack = α)
            normal_force = pressure_normal_force(result)
            kutta_joukowski_lift = result.loads.force_across_stream
            difference = abs(kutta_joukowski_lift - normal_force) / abs(normal_force)
            difference_with_cosine = abs(kutta_joukowski_lift - normal_force * cos(α)) / abs(normal_force * cos(α))
            println("aspect ratio 16, $n_chordwise × $n_spanwise panels: Kutta–Joukowski lift $kutta_joukowski_lift N, ",
                    "pressure-jump normal force $normal_force N, relative difference $difference; ",
                    "against the normal force times cos(angle) $(normal_force * cos(α)) N: relative difference $difference_with_cosine")
            push!(differences, difference)
        end
        @test differences[end] < 1e-2
    end
end
