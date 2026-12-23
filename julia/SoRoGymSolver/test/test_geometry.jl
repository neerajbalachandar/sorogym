# Tests of Geometry.jl (Task 04 Part 3). Each numbered testset is one item of that list.
# Test geometries are test values only, not the Zhong 2021 fin.

using Test
using LinearAlgebra
using SoRoGymSolver

const SPACINGS = (:uniform, :cosine)

"All points of a placed or body lattice as the columns of one matrix."
all_points(panel_nodes, ring_nodes, control_points) =
    hcat(reshape(panel_nodes, 3, :), reshape(ring_nodes, 3, :), reshape(control_points, 3, :))

function pairwise_distances(points)
    n = size(points, 2)
    return [norm(points[:, a] - points[:, b]) for a in 1:n for b in a+1:n]
end

@testset "Geometry" begin
    planform = FinPlanform(0.08, 0.2, 0.024)   # chord, span, pivot position (test values)

    @testset "1. at θ = 0 and h = 0 the placed lattice equals the body-frame lattice" begin
        for spacing in SPACINGS
            lattice = Lattice(planform, 6, 4; chordwise_spacing = spacing)
            placed = place(lattice, 0.0, 0.0)
            @test placed.panel_nodes == lattice.panel_nodes
            @test placed.ring_nodes == lattice.ring_nodes
            @test placed.control_points == lattice.control_points
            @test placed.normals == lattice.normals
        end
    end

    @testset "2. placement is a rigid motion" begin
        lattice = Lattice(planform, 4, 3; chordwise_spacing = :cosine)
        body = pairwise_distances(all_points(lattice.panel_nodes, lattice.ring_nodes, lattice.control_points))
        for θ in (0.1, 0.6, 1.2)
            placed = place(lattice, 0.013, θ)
            world = pairwise_distances(all_points(placed.panel_nodes, placed.ring_nodes, placed.control_points))
            largest_change = maximum(abs.(world .- body))
            println("rigid motion, pitch angle $θ rad: largest change of a pairwise distance = $largest_change m over $(length(body)) pairs")
            @test largest_change < 1e-14
        end
    end

    @testset "3. sign convention: θ > 0 moves the leading edge to +z and the trailing edge to -z" begin
        lattice = Lattice(planform, 5, 2)   # pivot between the leading and trailing edges
        h = 0.01
        for θ in (0.05, 0.6, 1.2)
            placed = place(lattice, h, θ)
            leading_edge_z = placed.panel_nodes[3, 1, :]
            trailing_edge_z = placed.panel_nodes[3, end, :]
            @test all(leading_edge_z .> h)
            @test all(trailing_edge_z .< h)
            @test all(isapprox.(leading_edge_z, h + planform.pivot_position * sin(θ); atol = 1e-15))
            @test all(isapprox.(trailing_edge_z, h - (planform.chord - planform.pivot_position) * sin(θ); atol = 1e-15))
        end
        # A leading-edge pivot (x_p = 0) keeps the leading edge at the heave.
        lattice_leading_edge_pivot = Lattice(FinPlanform(0.08, 0.2, 0.0), 5, 2)
        placed = place(lattice_leading_edge_pivot, h, 0.7)
        @test all(isapprox.(placed.panel_nodes[3, 1, :], h; atol = 1e-15))
        @test all(placed.panel_nodes[3, end, :] .< h)
    end

    @testset "4. control points at three quarters, ring front segments at a quarter ($spacing spacing)" for spacing in SPACINGS
        n_chordwise, n_spanwise = 7, 3
        lattice = Lattice(planform, n_chordwise, n_spanwise; chordwise_spacing = spacing)
        s = lattice.panel_chordwise_positions
        ds = diff(s)
        y = lattice.spanwise_positions
        xp = planform.pivot_position
        control_fraction = [(lattice.control_points[1, i, j] + xp - s[i]) / ds[i] for i in 1:n_chordwise, j in 1:n_spanwise]
        front_fraction = [(lattice.ring_nodes[1, i, j] + xp - s[i]) / ds[i] for i in 1:n_chordwise, j in 1:n_spanwise+1]
        last_back_fraction = [(lattice.ring_nodes[1, end, j] + xp - s[end]) / ds[end] for j in 1:n_spanwise+1]
        println("$spacing spacing: control-point fraction of the panel from $(minimum(control_fraction)) to $(maximum(control_fraction)); ",
                "ring front-segment fraction from $(minimum(front_fraction)) to $(maximum(front_fraction)); ",
                "last ring back segment behind the trailing edge, fraction of the last panel: $(minimum(last_back_fraction)) to $(maximum(last_back_fraction))")
        @test all(isapprox.(control_fraction, 0.75; atol = 1e-12))
        @test all(isapprox.(front_fraction, 0.25; atol = 1e-12))
        @test all(isapprox.(last_back_fraction, 0.25; atol = 1e-12))
        # The back segment of ring i is the front segment of ring i + 1: they share ring_nodes row i + 1.
        @test all(lattice.ring_chordwise_positions[2:n_chordwise] .≈ s[2:n_chordwise] .+ ds[2:n_chordwise] ./ 4)
        # Control points at the mid-span of their panel; the fin lies in z = 0.
        @test all(isapprox(lattice.control_points[2, i, j], (y[j] + y[j+1]) / 2; atol = 1e-15) for i in 1:n_chordwise, j in 1:n_spanwise)
        @test all(lattice.control_points[3, :, :] .== 0)
        # Ring corners: front segment along +y in the body frame.
        corners = ring_corners(lattice.ring_nodes, 2, 1)
        @test corners[:, 2] - corners[:, 1] ≈ [0.0, y[2] - y[1], 0.0]
        if spacing === :cosine
            # Cosine spacing clusters panels at both edges.
            @test ds[1] < ds[cld(n_chordwise, 2)] && ds[end] < ds[cld(n_chordwise, 2)]
        else
            @test all(ds .≈ planform.chord / n_chordwise)
        end
    end

    @testset "5. panel areas sum to chord times span; normals are unit vectors and turn with θ" begin
        for spacing in SPACINGS
            lattice = Lattice(planform, 9, 5; chordwise_spacing = spacing)
            area_error = sum(lattice.panel_areas) - planform.chord * planform.span
            println("$spacing spacing: sum of panel areas minus chord times span = $area_error m²")
            @test abs(area_error) < 1e-15
            for θ in (0.0, 0.6, 1.2)
                placed = place(lattice, -0.02, θ)
                lengths = [norm(placed.normals[:, i, j]) for i in 1:9, j in 1:5]
                @test all(isapprox.(lengths, 1.0; atol = 1e-15))
                @test all(isapprox(placed.normals[:, i, j], [sin(θ), 0.0, cos(θ)]; atol = 1e-15) for i in 1:9, j in 1:5)
                # The normal stays perpendicular to the placed panel edges.
                chord_direction = placed.panel_nodes[:, end, 1] - placed.panel_nodes[:, 1, 1]
                span_direction = placed.panel_nodes[:, 1, end] - placed.panel_nodes[:, 1, 1]
                @test abs(dot(placed.normals[:, 1, 1], chord_direction)) < 1e-15
                @test abs(dot(placed.normals[:, 1, 1], span_direction)) < 1e-15
            end
        end
    end

    @testset "6. surface velocity agrees with a central difference of place in time" begin
        lattice = Lattice(planform, 6, 3; chordwise_spacing = :cosine)
        ω = 2π * 1.5
        heave(t) = 0.03 * sin(ω * t)
        heave_rate(t) = 0.03 * ω * cos(ω * t)
        pitch(t) = 1.1 * sin(ω * t + 0.4)
        pitch_rate(t) = 1.1 * ω * cos(ω * t + 0.4)
        t = 0.21
        println("time $t s: pitch angle $(pitch(t)) rad, pitch rate $(pitch_rate(t)) rad/s, heave $(heave(t)) m")
        exact = surface_velocity(lattice, heave(t), pitch(t), heave_rate(t), pitch_rate(t))
        errors = Float64[]
        increments = (1e-3, 5e-4)
        for δ in increments
            forward = place(lattice, heave(t + δ), pitch(t + δ)).control_points
            backward = place(lattice, heave(t - δ), pitch(t - δ)).control_points
            difference = (forward .- backward) ./ (2δ)
            push!(errors, maximum(abs.(difference .- exact)))
            println("time increment $δ s: largest error of the surface velocity = $(errors[end]) m/s")
        end
        observed_order = log(errors[1] / errors[2]) / log(increments[1] / increments[2])
        println("observed order of the central difference = $observed_order (expected 2)")
        @test errors[2] < errors[1]
        @test 1.9 < observed_order < 2.1
        @test all(exact[2, :, :] .== 0)
    end

    @testset "7. invalid planforms and lattices raise errors" begin
        @test_throws ArgumentError FinPlanform(-0.08, 0.2, 0.0)
        @test_throws ArgumentError FinPlanform(0.0, 0.2, 0.0)
        @test_throws ArgumentError FinPlanform(0.08, -0.2, 0.0)
        @test_throws ArgumentError FinPlanform(0.08, 0.2, -0.01)
        @test_throws ArgumentError FinPlanform(0.08, 0.2, 0.09)
        @test_throws ArgumentError FinPlanform(NaN, 0.2, 0.0)
        @test_throws ArgumentError Lattice(planform, 0, 3)
        @test_throws ArgumentError Lattice(planform, 3, 0)
        @test_throws ArgumentError Lattice(planform, 3, 3; chordwise_spacing = :sine)
        # The ends of the allowed pivot range are valid.
        @test FinPlanform(0.08, 0.2, 0.0).pivot_position == 0.0
        @test FinPlanform(0.08, 0.2, 0.08).pivot_position == 0.08
    end
end
