# Condition (c′) of verification check 2 (closes Task 05; defined by Claude and approved by the user
# on 2026-12-24): compare the lattice lift slope of check 2 with Prandtl's lifting-line lift slope of
# the same rectangular wing.
#
# Run from the repository root (after run_lift_slope.jl, whose output it reads):
#   julia --project=julia/SoRoGymSolver verification/steady_lift_slope/run_lifting_line.jl
#
# Lifting line (Glauert's method): spanwise position y = −(b/2) cos φ, circulation
# Γ(φ) = 2 b U Σ A_n sin nφ with odd n only (symmetric loading). The monoplane equation
#   Σ A_n sin nφ (n μ + sin φ) = μ α sin φ,   μ = a₀ c / (4 b) = π / (2 AR) for a₀ = 2π,
# is collocated at φ_k = k π / (2N), k = 1..N, for N odd terms. Lift coefficient C_L = π AR A_1, so
# the lift slope is π AR A_1 / α (linear in α).
#
# Pass condition (set before the run): the relative difference between the lattice lift slope
# (output/lift_slope.csv, the check 2 lattices) and the lifting-line lift slope with 400 terms falls
# monotonically as the aspect ratio grows from 4 to 64. Lifting-line theory is the high-aspect-ratio
# limit of the lifting surface, so the two must approach each other. The lifting-line value is also
# computed with 50, 100 and 200 terms to show how far it is converged.
# Output: output/lifting_line_comparison.csv and output/lifting_line_summary.txt.

using LinearAlgebra
using Printf

const OUTPUT = joinpath(@__DIR__, "output")

"Lifting-line lift slope (per radian) of a flat rectangular wing with 2-D lift slope 2π."
function lifting_line_lift_slope(aspect_ratio::Real, n_terms::Integer)
    μ = π / (2 * aspect_ratio)
    orders = [2m - 1 for m in 1:n_terms]
    φ = [k * π / (2 * n_terms) for k in 1:n_terms]
    M = [sin(n * φk) * (n * μ + sin(φk)) for φk in φ, n in orders]
    α = 1.0
    coefficients = M \ (μ * α .* sin.(φ))
    return π * aspect_ratio * coefficients[1] / α
end

rows = [split(line, ",") for line in readlines(joinpath(OUTPUT, "lift_slope.csv"))[2:end]]
term_counts = (50, 100, 200, 400)
results = []
for row in rows
    aspect_ratio = parse(Int, row[1])
    lattice_slope = parse(Float64, row[5])
    lifting_line = Dict(n => lifting_line_lift_slope(aspect_ratio, n) for n in term_counts)
    reference = lifting_line[400]
    difference = (lattice_slope - reference) / reference
    push!(results, (; aspect_ratio, panels = "$(row[2]) × $(row[3])", lattice_slope, lifting_line, reference, difference))
    @printf("aspect ratio %3d: lattice lift slope %.10f, lifting line %.10f (50 terms) %.10f (100) %.10f (200) %.10f (400), relative difference %.6e\n",
            aspect_ratio, lattice_slope, lifting_line[50], lifting_line[100], lifting_line[200], reference, difference)
end

open(joinpath(OUTPUT, "lifting_line_comparison.csv"), "w") do io
    println(io, "aspect_ratio,lattice_panels,lattice_lift_slope_per_radian,lifting_line_50_terms,lifting_line_100_terms,lifting_line_200_terms,lifting_line_400_terms,relative_difference_lattice_to_lifting_line_400_terms")
    for r in results
        @printf(io, "%d,%s,%.12e,%.12e,%.12e,%.12e,%.12e,%.12e\n", r.aspect_ratio, r.panels, r.lattice_slope,
                r.lifting_line[50], r.lifting_line[100], r.lifting_line[200], r.reference, r.difference)
    end
end

magnitudes = [abs(r.difference) for r in results]
falls = all(diff(magnitudes) .< 0)
term_change = maximum(abs(r.lifting_line[400] - r.lifting_line[200]) / r.lifting_line[400] for r in results)
verdict = falls ? "PASS" : "FAIL"
summary = """
Condition (c′) of verification check 2: lattice lift slope against Prandtl's lifting line (Glauert, 400 odd terms)
aspect ratios: $(join([r.aspect_ratio for r in results], ", "))
relative differences (lattice − lifting line) / lifting line: $(join([@sprintf("%.6e", r.difference) for r in results], ", "))
magnitude falls monotonically with aspect ratio: $falls
largest relative change of the lifting-line value from 200 to 400 terms: $term_change
verdict: $verdict
"""
print(summary)
write(joinpath(OUTPUT, "lifting_line_summary.txt"), summary)
