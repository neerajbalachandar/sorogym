# Tests of Lattice.jl (module VortexLattice), Task 05 Part 1.
# Test geometries are test values only, not the Zhong 2021 fin.

using Test
using LinearAlgebra
using SoRoGymSolver

@testset "Lattice" begin
    @testset "segment kernel: sign, size, and points on the segment's line" begin
        # Segment along +y from (0, -a, 0) to (0, a, 0); point a distance d behind it (+x).
        a, d = 0.5, 0.3
        u = segment_velocity([d, 0.0, 0.0], [0.0, -a, 0.0], [0.0, a, 0.0], 2.0)
        exact = 2.0 / (4π * d) * 2a / sqrt(a^2 + d^2)   # Γ/(4π d) (cos β1 − cos β2)
        println("segment kernel: induced velocity behind a +y segment = $(u[3]), exact −$exact, relative error $(abs(-u[3] - exact) / exact)")
        @test u[1] == 0 && u[2] == 0
        @test u[3] < 0                                  # downwash behind a +y segment
        @test isapprox(-u[3], exact; rtol = 1e-12)
        # A long segment tends to the infinite line Γ/(2π d).
        long = segment_velocity([d, 0.0, 0.0], [0.0, -1e6, 0.0], [0.0, 1e6, 0.0])
        @test isapprox(-long[3], 1 / (2π * d); rtol = 1e-10)
        # On the line, at an end point and on the extension: finite, zero.
        for p in ([0.0, 0.0, 0.0], [0.0, a, 0.0], [0.0, 2a, 0.0])
            v = segment_velocity(p, [0.0, -a, 0.0], [0.0, a, 0.0])
            @test all(isfinite, v) && norm(v) == 0
        end
        # Near the line, at a distance equal to the cutoff radius: finite.
        δ = DEFAULT_CUTOFF_RADIUS
        v = segment_velocity([δ, 0.0, 0.0], [0.0, -a, 0.0], [0.0, a, 0.0])
        println("segment kernel at a distance of one cutoff radius ($δ m) from the segment: $(norm(v)) m/s")
        @test all(isfinite, v)
    end

    @testset "ring: downwash inside a positive ring, equal to the sum of its segments" begin
        side = 0.4
        corners = [0.0 0.0 side side; -side/2 side/2 side/2 -side/2; 0.0 0.0 0.0 0.0]   # front along +y
        centre = [side / 2, 0.0, 0.0]
        u = ring_velocity(centre, corners, 1.0)
        exact = 2sqrt(2) / (π * side)   # square ring of unit strength at its centre
        println("square ring: velocity at the centre = $(u[3]), exact −$exact")
        @test u[3] < 0
        @test isapprox(-u[3], exact; rtol = 1e-12)
        # induced_velocity over several rings equals the sum of ring_velocity.
        lattice = Lattice(FinPlanform(1.0, 2.0, 0.25), 3, 4; chordwise_spacing = :cosine)
        placed = place(lattice, 0.1, 0.4)
        ring_set = ring_corner_array(placed.ring_nodes)
        strengths = collect(range(-1.0, 2.0; length = size(ring_set, 3)))
        points = [0.3 -0.2 1.5; 0.1 0.7 -0.4; 0.5 0.0 0.2]
        together = induced_velocity(ring_set, strengths, points)
        separately = sum(hcat([ring_velocity(points[:, p], ring_set[:, :, k], strengths[k]) for p in 1:3]...)
                         for k in axes(ring_set, 3))
        @test isapprox(together, separately; rtol = 1e-13, atol = 1e-15)
    end

    lattice = Lattice(FinPlanform(1.0, 3.0, 0.3), 4, 5; chordwise_spacing = :cosine)
    placed = place(lattice, 0.05, 0.3)
    wake = SteadyTestWake(lattice)
    nc, ns = lattice.n_chordwise, lattice.n_spanwise

    @testset "steady test wake: one ring per strip, 1000 chords along +x" begin
        nodes = wake_ring_nodes(wake, placed)
        @test size(nodes) == (3, 2, ns + 1)
        @test nodes[:, 1, :] == placed.ring_nodes[:, end, :]
        @test all(nodes[1, 2, :] .- nodes[1, 1, :] .≈ 1000 * lattice.planform.chord)
        @test nodes[2:3, 2, :] == nodes[2:3, 1, :]
    end

    @testset "net segment strengths" begin
        Γ = reshape(collect(1.0:nc*ns) .^ 1.3, nc, ns)
        system = segment_system(placed; wake = wake)
        g = net_segment_strengths(system, Γ)
        for m in eachindex(g)
            i, j = system.row[m], system.column[m]
            if system.kind[m] === :transverse
                expected = i == 1 ? Γ[1, j] : i == nc + 1 ? 0.0 : Γ[i, j] - Γ[i-1, j]
            elseif system.kind[m] === :chordwise
                expected = (j >= 2 ? Γ[i, j-1] : 0.0) - (j <= ns ? Γ[i, j] : 0.0)
            elseif system.kind[m] === :wake_chordwise
                expected = (j >= 2 ? Γ[nc, j-1] : 0.0) - (j <= ns ? Γ[nc, j] : 0.0)
            else
                expected = -Γ[nc, j]
            end
            @test g[m] ≈ expected atol = 1e-12
        end
        # Without a wake the trailing-edge segment carries −Γ_(N_c)j along +y (the back of the last ring).
        g_no_wake = net_segment_strengths(segment_system(placed), Γ)
        trailing = findall(m -> system.kind[m] === :transverse && system.row[m] == nc + 1, eachindex(g_no_wake))
        @test g_no_wake[trailing] ≈ -Γ[nc, :]
    end

    @testset "influence matrix equals the ring-by-ring sum, with the wake rings tied to the last row" begin
        A = influence_matrix(placed; wake = wake)
        bound = ring_corner_array(placed.ring_nodes)
        wake_rings = ring_corner_array(wake_ring_nodes(wake, placed))
        points = reshape(placed.control_points, 3, :)
        normals = reshape(placed.normals, 3, :)
        reference = zeros(nc * ns, nc * ns)
        for j in 1:ns, i in 1:nc
            k = ring_index(i, j, nc)
            strengths = zeros(nc * ns); strengths[k] = 1.0
            u = induced_velocity(bound, strengths, points)
            if i == nc
                ws = zeros(ns); ws[j] = 1.0
                u .+= induced_velocity(wake_rings, ws, points)
            end
            reference[:, k] = vec(sum(u .* normals; dims = 1))
        end
        difference = maximum(abs.(A .- reference)) / maximum(abs.(reference))
        println("influence matrix: largest difference from the ring-by-ring sum, relative to the largest entry = $difference")
        @test difference < 1e-12
        @test all(diag(A) .< 0)   # a positive ring induces downwash at its own control point
    end

    @testset "right-hand side and the solved no-through-flow condition" begin
        freestream = [1.3, 0.0, 0.1]
        heave_rate, pitch_rate = 0.4, -0.7
        v_fin = surface_velocity(lattice, 0.05, 0.3, heave_rate, pitch_rate)
        given = 0.01 .* reshape(collect(1.0:3*nc*ns), 3, nc, ns)
        r = right_hand_side(placed, freestream, v_fin; given_velocity = given)
        normals = reshape(placed.normals, 3, :)
        manual = [-dot(freestream .+ reshape(given, 3, :)[:, k] .- reshape(v_fin, 3, :)[:, k], normals[:, k]) for k in 1:nc*ns]
        @test r ≈ manual atol = 1e-14

        A = influence_matrix(placed; wake = wake)
        Γ = solve_ring_strengths(A, r, nc, ns)
        # Total normal velocity relative to the fin, from every ring (bound and wake) directly.
        points = reshape(placed.control_points, 3, :)
        u = induced_velocity(ring_corner_array(placed.ring_nodes), vec(Γ), points) .+
            induced_velocity(ring_corner_array(wake_ring_nodes(wake, placed)), Γ[end, :], points)
        relative = u .+ freestream .+ reshape(given, 3, :) .- reshape(v_fin, 3, :)
        through_flow = maximum(abs.(vec(sum(relative .* normals; dims = 1))))
        println("solved lattice (moving fin): largest normal velocity relative to the fin at a control point = $through_flow m/s")
        @test through_flow < 1e-12
    end
end
