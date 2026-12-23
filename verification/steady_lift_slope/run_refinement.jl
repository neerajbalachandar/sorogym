# Lattice refinement of the lift slope at aspect ratio 16 (Task 05 Part 3 test 3).
#
# Run from the repository root:
#   julia --project=julia/SoRoGymSolver verification/steady_lift_slope/run_refinement.jl
#   .venv/bin/python verification/steady_lift_slope/analyze_refinement.py
#
# Flat plate at 2 degrees, chord 1 m, span 16 m, uniform panels, steady test wake. Three series
# (chosen before the run), each refined by a factor 2:
#   both:       (N_c, N_s) = (2, 16), (4, 32), (8, 64), (16, 128), (32, 256)
#   chordwise:  N_c = 2, 4, 8, 16, 32 at N_s = 128
#   spanwise:   N_s = 16, 32, 64, 128, 256 at N_c = 8
# Output: verification/steady_lift_slope/output/refinement.csv. The observed orders are computed
# by analyze_refinement.py with verification/convergence.py.

using Printf
include(joinpath(@__DIR__, "..", "..", "julia", "SoRoGymSolver", "test", "steady_plate.jl"))

const OUTPUT = joinpath(@__DIR__, "output")
mkpath(OUTPUT)

angle_of_attack = deg2rad(2)
aspect_ratio = 16
series = [
    ("both", [(2, 16), (4, 32), (8, 64), (16, 128), (32, 256)]),
    ("chordwise", [(2, 128), (4, 128), (8, 128), (16, 128), (32, 128)]),
    ("spanwise", [(8, 16), (8, 32), (8, 64), (8, 128), (8, 256)]),
]

open(joinpath(OUTPUT, "refinement.csv"), "w") do io
    println(io, "series,chordwise_panels,spanwise_panels,lift_coefficient,lift_slope_per_radian,centre_of_pressure_fraction_of_chord,seconds")
    for (name, levels) in series
        for (n_chordwise, n_spanwise) in levels
            elapsed = @elapsed result = steady_flat_plate(aspect_ratio = aspect_ratio, n_chordwise = n_chordwise,
                                                          n_spanwise = n_spanwise, angle_of_attack = angle_of_attack)
            slope = result.lift_coefficient / angle_of_attack
            centre = centre_of_pressure_fraction(result)
            @printf("%-9s %2d × %3d panels: lift slope %.12f per radian, centre of pressure %.10f of the chord (%.1f s)\n",
                    name, n_chordwise, n_spanwise, slope, centre, elapsed)
            @printf(io, "%s,%d,%d,%.15e,%.15e,%.15e,%.3f\n", name, n_chordwise, n_spanwise,
                    result.lift_coefficient, slope, centre, elapsed)
            flush(io)
        end
    end
end
