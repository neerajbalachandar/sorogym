# Verification check 2 of CLAUDE.md section 6 (Task 05 Part 3 test 2): lift slope of a flat
# rectangular plate at 2 degrees, aspect ratios 4, 8, 16, 32 and 64, steady test wake.
#
# Run from the repository root:
#   julia --project=julia/SoRoGymSolver verification/steady_lift_slope/run_lift_slope.jl
#
# Lattice (chosen before the run): 8 uniform chordwise panels, 8 × aspect ratio spanwise
# panels (square panels, side chord/8). Chord 1 m, free stream 1 m/s, density 1 kg/m³.
#
# Pass conditions (set before the run):
#   (a) the lift slope increases with aspect ratio;
#   (b) it is below the elliptic-wing value 2π AR/(AR + 2) at every aspect ratio;
#   (c) extrapolated to infinite aspect ratio, it is within 1 % of 2π per radian. The
#       extrapolation fits 1/(lift slope) = a + b/AR (lifting-line form) by least squares to the
#       three largest aspect ratios (16, 32, 64); the verdict uses this fit. The fit to all five
#       is also written, for comparison only.
# Output: verification/steady_lift_slope/output/lift_slope.csv and lift_slope_summary.txt.

using Printf
include(joinpath(@__DIR__, "..", "..", "julia", "SoRoGymSolver", "test", "steady_plate.jl"))

const OUTPUT = joinpath(@__DIR__, "output")
mkpath(OUTPUT)

angle_of_attack = deg2rad(2)
aspect_ratios = [4, 8, 16, 32, 64]
n_chordwise = 8
rows = []
for aspect_ratio in aspect_ratios
    n_spanwise = 8 * aspect_ratio
    elapsed = @elapsed result = steady_flat_plate(aspect_ratio = aspect_ratio, n_chordwise = n_chordwise,
                                                  n_spanwise = n_spanwise, angle_of_attack = angle_of_attack)
    slope = result.lift_coefficient / angle_of_attack
    elliptic = 2π * aspect_ratio / (aspect_ratio + 2)
    push!(rows, (; aspect_ratio, n_chordwise, n_spanwise, lift_coefficient = result.lift_coefficient,
                 lift_slope = slope, elliptic_lift_slope = elliptic, ratio_to_elliptic = slope / elliptic,
                 seconds = elapsed))
    @printf("aspect ratio %3d, %d × %3d panels: lift coefficient %.10f, lift slope %.10f per radian, elliptic wing %.10f, ratio %.6f (%.1f s)\n",
            aspect_ratio, n_chordwise, n_spanwise, result.lift_coefficient, slope, elliptic, slope / elliptic, elapsed)
end

open(joinpath(OUTPUT, "lift_slope.csv"), "w") do io
    println(io, "aspect_ratio,chordwise_panels,spanwise_panels,lift_coefficient,lift_slope_per_radian,elliptic_wing_lift_slope_per_radian,ratio_to_elliptic,seconds")
    for r in rows
        @printf(io, "%d,%d,%d,%.12e,%.12e,%.12e,%.12e,%.3f\n", r.aspect_ratio, r.n_chordwise, r.n_spanwise,
                r.lift_coefficient, r.lift_slope, r.elliptic_lift_slope, r.ratio_to_elliptic, r.seconds)
    end
end

"Least-squares fit of 1/slope = a + b/AR; returns the slope at infinite aspect ratio, 1/a."
function extrapolate(aspect_ratios, slopes)
    X = hcat(ones(length(aspect_ratios)), 1 ./ aspect_ratios)
    coefficients = X \ (1 ./ slopes)
    return 1 / coefficients[1], coefficients
end

slopes = [r.lift_slope for r in rows]
increasing = all(diff(slopes) .> 0)
below_elliptic = all(r.lift_slope < r.elliptic_lift_slope for r in rows)
largest = findall(in((16, 32, 64)), aspect_ratios)
limit_three, coefficients_three = extrapolate(aspect_ratios[largest], slopes[largest])
limit_all, coefficients_all = extrapolate(aspect_ratios, slopes)
error_three = (limit_three - 2π) / (2π)
error_all = (limit_all - 2π) / (2π)
within = abs(error_three) < 0.01
verdict = increasing && below_elliptic && within ? "PASS" : "FAIL"

summary = """
Verification check 2: lift slope of a flat rectangular plate at 2 degrees (steady test wake)
lattice: $n_chordwise uniform chordwise panels, 8 × aspect ratio spanwise panels
(a) lift slope increases with aspect ratio: $increasing
(b) below the elliptic-wing value at every aspect ratio: $below_elliptic
(c) extrapolation 1/(lift slope) = a + b/AR, fit to aspect ratios 16, 32, 64 (verdict):
    a = $(coefficients_three[1]), b = $(coefficients_three[2])
    lift slope at infinite aspect ratio = $limit_three per radian; 2π = $(2π); relative error = $error_three
    within 1 % of 2π: $within
    fit to all five aspect ratios (for comparison only): lift slope at infinite aspect ratio = $limit_all, relative error = $error_all
verdict: $verdict
"""
print(summary)
write(joinpath(OUTPUT, "lift_slope_summary.txt"), summary)
